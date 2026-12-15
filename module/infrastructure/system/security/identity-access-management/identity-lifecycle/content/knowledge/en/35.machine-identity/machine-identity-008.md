# Device Trust: Evaluating Device Trustworthiness in Machine Identity and IAM

An employee signs in via SSO with the right password and valid MFA from a completely unmanaged computer. Another corporate laptop holds a valid device certificate, yet its OS is outdated and EDR flags a compromise risk. Both may prove partial identity, yet **neither should automatically qualify as a trusted device for sensitive resources**.

**Device trust** is the determination and maintenance of how trustworthy a device is based on **device identity, evidence of device control, security posture, integrity, context, and access policy**. The goal is not slapping a permanent "safe forever" label on a machine, but making **justified, timely, resource-appropriate decisions**, while detecting and revoking devices that no longer satisfy requirements.

This lesson belongs to the **Machine identity** chapter, directly covering **Device trust**, within module **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`**. The module examines **Joiner–Mover–Leaver (JML)** identity lifecycle management—from proofing, account creation, and entitlement provisioning through access reviews and revocation upon role changes—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Distinguish **device identity, device authentication, device posture, device compliance, device trust, and user authentication**.
- Understand **enrollment, MDM/UEM, EDR, device certificates, TPM/Secure Enclave, attestation, and cryptographic proof-of-possession**.
- Design **Zero Trust/conditional access** combining device signals, accounts, apps, resources, and risk tiers.
- Explain why **enrolled/managed/compliant does not equal trusted**, and why a valid certificate does not prove a machine is safe.
- Connect device lifecycles with **Joiner–Mover–Leaver, BYOD, loss/theft, reuse, machine accounts, and service/workload identities**.
- Verify **session/token/certificate revocation**, detect drift, missing telemetry, and IdP–MDM–application mismatches.
- Build policies, decision flows, case studies, tests, audit evidence, and practical KPIs.

## 1. What Problem Does Device Trust Solve?

In many systems, once a user authenticates successfully, applications trust their session for an extended duration. Yet **user identity and device identity are distinct entities**:

- A user may hold the right identity while operating a malware-infected device.
- A corporate device may currently be operated by an unauthorized person.
- A previously compliant device may just have disabled EDR, missed updates, or been revoked.
- A device certificate may remain valid even after the machine is lost or its owner became a Leaver.
- An already-issued token may remain usable even after fresh posture signals turn noncompliant.

**Device trust** adds endpoint context to produce decisions such as:

1. **ALLOW:** satisfies conditions for the requested resource.
2. **STEP_UP:** requires stronger authentication, assurance elevation, or posture recheck.
3. **RESTRICT:** grants limited access, e.g., web/VDI only or safe operations only.
4. **REMEDIATE:** instructs updating OS, enabling encryption, or completing management enrollment.
5. **DENY/QUARANTINE:** blocks sensitive access or isolates suspected-compromised endpoints per policy.

The output is a **conditional access decision**, never an absolute guarantee of device safety.

### 1.1. Three Illustrative Cases

| Scenario | Evidence | Illustrative Decision |
|---|---|---|
| Corporate laptop, `ACTIVE` user, MDM compliant, EDR healthy, device bound to session. | Multiple fresh, trustworthy signals. | May allow resource access matching user permissions. |
| Corporate laptop with valid device key, yet EDR flags high-risk threat. | Valid device identity, failing posture. | Deny or quarantine sensitive access; open incident. |
| New personal laptop, user passed MFA, no device evidence. | User identity verified, device trust undetermined. | Allow low-risk access only or require enrollment per policy. |

Decisions are **examples**, not universal rules applied identically across every organization.

## 2. Easily Confused Terms

| Term | Question Answered | Does Not Automatically Guarantee |
|---|---|---|
| **Device identity** | Which device/principal is this within a namespace? | That the device is safe or still belongs to the org. |
| **Device authentication** | Did the device prove possession of its registered credential/key? | That the OS is free of malware. |
| **Device enrollment/registration** | How was the device registered with IdP/MDM/UEM? | That it is compliant right now. |
| **Device management** | Can the org push policies and receive telemetry via management tools? | That every policy is actually enforced. |
| **Device posture** | Current observed security state: patches, EDR, encryption, boot... | Who owns the device or whether the actor is authorized. |
| **Device compliance** | Does the device satisfy defined compliance rules? | That it is uncompromised and holds no excess access. |
| **Device trust** | Is there sufficient basis to accept the device in this access context? | Absolute or permanent safety. |
| **User authentication** | How was the human principal verified? | That the person's device is trustworthy. |
| **Authorization** | Is this principal permitted this action on this resource now? | That every device should get the same tier. |
| **Device attestation** | Did a trusted entity attest measurements/properties of the device or key? | That unmeasured properties also pass. |

### 2.1. Critical Distinctions

~~~text
registered != managed
managed != compliant
compliant != uncompromised
authenticated device != authorized user
valid certificate != current healthy posture
prior trust decision != permanent trust
~~~

Platforms may define `"joined"`, `"registered"`, `"managed"`, or `"compliant"` differently. System designs must document **exact attribute semantics, authoritative source, and freshness**, rather than guessing from field names.

## 3. Device Identity vs. User Identity and Workload Identity

An application may concurrently observe:

~~~text
Person / Engagement
      │
      ├── User account at IdP
      │      └── Sign-in / MFA / SSO session
      │
      └── Uses Device D-101
                 ├── Device record in UEM/MDM
                 ├── Device credential / private key
                 ├── OS, EDR, encryption, patch posture
                 └── Trust evidence and revocation status

Application/Service workload W-22
      └── Workload principal + service credentials
             └── Runs on host/device/node H-05
~~~

Three relationships must stay distinct:

- **Human → Account:** which user account maps to the Person and Engagement?
- **Human/Workload → Device:** who manages/operates the device and in what context?
- **Device → Resource/session:** which device participated in the authenticated session or connection?

### 3.1. Why Never Use Email as a Device Key?

A laptop can be transferred from person A to person B. Former owners' emails can change or be recycled; rehired staff receive new Engagements. **Device IDs must be namespaced and lifecycle-managed independently**; never deduce device identity solely from hostname, email, or IP address.

### 3.2. A Device Does Not Automatically Act on Its Owner's Behalf

A device certificate authenticating machine `D-101` **does not mean** the current operator is authorized to view financial data. Conversely, a properly signed-in user does not prove they are on `D-101` unless the server verifies **session-to-device binding**.

### 3.3. Host Identity and Workload Identity

In servers and containers, **host/node trust** may be one condition for issuing workload identities. However, **containers, pods, service accounts, VMs, and nodes are distinct principals**. A pod with a valid workload token does not prove the node is safe; a healthy node does not automatically grant production rights to every workload running on it.

## 4. Signals That Constitute Device Trust

Organizations typically evaluate a combination of signals:

| Signal Group | Examples | Cautions |
|---|---|---|
| **Identity/ownership** | Device ID, tenant, asset owner, enrollment source. | Stale records, reassigned devices, or spoofed attributes. |
| **Cryptographic proof** | Proof of possession of device private key, mTLS, attestation. | Keys may leak or certificates may be revoked. |
| **Management** | UEM/MDM enrollment, policy sync, remote config. | Enrollment alone does not prove compliance. |
| **Platform integrity** | Secure Boot, measured boot, attested boot state. | Attestation scope and trust anchors depend on platform. |
| **Endpoint protection** | EDR/antimalware health, tamper protection, detections. | Telemetry lags; EDR can be disabled. |
| **OS posture** | OS version, patches, firewall config, disk encryption. | Patch grace periods must be explicit. |
| **Credential health** | Certificate expiry/revocation, key rotation, storage protection. | Valid certs do not confirm human owner stays `ACTIVE`. |
| **Usage/context** | Network, location signals, geovelocity, new device, time. | IP/VPN/NAT cannot uniquely identify a machine. |
| **Risk telemetry** | Device risk score, threat detections, anomalous sessions. | Scores are evaluated signals, not absolute measurements. |
| **Lifecycle** | Assigned, lost, retired, wiped, quarantined, unmanaged. | Status must synchronize to enforcement points. |

### 4.1. Signal Freshness

An MDM `"compliant"` report recorded at 08:00 for an access request at 18:00 is not equivalent to a fresh check at 18:00. Design must capture:

- `observedAt`: when the device was measured.
- `receivedAt`: when the policy system received the signal.
- `expiresAt/ttl`: when the evidence expires per policy.
- `sourceVersion`: version of the compliance baseline/definition.
- `attestationScope`: what attestation proved and on which platform.
- `lastSeenAt`: whether the device still checks in with management.

**Never treat `"once compliant"` as `"currently compliant."`** When signals expire or telemetry fails, follow dedicated **`UNKNOWN/STALE`** policies.

## 5. Trust Is Contextual, Never a Global Boolean

Device `D` may be acceptable for reading low-sensitivity internal docs, yet barred from exporting customer records or modifying IAM policies.

### 5.1. Conceptual Decision Model

~~~text
Device trust decision =
    evaluate(
        device_identity,
        proof_of_possession,
        posture + attestation + freshness,
        lifecycle_status,
        user_or_workload_identity,
        authentication_strength,
        resource_sensitivity,
        action + environment + time,
        applicable_policy
    )
~~~

Illustrative only—no single numeric formula fits every environment. **Allow/Deny/Step-up/Restrict** should stem from policies tied to actions and resources.

### 5.2. Resource Tiering Example

| Illustrative Resource | Illustrative Minimum Conditions | Mitigation When Evidence Lacks |
|---|---|---|
| Internal portal with low-sensitivity docs. | User authorization and risk-based auth; device may be unmanaged if policy allows. | Function-limited session. |
| CRM containing personal data. | `ACTIVE` user, right role, managed/compliant device with fresh evidence. | Block exports or require VDI only per policy. |
| Production admin console. | Privileged role/JIT, strong auth, trusted device, context checks. | Deny/step-up or require hardened admin channel. |
| Emergency recovery interface. | Dedicated continuity mechanism with auditing, scoping, and post-review. | Avoid total reliance on outaged IdP/MDM while keeping compensating controls. |

**RBAC determines allowed actions by role; ABAC adds device and contextual constraints.** A compliant device never turns a Reader into an Admin.

## 6. Reference Architecture: Signals to Decisions and Enforcement

~~~mermaid
flowchart LR
    HR["HRIS / Contract<br/>Person + JML"] --> ID["IdP / Identity correlation"]
    UEM["UEM / MDM<br/>Enrollment + compliance"] --> PIP["Device signals / PIP"]
    EDR["EDR / OS telemetry<br/>Risk + patch + encryption"] --> PIP
    PKI["PKI / Attestation<br/>Certificate + key proof"] --> PIP
    ASSET["Asset registry<br/>Ownership + lifecycle"] --> PIP
    ID --> PDP["Policy decision point<br/>User + Device + Resource"]
    PIP --> PDP
    CAT["Role catalog / RBAC / ABAC<br/>Resource + risk"] --> PDP
    PDP --> PEP["Policy enforcement point<br/>Proxy / Gateway / App"]
    PEP --> APP["SaaS / API / Admin / Data"]
    PEP --> AUD["Decision + session audit"]
    PIP --> MON["Drift / Incident / Reconciliation"]
    MON --> PDP
~~~

In the diagram:

- **PIP (Policy Information Point):** supplies attribute and risk signals.
- **PDP (Policy Decision Point):** evaluates policy over verified data.
- **PEP (Policy Enforcement Point):** blocks/allows requests at proxies, APIs, apps, or services.
- **UEM/MDM:** endpoint management platform.
- **PKI/Attestation:** verifies keys or platform properties where supported.

### 6.1. Trust Boundary Warning

Never let clients submit `deviceCompliant=true` and have the PDP trust it. Attributes must originate from **authenticated sources bound to the exact `deviceId`, with integrity, tenant/namespace, and validity limits**. If policies rely on token claims, know **who issued the claim, for which audience, when it was measured, and how posture changes are handled**.

### 6.2. Where Is Enforcement Applied?

Device trust can be enforced:

1. **Before login or token issuance:** IdP/conditional access denies if required posture is absent.
2. **At proxy/ZTNA:** checks device identity, posture, and user before forwarding to resources.
3. **At API/application:** validates tokens/sessions, user rights, and device fit for the action.
4. **During active sessions:** continuous/periodic re-evaluation revoking or restricting on risk change where supported.

**Passing a login gate does not automatically protect downstream APIs and long-lived sessions.** Identify real enforcement points and update latencies.

## 7. Establishing Device Identity: Enrollment and Registration

Initial trust depends on how devices are **brought under management** and bound to owners/tenants.

### 7.1. Recommended Flow

1. **Verify device origin:** corporate asset, approved personal device, server, or specialized appliance.
2. **Unique namespaced ID:** create or bind `deviceId` in management systems and IdP.
3. **Register proof of possession:** platform-appropriate device credential/key/certificate.
4. **Enroll into UEM/MDM** when policy requires, applying security baselines.
5. **Bind accurate owner and purpose:** Person/Engagement, shared pool, or workload/ownerTeam.
6. **Check initial posture:** OS, encryption, EDR, patches, integrity, policies.
7. **Publish trust evidence:** compliant/managed/attested with timestamp and version.
8. **Permit resource access** strictly aligned with authorization and trust policies.

### 7.2. Relationships to Keep Distinct

~~~text
deviceId       = device identifier within specific tenant/source
assetId        = corporate asset tag (if applicable)
mdmRecordId    = management system record
idpDeviceId    = IdP device record (may differ from mdmRecordId)
certificateId  = device authentication credential (may change on rotation)
ownerSubjectId = accountable person/group/workload
sessionId      = single access instance, not permanent identity
~~~

Never rely solely on **MAC address, IP, hostname, or self-reported serial numbers** as device authentication proof. Those values can change, be reused, sit behind NAT, or be spoofed; serials/hardware IDs help when verified from trusted sources, yet never replace proof-of-possession.

### 7.3. Multi-Device Certificates and Re-Registration

When a machine is reimaged or its motherboard is replaced, device records/credentials may change. Define **what evidence permits relinking the old device vs. issuing a new identity**, revoke old credentials promptly, and prevent two device IDs from staying trusted if one is an invalid duplicate.

## 8. TPM, Secure Enclave, and Non-Exportable Keys

**TPM (Trusted Platform Module)** is hardware or firmware security designed to help store/prove keys and measure platform state. Mobile devices use components like **Secure Enclave/hardware-backed keystores** with ecosystem-specific capabilities.

### 8.1. Relevant Capabilities

| Capability | Meaning | Do Not Infer |
|---|---|---|
| **Key generation/storage** | Generates or protects private keys in trusted hardware/components. | That keys can never be abused by malware. |
| **Proof of possession** | Peer verifies the client can use the registered private key. | That the OS is clean or the user is legitimate. |
| **Measured boot** | Records boot-component measurements/logs per platform mechanics. | That all user-space runtime is malware-free. |
| **Remote attestation** | Verifier validates signed evidence of key/state within measured scope. | That unmeasured properties are safe. |
| **Hardware-backed key restrictions** | Restricts key export/use per platform capability. | Zero risk if OS or key-authorized accounts are compromised. |

### 8.2. Proof-of-Possession Differs From Device Posture

If a client signs a challenge with a registered key, the server verifies **control or ability to invoke that key**. Yet malware controlling a legitimate process can also ask hardware to sign in some designs. Combine **attestation when available, MDM/EDR, lifecycles, session controls, and authorization**.

### 8.3. Scoping Attestation Verification

Verifiers must check, where applicable:

- Attestation chain and trusted **trust anchor**.
- Nonce/challenge preventing replay of stale evidence.
- Device/tenant/credential bindings.
- Evidence type, algorithm, platform version, and acceptance policies.
- Timestamps/freshness and certificate/chain revocation status.
- Required measurements (e.g., boot state) are actually present in the attestation.

**Not every device supports identical attestation**; policies must handle `UNSUPPORTED` explicitly rather than marking every TPM-less device catastrophic or marking unverified checks `PASS`.

## 9. PKI, Device Certificates, and Mutual TLS

A common machine/device authentication method pairs an **X.509 certificate** with its private key. **Mutual TLS (mTLS)** lets both client and server authenticate via certificates.

### 9.1. What Does mTLS Tell Us?

An mTLS session proves **the client can use the private key matching an accepted certificate**. If issued through trusted enrollment, that is a strong **device/workload identity** signal within the defined namespace.

However, **mTLS does not check OS patches, EDR, Mover/Leaver status, or data scopes**. Policy must evaluate those.

### 9.2. Validating Certificates Properly

| Check | Why Needed |
|---|---|
| **Certificate chain** | Is the CA/issuer inside an authorized trust store? |
| **Validity period** | `NotBefore`/`NotAfter` and clock checks. |
| **Subject/SAN/device binding** | Does the certificate match a registered device/tenant/workload? |
| **Extended Key Usage / key usage** | Is the certificate permitted for client authentication? |
| **Proof of private-key control** | Client genuinely controls the key. |
| **Revocation status** | Was the certificate revoked due to loss or suspected compromise? |
| **Policy mapping** | Is the device still managed/compliant and user authorized for the resource? |

With CRL/OCSP or other revocation mechanisms, account for **publication lag, caching, availability, and outage handling**. A future `NotAfter` **never proves a certificate hasn't been revoked**.

### 9.3. Certificate Rotation

Key/certificate rotation must:

1. Issue new credentials via authenticated workflows.
2. Migrate connections/services without introducing excess permissions.
3. Invalidate old credentials at the end of a controlled overlap window.
4. Confirm no forgotten sessions or clients still rely on old keys.
5. Audit and reconcile against the exact owner/tenant.

Issuing a new certificate **is not grounds to renew all permissions** if the asset is lost, retired, or belongs to a Leaver.

## 10. MDM/UEM: Managed Does Not Mean Unconditional Trust

**MDM/UEM** supports enrollment, configuration, compliance checks, administrative lock/wipe, and endpoint telemetry depending on platform.

### 10.1. States to Separate

| State | Possible Meaning | Control Questions |
|---|---|---|
| **Registered** | Device record exists in IdP/management. | Who registered it? Are credential and ownership trustworthy? |
| **Enrolled** | Management channel and policies assigned. | Is enrollment still active in the right tenant? |
| **Managed** | Capable of applying policies/administering device. | Has the agent checked in recently, and is data protected against spoofing? |
| **Compliant** | Met MDM rule set at snapshot time. | Do policy version, freshness, and rules cover real risks? |
| **Noncompliant** | Failed one or more rules. | What failed, remediation path, and restriction tier? |
| **Unknown/Stale** | No sufficiently fresh signal to decide. | Should sensitive resources still be reachable? |
| **Retired/Lost/Wiped** | Unmanaged, lost, or wiped device. | Have certificates/sessions/tokens and local grants been closed? |

### 10.2. Suggested Compliance Policy

~~~yaml
# Illustrative internal policy; not a standard MDM format.
devicePolicyId: CORP-ENDPOINT-BASELINE
policyVersion: 7
requiredSignals:
  diskEncryption: enabled
  osSupport: supported
  securityPatch: withinApprovedGraceWindow
  endpointProtection: healthy
  screenLock: enabled
  management: enrolledAndActive
  lastCheckIn: withinPolicyFreshnessWindow
onSignalUnknown: RESTRICT_OR_DENY_BY_RESOURCE_RISK
onConfirmedHighRisk: DENY_SENSITIVE_ACCESS_AND_ALERT
~~~

Never hard-code universal patch day counts, check-in intervals, or risk scores across all devices. Thresholds vary by OS, device class, exposure, and operational capability.

### 10.3. Compliance Is an Input, Not the Final Decision

A machine showing `compliant=true` might be operated by a Leaver. A compliant machine might also be stolen before management systems update. **User authorization, device lifecycle, authentication keys, and session risk** must all be verified.

## 11. EDR and Device Risk Assessment

**EDR (Endpoint Detection and Response)** detects and supports response to endpoint threat indicators. EDR integration can supply:

- Malware/suspicious execution detections and severity.
- Agent health, tamper protection, and telemetry capability.
- Last seen/last scan timestamps.
- Isolation/quarantine state.
- Remediated devices awaiting clean verification.

### 11.1. Never Confuse "No Detections" With "No Malware"

Zero EDR alerts might mean **an unmonitored device**, offline agent, coverage gap, or evasion. Policies must distinguish:

~~~text
EDR_HEALTHY_AND_NO_HIGH_RISK_DETECTION
EDR_HIGH_RISK_DETECTION
EDR_AGENT_MISSING_OR_OFFLINE
EDR_TELEMETRY_STALE
EDR_NOT_SUPPORTED_BY_PLATFORM
~~~

Do not flatten these into an `isSafe` boolean. High-risk EDR detections can trigger **incidents/quarantine**, balanced with procedures to minimize false positives and recover clean devices.

### 11.2. When Risk Changes Mid-Session

Suppose a device enters CRM at 09:00; at 09:20 EDR transitions to `HIGH_RISK`. Determine:

1. How fast does the event reach PDP/PEP?
2. Which sessions/tokens link to `deviceId`?
3. Do apps support **reauth, session termination, or continuous access evaluation**?
4. Can **downloads/exports** be blocked even while web sessions remain open?
5. If policy applies only at next sign-in, how long is the residual window?

**Never claim "instant cutoff" without measured enforcement evidence and latency.**

## 12. Zero Trust and Conditional Access

**Zero Trust** rejects implicit trust based on network location or past login, instead verifying identity, state, and permissions on every relevant decision. Device trust supplies **one signal group** in that model.

### 12.1. Policy Factors

| Factor | Examples |
|---|---|
| **Subject** | `ACTIVE` employee, active-contract contractor, owned service principal. |
| **Device** | Managed/compliant, key proven, attested, EDR healthy. |
| **Resource/action** | Reading data, exporting, editing IAM config, production deploy. |
| **Auth strength** | MFA or phishing-resistant authentication per risk tier. |
| **Context** | Risk signals, location, network trust, business hours, threat intel. |
| **Policy exceptions** | Low-risk BYOD, emergency access, VDI, kiosks. |
| **Time/freshness** | Token/session lifespans, posture age, device enrollment expiry. |

### 12.2. Never Use "Inside the VPN" as Proof of Trust

VPNs, internal IPs, and NAT **do not uniquely identify a device** nor prove OS integrity. A compromised machine on the VPN can still do harm. Combine **identity, device binding, posture, network context, and resource policy**.

### 12.3. Conditional Access Does Not Replace App Authorization

If policy grants user A only `Reader`, signing in from a compliant laptop does not let them delete data. **Applications/APIs must still check business roles and object/resource scopes** via RBAC/ABAC. Device trust must never substitute for SoD or least-privilege checks.

## 13. Conditional Access Example Combining Device and RBAC/ABAC

Suppose a system protects **`customer-data`** and **`report.export`** for certain Finance employees. Policy might enforce:

1. User/account is `ACTIVE` with a valid Engagement.
2. User holds `report.export` in the right tenant.
3. Device matches registered device identity and proof of possession.
4. Device is managed/compliant with fresh signals.
5. EDR shows no confirmed high-risk threat.
6. Session/token meets assurance level and is unrevoked.
7. If all hold: **`PERMIT`**; if posture lacks: **`RESTRICT/STEP_UP/DENY`** per policy; if device stolen: **`DENY`**.

### 13.1. Decision Pseudocode

~~~text
authorize(subject, device, action, resource, context):
    identity = loadAuthoritativeIdentity(subject)
    if identity.engagementState != ACTIVE:
        return DENY("SUBJECT_NOT_ELIGIBLE")

    permissions = evaluateEffectivePermissions(subject, resource)
    if not permissions.allows(action):
        return DENY("INSUFFICIENT_AUTHORIZATION")

    proof = verifyDeviceAuthenticationAndSessionBinding(device, context)
    if not proof.valid:
        return DENY("DEVICE_PROOF_INVALID")

    lifecycle = loadDeviceLifecycle(device)
    if lifecycle in [LOST, STOLEN, RETIRED, REVOKED]:
        return DENY("DEVICE_REVOKED")

    posture = fetchTrustedPostureEvidence(device)
    if posture.missing or posture.stale:
        return decisionForUnknownPosture(resource.riskTier)
    if posture.confirmedHighRisk:
        return DENY_AND_ALERT("DEVICE_RISK")

    if not policyAllowsDeviceForResource(posture, action, resource):
        return RESTRICT_OR_DENY("DEVICE_POLICY")

    return PERMIT_WITH_SESSION_LIMITS(context)
~~~

This is **pseudocode**, not built-in code for any IdP. Products implement `STEP_UP` or `QUARANTINE` at different layers; never assume every API refreshes sessions instantaneously.

### 13.2. Contextual Decision Table

| Subject | Device | Action/Resource | Illustrative Outcome |
|---|---|---|---|
| `ACTIVE` + Reader | Healthy/compliant | Read permitted report. | `ALLOW`. |
| `ACTIVE` + Reader | Healthy/compliant | Delete database. | `DENY` due to **insufficient authorization**. |
| `ACTIVE` + Exporter | Unknown/BYOD | Export sensitive data. | `DENY/RESTRICT` per policy. |
| `ACTIVE` + Exporter | Healthy/compliant | Export in right tenant, MFA passed. | May `ALLOW`. |
| `TERMINATED` | Healthy/compliant | Read company data. | `DENY` due to **invalid subject**. |
| `ACTIVE` + Admin | `STOLEN/REVOKED` | Production administration. | `DENY`, handle incident if needed. |
| Valid workload principal | Host fails mandatory attestation. | Request production credentials. | Refuse credential issuance per policy. |

**No device class earns universal access.** User eligibility, resource/action scope, and device state must all align.

## 14. Device Trust and User Authentication Assurance

**MFA, phishing-resistant authentication, passkeys/WebAuthn, and device trust** reinforce one another yet answer different questions.

### 14.1. What Is Actually Proven?

| Mechanism | Primary Proof | Does Not Prove |
|---|---|---|
| **Password + OTP MFA** | User met configured auth factors. | Managed device meets posture. |
| **Passkey/WebAuthn** | Authenticator signed challenge for RP ID/origin; protocol-level phishing resistance. | Whether laptop hosting browser passed MDM checks. |
| **WebAuthn authenticator attestation** | Authenticator model/origin info if supplied and trusted. | Entire endpoint running browser is malware-free. |
| **Device certificate / mTLS** | Client proved ability to use registered device key. | Which human is sitting at the keyboard. |
| **Device platform attestation** | Platform properties/measurements within attested scope. | User is permitted every resource. |
| **MDM compliance** | Device satisfied policy at snapshot time. | Successful user authentication in this session. |

### 14.2. Never Confuse With OAuth 2.0 Device Authorization Grant

**OAuth 2.0 Device Authorization Grant** (often called *device code flow*) contains the word *device*, yet is an **OAuth authorization flow for input-constrained devices**. It **does not verify device safety, nor prove device posture, ownership, or enrollment**.

When an app demands a "trusted device," never check merely that the OAuth device flow succeeded. Require **device identity proof, posture evidence, and authorization policies**.

### 14.3. Token Binding and Proof of Possession

Some architectures use **sender-constrained access tokens** like mTLS-bound tokens or DPoP to deter stolen-token replay from other clients. Still:

- Validate token **binding** against the key actually used by the client.
- DPoP proves possession of a key, which is **not inherently a trusted hardware device identity**.
- Malware on a compromised device can still instruct a legitimate client to use the key.
- Resource servers must verify the binding; claims in a token mean nothing if unvalidated.

**Proof-of-possession mitigates token replay, not posture and lifecycle checks.**

## 15. Device Identity Lifecycle and Trust States

In IAM, devices follow a lifecycle parallel to human Joiner–Mover–Leaver, yet **the two lifecycles must never be conflated**.

~~~mermaid
flowchart TD
    A["Procure / Discover<br/>asset + source"] --> B["Register / Enroll<br/>deviceId + credentials"]
    B --> C["Assign Owner / Workload<br/>policy + scope"]
    C --> D["Assess Posture<br/>managed / compliant / attested"]
    D --> E["Trusted for specific access<br/>conditional decision"]
    E --> F{"Lifecycle event"}
    F -->|"Patch / Risk change"| D
    F -->|"Transfer / Reassign"| G["Revalidate ownership<br/>rotate/reset / re-enroll"]
    G --> D
    F -->|"Lost / Stolen"| H["Revoke / block / incident"]
    F -->|"Retire / Dispose"| I["Deprovision + erase<br/>revoke credentials"]
    H --> J["Verify no effective access"]
    I --> J
    J --> K["Audit / asset closure"]
~~~

### 15.1. Lifecycle State Differs From Posture State

One device can simultaneously show:

~~~text
assetState = ASSIGNED
enrollmentState = ENROLLED
postureState = NONCOMPLIANT
identityCredentialState = VALID
accessDecision = DENY_SENSITIVE
~~~

Collapsing everything into `trusted=true` obscures root cause and remediation. Keep attributes distinct and compute **`accessDecision`** per policy.

### 15.2. Events That Must Update Trust

| Event | Corresponding Action |
|---|---|
| New device provisioned. | Register, map owner, enroll, issue certificate, baseline posture. |
| Encryption disabled on device. | Mark noncompliant, restrict sensitive resources, remediate. |
| EDR flags high-risk threat. | Alert/incident, deny/quarantine per policy. |
| Device misses check-in past TTL. | Transition posture to stale/unknown, re-evaluate. |
| Device transferred to new holder. | Change owner, inspect/erase data, re-enroll/rotate credentials as needed. |
| Device lost/stolen. | Mark `LOST/STOLEN`, revoke credentials/sessions/tokens, monitor. |
| Device hardware replaced. | Re-verify identity binding/attestation and re-enroll when appropriate. |
| Device disposed/retired. | Deprovision, wipe, revoke PKI/IdP/MDM, update asset registry. |
| Issuer/CA loses trust. | Revoke trust anchors/certificates per risk workflow. |

A device record may remain for auditing after access ends, yet **an existing record must never be read as a valid credential**.

## 16. Joiner: Provisioning Devices and Permissions for New Staff

During Joiner, organizations often create IdP accounts and ship hardware prior to day one.

### 16.1. Operational Flow

1. HRIS/contract confirms Person, Engagement, worker type, manager, and `startDate`.
2. Asset/IT records which device is assigned under inventory controls.
3. UEM/MDM enrolls the device and applies baselines.
4. Device credentials issue via verified identification.
5. Authoritative systems link `personId / engagementId` to `deviceId`.
6. Check posture/attestation per device capabilities.
7. IdP/conditional access enables business permissions only when **both user and device** qualify.
8. Reconcile actual states across IdP, MDM, and device-enforcing applications.

### 16.2. Preboarding Does Not Mean Full Access

Machines may enroll ahead of `startDate` to install apps and policies. That does not permit **production data access before the start date**. Narrow preboarding access may exist per policy, yet always distinguish:

- **Device ready:** machine configured.
- **User engagement active:** employee eligible.
- **Entitlement granted:** business role active.
- **Session authorized:** specific access permitted at request time.

### 16.3. Device Assigned to the Wrong Person

If `D-101` belongs to someone else in MDM, user A signing in with MFA must not silently reassign `D-101` to A. Verify **authoritative asset assignment/ownership** and handover procedures, especially for shared or kiosk hardware.

## 17. Mover: Department Transfers, Role Changes, or Device Reassignment

A Mover can change user **entitlements** and **policies applied to the device**. For example, an SRE engineer transfers to Product:

- Production SSH/admin rights and JIT eligibility must be reviewed.
- The user may keep the same laptop, yet **risk tier and allowed resources change**.
- Device compliance does not automatically revoke old SRE roles.
- If the laptop is handed to a new SRE, owner bindings and local credentials must be addressed.
- Pre-Mover sessions/tokens may persist depending on IdP/app capabilities.

### 17.1. Change Comparison

| Component | Before Mover | After Mover |
|---|---|---|
| **User/Engagement** | SRE, production rights. | Product, roles matching new duties only. |
| **Device identity** | Laptop `D-101`. | May stay `D-101` if not handed over. |
| **Device posture** | Managed/compliant. | Continues technical checks; unaffected by role change. |
| **Access policy** | Permits admin console if PAM/JIT satisfied. | Denies console once entitlement ends. |
| **Local device privilege** | May hold local admin from prior job. | Review/revoke if unnecessary. |
| **Sessions/tokens** | Admin sessions may be active. | Handle per policy; verify old paths terminate. |

### 17.2. Never Confuse Device Rights With Business Rights

A Mover may retain a compliant machine yet **no longer be permitted to touch production**. Conversely, someone moving into Security still needs a device meeting the new trust tier; granting a new role **never makes an old endpoint safer**.

### 17.3. When a Device Changes Owner

Never merely update `ownerEmail` in the asset inventory. You must:

1. Confirm handover and new ownership.
2. Protect/erase old data per policy; handle keys and local profiles.
3. Re-enroll or rebind credentials if required by the trust model.
4. Revoke certificates/tokens/device sessions linked to the former owner as needed.
5. Re-evaluate policies and posture for the new owner/role.
6. Confirm no access paths remain for the former owner.

## 18. Leaver: Revoking Both Human Access and Device Access

Leaver carries high risk: if the org disables an account while the machine retains local admin, VPN certificates, or API credentials, **residual access persists**.

### 18.1. Layers to Address

| Layer | Action to Review | Verification |
|---|---|---|
| **Human account** | IdP/directory disable, privileged grants, SSO access. | Account and effective permissions verified. |
| **Device ownership** | Trigger asset return, block usage under old user. | Asset/MDM state reconciled. |
| **Device certificate/key** | Revoke/rotate credentials per ownership/lifecycle. | PKI/issuer/PEP reject revoked credentials. |
| **Device management** | Wipe/retire/reassign per asset class. | MDM jobs and actual state checked where feasible. |
| **Network/remote access** | VPN/ZTNA device trust, sessions/certs. | Gateways reject invalid access. |
| **Application/API** | App-local sessions, PATs/API keys, refresh/access tokens. | Resources/issuers invalidated or expired appropriately. |
| **PAM/privileged access** | JIT eligibility, SSH keys, admin sessions. | No privileged paths left tied to old user. |
| **Workload ownership** | Hand over independent jobs/credentials if still needed. | Workloads do not depend on Leaver's account. |

### 18.2. Remote Wipe Queued Does Not Mean Succeeded

Devices may be offline or disconnected from UEM. **`remote wipe queued/acknowledged`** does not prove data erasure. Reports must distinguish:

~~~text
WIPE_REQUESTED
WIPE_DELIVERED
WIPE_CONFIRMED_BY_PLATFORM
WIPE_UNVERIFIABLE
~~~

For unreachable devices, prioritize **server-side access blocking, credential/session revocation**, and documenting endpoint data risk per policy—without waiting for wipe.

### 18.3. Leaver Does Not Mean Destroying Every Device

Corporate laptops can be reissued after data erasure, credential revocation, and re-enrollment. What must end is **the trust relationship with the former Person/Engagement**, not necessarily deleting the asset ID.

## 19. Rehire, Shared Devices, Contractors, and BYOD

### 19.1. Rehire

A returning employee may receive a similar email, yet a **new Engagement** requires fresh verification. Never auto-restore:

- Old invalid device certificates tied to prior employment.
- Previously approved device trust exceptions.
- Local machine privileges or admin/JIT eligibility.
- Lingering refresh tokens, offline logins, or API credentials.

Reissued corporate hardware must pass fresh ownership, posture, and **current authorization** checks.

### 19.2. Contractors/Partners

Partners may operate devices managed by another organization. Policy must clarify:

- Does the org accept attestation or compliance assertions from **partner IdP/MDM**?
- How are trust anchors and federation mappings approved?
- Are roles/resources and contract end dates bounded?
- When partner staff leave or owners change, how fast do revocation signals arrive?
- If partner posture is untrusted or unobservable, can **VDI/ZTNA/proxy restricted sessions** be enforced?

**Never blindly trust a partner-asserted `managed=true` attribute** lacking trust agreements, issuer validation, and defined scope.

### 19.3. BYOD and Privacy

**Bring Your Own Device (BYOD)** balances security with personal privacy:

| Approach | Advantage | Limitation |
|---|---|---|
| **Managed apps** | Contains work data inside managed app/container. | Limited visibility into full OS. |
| **Device enrollment** | Richer posture/management signals. | Requires transparency on collected data and wipe scope. |
| **VDI/browser isolation** | Keeps sensitive data in managed environments. | Does not eliminate all session/endpoint risks. |
| **Restricted web access** | Fits lower-risk data without full-device management. | May block downloads/exports/local sync. |
| **Deny high-risk actions** | Protects sensitive resources lacking evidence. | Must offer legitimate channels to get work done. |

Never collect unrelated personal data—photos, messages, precise location, private files—to prove compliance without valid policy/legal basis. Disclose **data types, purpose, accessors, retention, and unenrollment impact**.

### 19.4. Shared/Kiosk Devices

Kiosks or shared terminals may lack a single `ownerPersonId`. Separate **asset owner/team** from the **active session user**, enforce session isolation, per-user credentials, and session cleanup. Never let a shared device certificate substitute for authenticating individual staff.

## 20. Device Trust for Servers, IoT/OT, and Non-Traditional Endpoints

**Machine identity** extends beyond laptops and phones. Servers, VMs, network gear, IoT, and OT systems need machine authentication and trust checks tailored to reality.

### 20.1. Constraints Differing From Workstations

| Device Type | Suitable Evidence | Common Constraints |
|---|---|---|
| **Server/VM** | CMDB/host ID, certificate/mTLS, workload attestation, patches/EDR. | Ephemeral VMs, autoscaling, rapid identity churn. |
| **Kubernetes node** | Node identity, control-plane auth, admission/attestation per design. | Node trust does not prove every pod is authorized. |
| **Network appliance** | Device certs, signed firmware, config integrity, inventory. | MDM/EDR agents often unsupported. |
| **IoT sensor** | Hardware identity, certificates, firmware provenance, secure boot if present. | Constrained resources, slow updates, physical tampering risk. |
| **OT/industrial device** | Device identity, network segmentation, approved maintenance policies. | Availability/safety prioritized; strict patch windows. |
| **BYOD mobile** | Managed apps, platform integrity/attestation where supported. | Limits on personal data collection and full-device control. |

### 20.2. Never Force Desktop EDR/MDM Onto Every Device

IoT gear cannot run desktop EDR. That does not justify unchecked access. Apply **segmentation, mTLS, allowlisted services, firmware validation, gateway enforcement, physical inventories, and time-bound exceptions**, matched to threat models and operational safety.

### 20.3. Ephemeral Machine Lifecycles

Continuously spun-up and torn-down VMs/pods must not hold long-lived credentials tied to reusable instance names. Use **short-lived workload identities/tokens** bound to runtime trust context. Device/node identity informs the decision alongside workload owner, service account, and resource authorization.

## 21. Securely Linking Device Trust With Workload Identity

A workload may request credentials from an identity provider based on:

1. **Workload identity:** permitted service principal, namespace, service account, or workload selector.
2. **Platform/host claims:** node/VM/cluster resides in a trusted environment when required.
3. **Execution context:** image, deployment, trust domain, service owner, and time constraints.
4. **Cryptographic proof:** verifiable keys/tokens/attestation.
5. **Authorization:** workload receives only minimal permissions on exact APIs/resources.

### 21.1. Overly Broad Role Example

A **`backup-reader`** job reads backups for one app. Even on an attested host with a valid device certificate, **never grant subscription-wide cloud `Owner`**. Host trust and service identity are prerequisites, not substitutes for **least privilege**.

### 21.2. Healthy Device Yet Invalid Workload

If a node passes posture checks yet runs a pod with an unauthorized service account or unapproved image, production tokens must be denied. Conversely, a valid workload identity running on a quarantined host may also be barred from minting new credentials per policy.

### 21.3. Machine-to-Machine mTLS and Trust Domains

In service meshes or distributed systems, mTLS authenticates **service/workload identities** using short-lived certificates. Explicitly track **trust domain, certificate issuer, service identity, key rotation, and scoped authorization** rather than conflating them with the underlying **physical device identity**.

## 22. Device Trust in IdP, SSO, and SCIM Workflows

### 22.1. IdP and Conditional Access

An IdP can consume UEM/MDM device signals, require `compliant device`, or verify device binding during login. Separate:

- **User token issued:** token minted.
- **Device signal evaluated:** checked from which authoritative source?
- **Device identity bound:** which device is the token/session actually bound to, if supported?
- **Resource authorization:** do APIs use that outcome to guard actions?

A valid token **lacking sufficient device claims** is not proof of a trusted device; a stale `compliant` claim does not replace live checks when policy demands re-evaluation.

### 22.2. SSO and Residual Sessions

SAML/OIDC SSO evaluates authentication when issuing assertions/tokens. Applications then maintain independent sessions. When a device switches to `NONCOMPLIANT` or `LOST`, **IdP blocking new sign-ins** does not instantly terminate live SaaS sessions.

Design for:

1. Risk-aligned session lifetimes and re-authentication.
2. Token revocation/continuous access evaluation where supported.
3. Back-channel/front-channel logout or app-specific session termination where feasible.
4. API authorization verifying device context or gateway enforcement when needed.
5. Reconciliation and documented technical limits where instant cutoff is impossible.

### 22.3. SCIM Is Not a Device Posture Protocol

**SCIM** primarily standardizes **User/Group** provisioning across apps. It **does not inherently provide attestation, endpoint management, or device posture**. Hence:

- SCIM `active=false` disables app users without revoking device certificates.
- Removing a Group via SCIM does not automatically invalidate all sessions or PATs.
- Device trust must come from **IdP/UEM/PKI/EDR/conditional access** and be enforced at targets per design.
- Person–Account–Device links may need separate inventory/correlation outside SCIM `User`.

### 22.4. RBAC/ABAC and Devices

RBAC evaluates role permissions, while ABAC adds conditions:

~~~text
ALLOW report.export
IF subject.role includes "finance-exporter"
AND subject.engagementState == ACTIVE
AND device.trustDecision == ACCEPTABLE_FOR_HIGH_RISK
AND deviceEvidence.fresh == true
AND resource.tenantId == subject.authorizedTenant
AND session.authStrength satisfies policy
~~~

This is a **descriptive rule**, not a specific engine's syntax. When mandatory evidence is missing, return **`UNKNOWN/DENY/RESTRICT`** per sensitivity—never `ALLOW` by default on missing data.

## 23. Threat Model: How Can Device Trust Be Bypassed?

| Threat | Manifestation/Risk | Defense |
|---|---|---|
| **Device spoofing** | Client fakes hostname, IP, MDM ID, or headers. | Proof-of-possession, signed/asserted device evidence, server-side lookups. |
| **Credential theft/cloning** | Device keys or certs copied/abused. | Hardware-backed keys where suitable, revocation, rotation, key-use monitoring. |
| **Stale compliance** | Cached `"healthy"` signal persists after compromise. | Freshness TTLs, event propagation, risk re-evaluation. |
| **Malicious enrolled device** | Managed machine runs malware. | EDR/attestation/behavioral signals and least privilege. |
| **Compromised admin/UEM** | Attacker alters posture/ownership or policies via control plane. | SoD, privileged reviews, immutable audits, management-plane hardening. |
| **Lost/stolen device** | Machine retains sessions/certificates. | Asset incidents, credential/session revocation, device risk deny. |
| **Token replay** | Token extracted from valid machine and replayed elsewhere. | Sender-constrained tokens where supported, short TTLs, audience/scope/resource checks. |
| **Trust assertion forgery** | App trusts `trusted=true` request headers. | Accept assertions only from trusted proxies/issuers; verify integrity. |
| **Cross-tenant confusion** | Device IDs/certs accepted in wrong namespace. | Issuer/tenant namespaces and strict resource mapping. |
| **Enrollment abuse** | Rogue device registers as a valid asset. | Enrollment authorization, hardware/ownership verification, anomaly alerts. |
| **Offline device** | MDM loses telemetry; wipe unexecuted. | Server-side deny, mark stale, revoke credentials. |
| **Physical compromise** | IoT device physically tampered with; keys/firmware altered. | Tamper controls, firmware validation, segmentation, asset inspection. |

**No single signal mitigates every threat.** Combine controls based on endpoint type, data sensitivity, platform capabilities, and operational cost.

## 24. Revoking Device Trust: Decisions, Certificates, Sessions, and Effective Access

Revoking trust is never a single command. When a device is lost, noncompliant, or retired, address **multiple access paths**.

### 24.1. Recommended Handling Sequence

~~~mermaid
flowchart TD
    A["Lost / Risk / Retire / Leaver event"] --> B["Resolve deviceId + owner<br/>affected accounts + sessions"]
    B --> C["Mark device REVOKED/UNTRUSTED<br/>in authoritative registry"]
    C --> D["Notify IdP / Conditional Access<br/>ZTNA / APIs"]
    C --> E["Revoke certificates / keys<br/>and workload credentials"]
    C --> F["Terminate/limit sessions<br/>tokens where supported"]
    C --> G["MDM wipe/isolate when appropriate<br/>record delivery/confirmation"]
    D --> H["Readback target states<br/>test authorized access paths"]
    E --> H
    F --> H
    G --> H
    H --> I{"All required paths verified?"}
    I -->|"Yes"| J["REVOKED_VERIFIED<br/>Audit + close"]
    I -->|"No"| K["Exception / Incident<br/>owner + mitigation + dueAt"]
    K --> H
~~~

### 24.2. Revocation Layers

| Layer | State to Reconcile | Potentially Incomplete Items |
|---|---|---|
| **Device registry** | Device state `LOST/REVOKED/RETIRED`. | Other PEPs unaware of new state. |
| **IdP/conditional access** | Device blocked for new sign-ins. | Old SSO sessions persist. |
| **PKI** | Cert revoked/expired, CA/status updated. | Stale CRL/OCSP caches or PEP skips revocation. |
| **MDM/UEM** | Unenroll/retire/wipe queued/confirmed. | Offline device hasn't received command. |
| **EDR/ZTNA** | Isolation or access policy applied. | API path bypassing ZTNA. |
| **SaaS/apps** | Sessions/roles/tokens blocked per support. | App-local passwords and dedicated PATs. |
| **Cloud/workloads** | Temporary credentials, role assumption, trust checked. | Unexpired tokens or independent service principals. |

### 24.3. `VERIFIED` Conclusions Must State Scope

~~~text
Device D-101:
  IdP new sign-in: DENIED_VERIFIED
  VPN mTLS certificate: REVOKED_VERIFIED
  SaaS A session: TERMINATED_VERIFIED
  SaaS B local session: UNVERIFIABLE
  MDM wipe: REQUESTED_DEVICE_OFFLINE

=> Never report "100% of access paths revoked."
~~~

For SaaS B and offline wipes, log **owner, severity, due date, and mitigations**; block at resource/network layers, shorten session lifetimes, or handle credentials within system capabilities.

### 24.4. Never Wait for Devices to Come Online Before Blocking Server-Side

Remote wipe and EDR isolation need connectivity. When a device is stolen and offline, prioritize **server-side deny, IdP device state, cert/key revocation, gateway/app sessions, and PATs** per policy. Assess local data exposure based on disk encryption status.

## 25. Actions When a Machine Loses Trustworthiness

### 25.1. Investigation and Mitigation Flow

1. **Identify signal:** EDR `HIGH_RISK`, lost device, stale MDM, failed attestation, rogue enrollment...
2. **Verify source and time:** `deviceId`, tenant, source trust, `observedAt`, risk tier, false positives, or missing data?
3. **Assess impact:** which users/workloads, sessions/tokens, and accessible resources?
4. **Apply temporary policy:** `DENY/RESTRICT/quarantine` or demand remediation per risk tier.
5. **Investigate root cause:** malware, lost asset, broken agent, patch lag, key compromise, trust misconfiguration.
6. **Remediate root cause:** patch, recover endpoint, rotate keys, re-enroll, or replace device as needed.
7. **Verify actual state:** read back MDM/IdP/PEP and test authorized scenarios.
8. **Audit and re-enable:** restore trust only with policy-compliant evidence—never by flipping a manual boolean.

### 25.2. Routine Posture Failures vs. Security Incidents

| Situation | Treat As | Minimum Requirements |
|---|---|---|
| Machine missing patch within grace window. | Remediation per update policy. | Freshness, resource risk tier. |
| MDM check-in late due to network outage. | `UNKNOWN/STALE`; recheck connectivity. | Never default to compliant. |
| EDR confirms high-risk malware behavior. | Security incident/containment. | Restrict access, preserve evidence. |
| Device private key suspected leaked. | Credential incident. | Revoke/rotate, review tokens/sessions and usage. |
| Lost laptop holding sensitive data. | Asset/security/privacy incident per policy. | Block access, check encryption and reporting obligations. |
| Leaver fails to return device. | Offboarding/asset recovery and security review. | Server-side block, record risk, reclaim asset. |

### 25.3. Avoid Destroying Evidence

On suspected compromise, wiping immediately can destroy forensic evidence. Response must balance **containment, data protection, and evidence preservation**. Never delete logs or endpoint artifacts just to force a compliant badge.

## 26. Managing Trust When Data Sources Fail or Desynchronize

In practice, MDM, EDR, IdP, PKI, ZTNA, and apps exhibit varying latencies.

### 26.1. Challenging States

| Scenario | Risk | Policy Handling |
|---|---|---|
| **MDM outage** | Cannot fetch fresh compliance. | `UNKNOWN/STALE`; restrict by sensitivity and continuity. |
| **EDR feed delayed** | `HIGH` risk hasn't reached IdP. | Event integration, freshness thresholds, and delay audits. |
| **CA/OCSP unavailable** | Cannot check live revocation. | Explicit risk-based fail behavior; never mark revocation passed. |
| **Pending device enrollment** | Record exists yet key unproven. | Do not grant high trust before proof completes. |
| **Conflicting records** | MDM says compliant; asset registry says stolen. | Enforce source-authority and risk precedence; never average signals. |
| **Out-of-order JML events** | Old Mover overwrites new Leaver. | Source versions, `effectiveAt`, idempotency, reconciliation. |
| **Tokens issued before risk signal** | Old sessions keep running. | Session enforcement, token lifetimes, revocation support. |
| **Time skew** | Attestation/certs fail validity checks. | Clock synchronization, timezones, trusted timestamps. |

### 26.2. Scope Fail-Closed and Fail-Open Accurately

"Fail closed" does not always mean **halting every system** when MDM lags 10 minutes; for emergency or OT services, availability may also be a safety requirement. Policy must state:

- **Ultra-sensitive resources:** `DENY` or allow only pre-approved alternatives when evidence lacks.
- **Low-risk resources:** may allow restricted/short-TTL access if policy permits.
- **Continuity incidents:** controlled emergency channels with auditing, time limits, and post-event review.
- **All cases:** record `UNKNOWN`; never convert missing signals into `compliant=true`.

### 26.3. Delayed Events vs. Current State

~~~text
09:00  D-101: COMPLIANT (MDM version 104).
09:10  D-101: LOST, policy blocks (asset version 22).
09:12  An old job replays COMPLIANT from 09:00.

Correct outcome:
    D-101 stays blocked.
    Old MDM event cannot overturn the active LOST state.
~~~

Enforcement needs **source-of-authority precedence, versions/timestamps, and conflict-resolution rules**, never blindly writing the latest-arriving message into a `trusted` field.

## 27. Device Trust Data Model and Auditing

### 27.1. Entities to Keep Distinct

| Entity | Typical Data | Role |
|---|---|---|
| **`DeviceRecord`** | `deviceId`, tenant, platform, `lifecycleState`, `registeredAt`. | Device identity. |
| **`AssetAssignment`** | `assetId`, owner person/team, engagement, `assignedAt`, `returnedAt`. | Ownership and custody. |
| **`Enrollment`** | `mdmRecordId`, `enrollmentMethod`, `managementState`, `policyVersion`. | Device management. |
| **`DeviceCredential`** | `credentialId`, key type, cert issuer/serial, `expiry`/`revocationRef`. | Possession proof. |
| **`PostureEvidence`** | source, `observedAt`, `receivedAt`, signals, `evidenceTTL`. | State evidence. |
| **`AttestationEvidence`** | verifier, claims/measurements, `nonceRef`, `trustAnchorRef`, `verifiedAt`. | Attestation/measurement scope. |
| **`DeviceTrustDecision`** | `decisionId`, `deviceId`, resource/action, result, `policyVersion`, `asOf`. | Contextual decision. |
| **`SessionBinding`** | `sessionId`, `deviceId`, user/workload ID, `issuedAt`, `expiresAt`. | Session-to-device binding if present. |
| **`RevocationTask`** | target, action, `requestedAt`, `providerResponse`, `verifiedAt`. | Multi-target revocation. |
| **`RiskException`** | reason, `riskOwner`, controls, `expiresAt`, status. | Tracking unverifiable paths. |

### 27.2. Synthetic JSON Example

~~~json
{
  "eventType": "DEVICE_TRUST_DECISION",
  "decisionId": "device-dec-202612-0142",
  "deviceId": "corp-device-0101",
  "tenantId": "tenant-a",
  "assetId": "asset-laptop-108",
  "ownerSubjectId": "person-1042",
  "engagementId": "EMP-5812",
  "lifecycleState": "ASSIGNED",
  "deviceCredentialRef": "cert-ref-411",
  "managementState": "MANAGED",
  "posture": {
    "compliance": "COMPLIANT",
    "edrRisk": "LOW",
    "diskEncryption": "ENABLED",
    "observedAt": "2026-12-01T08:58:00+07:00",
    "source": "uem-and-edr",
    "policyVersion": "device-baseline-v7"
  },
  "resourceId": "finance-reporting",
  "action": "report.export",
  "subjectAuthorization": "PERMITTED",
  "deviceDecision": "ACCEPTED_FOR_RESOURCE",
  "decisionAt": "2026-12-01T09:00:00+07:00",
  "accessPolicyVersion": "conditional-access-v12",
  "evidenceRefs": ["posture-881", "device-proof-219"]
}
~~~

This schema is an **internal example**, not a standard IdP, SCIM, MDM, or X.509 response. `ACCEPTED_FOR_RESOURCE` applies to **that specific resource/action at that point in time**, never making the device globally trusted.

### 27.3. Data Integrity Invariants

~~~text
deviceTrustDecision must reference trusted evidence source
deviceTrustDecision must include policyVersion + evaluatedAt
deviceId must be namespaced by issuer/tenant
posture.evidenceAge must satisfy policy freshness
REVOKED device cannot become trusted from stale COMPLIANT event
VERIFIED revocation requires target evidence, not only task ACK
owner reassign must preserve identity/audit history, not blindly transfer keys
~~~

These are **design invariants**, not a single standard's syntax. Systems also need concurrency/version controls and correction workflows when authoritative sources change.

## 28. Case Study 1 – Verified User, Untrusted Laptop

**Hypothetical context:** Lan is an `ACTIVE` Finance employee holding `report.export`. Lan signs into SSO with MFA from a brand-new personal laptop unenrolled in UEM to export sensitive data.

### 28.1. Signals

| Data | Hypothetical Result |
|---|---|
| User authentication | Succeeded, MFA passed. |
| HRIS/Engagement | `ACTIVE`. |
| Role/authorization | `report.export` in right tenant. |
| Device identity | No trusted device record. |
| Device management | Unmanaged. |
| EDR/posture evidence | Missing, unverifiable. |
| Resource sensitivity | High: customer data export. |

### 28.2. Decision and Options

**Never:** "User MFA passed so permit export." Device trust lacks evidence per high-risk policy.

**Acceptable:** deny export from ineligible machines while providing valid paths: corporate managed laptop, hardened VDI, or specific app-managed policies. For lower-risk resources, read-only access may be allowed if policy permits.

### 28.3. Lesson

Device trust does not replace user authorization, yet **existing user privileges do not override endpoint risk**. Define exact evidence requirements per action tier.

## 29. Case Study 2 – Compliant Laptop Lost After Leaver

**Hypothetical context:** employee Minh finishes employment at 17:00 without returning the corporate laptop. MDM still shows `COMPLIANT` from 16:45; the device is offline. A VPN certificate remains valid until next month.

### 29.1. Timeline

| Hypothetical Time | Event | Meaning |
|---|---|---|
| **16:45** | MDM logs `COMPLIANT`. | Pre-Leaver snapshot only. |
| **17:00** | HRIS Leaver takes effect. | User entitlements are no longer valid. |
| **17:01** | IdP disables account. | Blocks many new logins, not necessarily all sessions. |
| **17:03** | Asset owner flags laptop unreturned, `LOST_PENDING`. | Asset risk governance required. |
| **17:04** | UEM sends remote wipe; device offline. | `WIPE_REQUESTED`, unverified. |
| **17:05** | PKI starts device certificate revocation. | Must verify gateways received status. |
| **17:08** | VPN/ZTNA readback rejects revoked credential. | One access path verified. |
| **17:10** | SaaS A session closure unverifiable. | Exception needs owner; never assume safe. |

### 29.2. Required Reporting

~~~text
Person/Engagement: TERMINATED
Device asset status: NOT_RETURNED / AT_RISK
IdP user: DISABLED_VERIFIED
VPN cert: REVOKED_VERIFIED (at checked gateway)
MDM wipe: REQUESTED, device offline
SaaS session: UNVERIFIABLE
Risk exception: OPEN with owner and mitigation
~~~

**Never report:** "Device trust still PASSES because MDM is compliant" or "Data erased because wipe request returned success."

### 29.3. Lesson

**Leaver lifecycles invalidate eligibility faster than posture telemetry updates.** Trust and access must react to HRIS and asset/security events rather than relying on one MDM boolean.

## 30. Case Study 3 – Server Holds Valid Certificate Yet Host Risk Rises

**Hypothetical context:** a VM running `orders-service` holds an unexpired mTLS certificate and a workload principal permitted to call `payments-api`. EDR reports anomalous behavior after the VM is tampered with, yet mTLS handshakes still succeed.

### 30.1. Decision Layers

| Layer | State | Conclusion |
|---|---|---|
| **Workload identity** | `orders-service` valid. | Service principal authenticated per trust. |
| **mTLS** | Handshake succeeded. | Key/cert accepted; says nothing about host safety. |
| **Host/Device posture** | EDR `HIGH_RISK`. | Fails policy conditions for sensitive access. |
| **Authorization** | Service allowed to call an API set. | Does not mean requests right now should pass. |
| **PEP** | Must check risk signals and deny/restrict. | Where the final decision executes. |

### 30.2. Sensible Remediation

1. Verify alert, risk level, and exact VM/node.
2. Restrict connections/credentials per incident runbook without needlessly amplifying disruption.
3. Remediate VM: isolate/rebuild from approved images if needed.
4. Rotate or revoke suspected-compromised credentials rather than waiting for cert expiry.
5. Re-verify workload identity, host trust, and service authorization.
6. Re-enable access only after evidence and policy pass.

**Lesson:** **mTLS authenticated** does not mean **trusted host** or **authorized action right now**.

## 31. Case Study 4 – Reassigning a Laptop From SRE to Finance

**Hypothetical context:** a laptop is issued to SRE A with local admin tools and production SSH configs. After A Moves, the laptop is handed to Finance employee B. The asset registry updates only the owner's name, leaving old OS profiles, SSH keys, and device certificates intact.

### 31.1. Questions to Answer

- The laptop retains its old `deviceId`; did that credential authenticate **the device** or **person A**?
- Were SSH keys linked to A's SRE accounts/roles?
- Do local admin grants and privileged sessions remain?
- Was old work data handled under retention/privacy policies?
- Does B qualify to use the machine under Finance security policies?
- Does re-enrollment/rekeying leave dual credential paths running in parallel?

### 31.2. Desired Outcome

After handover, the system should ensure:

1. New owner verified from asset/HRIS.
2. A's data/profiles/credentials handled per policy.
3. Device re-enrolled and keys/certs rotated/rebound where required by the trust model.
4. A's local admin, SSH keys, PAM eligibility, and sessions revoked.
5. Device posture re-evaluated and apps grant only B's permissions.
6. Audit retains former owner history **without leaving A any active rights**.

**Lesson:** "machine stays compliant" does not prove **permissions, secrets, and data were cleanly handed over**.

## 32. Testing Device Trust: From Certificates to Effective Access

A device trust policy is ineffective if testing checks only `"Managed"` in the UI. Run **negative tests, positive tests, boundary tests, outage tests, and reconciliation** at real PEPs.

### 32.1. Suggested Test Matrix

| Test ID | Preconditions | Authorized Test Action | Expected |
|---|---|---|---|
| **DT-01** | User `ACTIVE`, managed/compliant, valid role. | Access in-scope resource. | `ALLOW` with audit/policy version. |
| **DT-02** | User `ACTIVE`, managed/compliant, no business permission. | Call API of another role. | `DENY` per authorization. |
| **DT-03** | User `ACTIVE`, device unregistered. | Request high-risk data export. | `DENY/RESTRICT` per policy. |
| **DT-04** | Managed device yet `NONCOMPLIANT`. | Sign into admin console. | `DENY/REMEDIATE` per policy. |
| **DT-05** | Device evidence past TTL. | Reuse prior session token. | Re-evaluate/`RESTRICT`/`DENY` per resource risk. |
| **DT-06** | Device status `LOST/REVOKED`. | Present old device cert through gateway. | `DENY` if PEP checks revocation properly. |
| **DT-07** | Expired certificate. | Attempt mTLS auth. | `DENY` on certificate validity. |
| **DT-08** | Unexpired cert from untrusted CA/issuer. | Attempt mTLS auth. | `DENY`, reject trust chain. |
| **DT-09** | Cert belonging to `tenant-b`. | Request `tenant-a` resource. | `DENY` unless cross-tenant trust permitted. |
| **DT-10** | Client sends self-declared `deviceId` without key proof. | Send `trusted=true` claim. | `DENY/UNKNOWN`, ignore client claim. |
| **DT-11** | User `TERMINATED`, machine still compliant. | Attempt resource access. | `DENY` on user lifecycle. |
| **DT-12** | Mover dropped admin role, machine still compliant. | Attempt admin action. | `DENY` on updated entitlements. |
| **DT-13** | Device hits EDR `HIGH_RISK` post-sign-in. | Use old session on sensitive data. | Block or document enforcement gap/latency. |
| **DT-14** | MDM outage, no fresh posture. | Request high-risk resource. | `UNKNOWN` handled per policy; never auto-`PASS`. |
| **DT-15** | Device reassigned A → B. | Use A's credential/session. | Zero remaining access for A. |
| **DT-16** | Unmanaged BYOD with user MFA. | Low-risk read vs high-risk export. | Distinct outcomes per resource policy. |
| **DT-17** | Healthy host yet workload principal lacks role. | Call protected API. | `DENY` on workload authorization. |
| **DT-18** | Workload has role yet host attestation fails. | Request prod credential when host trust required. | `DENY/QUARANTINE` per policy. |
| **DT-19** | Device cert revoked while PEP holds stale cache. | Measure access/revocation propagation. | Detect window and mitigate; never claim instant revocation. |
| **DT-20** | Device disconnected with wipe queued. | Test gateway/API access. | Blocked server-side; wipe remains `PENDING`. |
| **DT-21** | IdP flags new compliance while app keeps old session. | Check API rights in app. | Matches enforcement contract; mark unverified if untestable. |
| **DT-22** | Device signs challenge with wrong key. | Device authentication. | `DENY`; reject unverified self-claimed identity. |

Expected outcomes reflect **illustrative policy targets**, not universal response codes for all IdPs/UEMs/PEPs. A policy permitting restricted access on missing posture should expect `RESTRICT` rather than `DENY`.

### 32.2. Documenting Decisions and Target States

A typical test record captures:

~~~text
Test case ID: DT-06
Policy: DEVICE-ACCESS-HIGH-RISK / version 12
Subject: test-person-1042 (ACTIVE)
Device: test-device-0101 (REVOKED)
Credential: cert-ref-411 (revoked)
Resource: staging-admin-api
Expected: DENY
Actual at IdP/PEP: DENY
Session: blocked/terminated within documented scope
Evidence: traceId + gateway log + device registry readback
Cleanup: verified, no test privileges remain
~~~

**Never check only HTTP 403 or UI banners.** Verify no new sessions/tokens/grants are minted, actor/device audits align, and no unprotected alternate paths exist.

### 32.3. Testing Attestation

Where attestation is supported, test:

- Valid chain/nonce, device binding, acceptable measurements → `PASS` per policy.
- Replayed old nonce → reject.
- Invalid signature/certificate/issuer → reject.
- Attestation evidence from another device or tenant → reject.
- Unacceptable measurements/firmware → handle per risk.
- Platform lacking attestation support → never fabricate `PASS`.
- Expired evidence → require fresh evaluation.

**Attestation verifiers need independent trust roots and logic.** If unit tests reuse the same function as both expected oracle and evaluator, bugs in both go undetected.

### 32.4. Timing and Concurrency Tests

Test scenarios:

1. Device marked `LOST` right as conditional access issues a token.
2. Certificate revoked while a long-lived mTLS session is open.
3. HRIS Leaver arrives right after IdP mints a token.
4. Old MDM compliance event replays after a fresh risk/quarantine event.
5. Two tenants issue identical string device IDs.
6. UEM re-enrollment creates a new record while the old record remains trusted.
7. New role granted while device trust is downgraded.

General expectation: **no stale event or approval may overwrite an active blocking state**; where eventual consistency creates brief windows, document SLAs and risk-window evidence.

### 32.5. Protecting Test Environments

Never steal real devices, damage hardware, deploy malware, or isolate production systems to test. Use **fixtures, test hardware, mock postures, test CAs, staging tenants, and authorized testing**. Clean up and reconcile all test certificates/credentials/device principals afterward.

## 33. Auditing, Reporting, and KPIs for Device Trust

### 33.1. What Must Logs Answer?

A trust decision should trace:

1. **Who/which workload** requested the action, with trusted user/account ID?
2. **Which device** participated, proven by which credential/key/attestation?
3. **Which posture source** was used, updated when, under which policy version?
4. **Which resource/action** was requested and which role/ABAC conditions applied?
5. **What did the PDP return**, why (reason code), and how did the PEP enforce it?
6. When a device turned `LOST/REVOKED/NONCOMPLIANT`, which **sessions/tokens/certs** were handled?
7. Are any **paths unobservable**, and do open exceptions have owners and deadlines?

### 33.2. Useful KPIs

| KPI | Calculation/Interpretation | What It Reflects |
|---|---|---|
| **Managed device coverage** | In-scope managed devices enrolled ÷ required population. | UEM coverage, not absolute safety. |
| **Trusted device decision coverage** | Policy decisions backed by identity + posture evidence ÷ in-scope decisions. | Completeness of trust enforcement. |
| **Posture freshness compliance** | Evidence within TTL ÷ evidence used for freshness-required decisions. | Currency of evaluated data. |
| **High-risk devices with access** | `HIGH_RISK` devices confirmed retaining sensitive paths. | Urgent remediation risk. |
| **Unknown/stale posture rate** | Decisions lacking fresh posture ÷ in-scope decisions. | Telemetry gaps. |
| **Device identity mapping coverage** | Devices/assets mapped to trusted owners/workloads ÷ mandatory fleet. | Orphan/shared mapping risk. |
| **Certificate expiry/revocation hygiene** | Expired or should-be-revoked credentials still accepted. | PKI and PEP revocation quality. |
| **Revocation verification latency** | `verifiedAt - requiredRevokeAt` by risk tier. | Residual exposure duration. |
| **Session residual access** | Sessions/tokens executing after device revocation/lifecycle events. | Enforcement effectiveness. |
| **Lost/retired devices still accepted** | `LOST/RETIRED` devices still accepted by PEPs. | Device lifecycle drift. |
| **JML device offboarding completion** | Leavers/transfers with verified device-path cutoff ÷ required paths. | Closure of human and device rights. |
| **Unmanaged high-risk access attempts** | Requests from non-compliant devices to sensitive resources. | Exposure/users needing remediation. |
| **Posture recovery time** | Time from `NONCOMPLIANT` to `VERIFIED` compliant. | User support responsiveness. |
| **Exception aging** | Overdue trust exceptions or those missing owners/mitigations. | Risk debt. |
| **Test cleanup completeness** | Test credentials/sessions confirmed revoked ÷ total fixtures created. | Test environment hygiene. |

### 33.3. Reports Must State Scope and Denominators

If an enterprise has 500 managed laptops and 1,000 unmanaged BYOD units, never report "100% of devices compliant" just because **500/500 managed laptops passed**. Specify **device population, BYOD/IoT coverage, tenant, platform, time range, and devices lacking telemetry**.

### 33.4. Operational Report Template

~~~text
DEVICE TRUST – OPERATIONAL REPORT (ILLUSTRATIVE)
As-of: 2026-12-01 10:00 +07:00
Scope: Managed corporate laptops at tenant-a only

In-scope devices: 500
Managed/enrolled: 490
Compliant with fresh evidence: 461
Noncompliant: 19
Posture unknown/stale: 10
Not enrolled: 10

Untrusted devices with confirmed active sensitive access: 3
Lost devices with revocation not fully verified: 2
Open certificate/session revocation exceptions: 4

Immediate actions:
  - Block/contain confirmed high-risk access.
  - Resolve missing enrollment and stale posture.
  - Verify pending certificate/session revocation.
  - Review scope not covered: BYOD, IoT, workloads.
~~~

Numbers are **illustrative only**, not real organizational metrics. The 490 managed devices split into 461 compliant + 19 noncompliant + 10 unknown/stale. Never conclude 461/500 equals the "overall security level," as risk also depends on authorization, resources, sessions, and out-of-population devices.

## 34. Operating Model and RACI Responsibilities

| Role | Responsibility |
|---|---|
| **IAM/IdP owner** | Device/subject correlation, conditional access, and token/session enforcement. |
| **UEM/MDM owner** | Enrollment, baselines, compliance signals, quarantine/wipe workflows. |
| **Endpoint/SOC/EDR owner** | Threat telemetry, incident triage, isolation, and recovery. |
| **PKI/certificate owner** | Issuance, device binding, rotation, CA trust, and revocation. |
| **Asset/IT owner** | Device issuance/reclamation, handoffs, inventory, and disposal. |
| **HR/JML owner** | Engagement `effectiveAt`, managers, Joiner/Mover/Leaver events. |
| **Application/resource owner** | Resource sensitivity, PEP enforcement, session revocation support. |
| **Cloud/workload owner** | Host/workload trust, service credentials, and least privilege. |
| **Security governance** | Risk-tier policies, exceptions, SoD, audit requirements. |
| **Privacy/compliance** | Purpose limits on device data, BYOD disclosure, and regulatory retention. |

### 34.1. Defining Authoritative Sources per Attribute

Not every team owns one combined flag:

- HRIS is authoritative for **Engagement** if specified by the organization.
- Asset inventory owns **physical custody**.
- MDM/UEM owns **enrollment/compliance evidence**.
- EDR owns **threat telemetry**.
- PKI/issuer owns **credential issuance/revocation**.
- IdP/PEP owns **policy enforcement at integrated points**.

When signals conflict, enforce **precedence rules by state type and risk**, rather than blindly trusting whichever system posted last.

### 34.2. Change Management

Modifying **compliance policies, CA trust, conditional-access rules, role catalogs, MDM connectors, or session TTLs** can impact thousands of users. Before rolling out:

1. Impact analysis by OS, device class, role, app, and risk tier.
2. Pilot on an authorized test tenant/cohort.
3. Verify both **legitimate users succeed** and **ineligible devices are blocked**.
4. Prepare safe rollback/continuity without blanket admin bypasses.
5. Monitor during rollout and audit policy versions.
6. Reconcile post-deployment to catch drift.

## 35. Common Device Trust Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Treating enrolled as permanently trusted** | Stale/noncompliant machines keep access. | Fresh posture + lifecycle/credential evidence. |
| **Assuming MDM compliant means malware-free** | Misses EDR and runtime threats. | Combine risk telemetry, policy, and resource checks. |
| **Using IP/VPN as device identity** | NAT, spoofing, and shared networks misidentify machines. | Trusted credential/device binding. |
| **Trusting client-sent `trusted=true` headers** | Posture easily forged. | Signed/verified evidence, server-side lookups. |
| **mTLS success ⇒ grant all permissions** | Device authenticated yet user/workload lacks entitlement. | RBAC/ABAC and resource-level authorization. |
| **Passkey/MFA success ⇒ device compliant** | User verified yet endpoint unhealthy. | Check device posture separately. |
| **OAuth device code flow ⇒ trusted device** | Confuses OAuth flow with security posture. | Enrollment, proof-of-possession, and compliance evidence. |
| **Skipping certificate revocation checks** | Lost machines/leaked certs keep connecting. | PKI lifecycle + revocation enforcement audits. |
| **Using overly stale compliance caches** | Decisions rely on outdated health. | TTLs, freshness, and event-driven re-evaluation. |
| **Blocking only new logins when device `LOST`** | Existing app sessions stay alive. | Session/token/PEP revocation where supported. |
| **Treating queued remote wipe as erased data** | Offline machines retain data. | Separate queued vs confirmed; mitigate server-side. |
| **Only disabling Leaver account** | Device certs, PATs, VPN, or local sessions survive. | Multi-target offboarding and readback. |
| **Reassigning laptop by email alone** | Old local profiles, keys, and rights persist. | Reassign/re-enroll and clean credentials. |
| **Giving all workloads on healthy host identical rights** | Cross-service privilege escalation. | Workload identity, scoping, and service authorization. |
| **Ignoring BYOD privacy** | Over-collection and loss of trust. | Data minimization, transparency, app/VDI options. |
| **No plan for MDM/IdP outages** | Ad-hoc bypasses or emergency paralysis. | Continuity policy, controlled break-glass, post-review. |
| **Old MDM event overwrites `LOST`/Leaver** | Trust silently re-enabled out of order. | Source versions, precedence, idempotency. |
| **Closing incidents on one API 200** | Target permissions/sessions may remain open. | Target readback and scoped verification. |

## 36. Device Trust Implementation Checklist

### 36.1. Identity, Evidence, and Architecture

1. Are **device identity, enrollment, management, compliance, trust, and authorization** clearly separated?
2. Does each device have a **tenant/issuer-scoped ID and reliable owner/asset or workload mapping**?
3. Are **device credential proof-of-possession**, issuer/CA trust, and lifecycles implemented where required?
4. When using **attestation**, are nonces, trust anchors, key/device bindings, measurements, and freshness verified?
5. Are certificate **issuance, expiry, rotation, and revocation** governed?
6. Does MDM/UEM record **enrollment state, compliance policy version, `observedAt`, and check-in freshness**?
7. Does EDR/OS posture distinguish **healthy, high-risk, offline, stale, and unsupported**?
8. Are **client-supplied IPs, hostnames, serials, headers, or `compliant=true`** rejected as sole proof?

### 36.2. Decisions and Enforcement

9. Does conditional access combine **user/workload identity, role/entitlement, device risk, action, resource, and session context**?
10. Do different resource risk tiers enforce **tiered trust policies and mitigations**?
11. Are enforcement points placed at **IdP/ZTNA/API/apps**, avoiding UI-only protection?
12. Are **RBAC/ABAC and SoD** checked independently of device trust?
13. Are passkeys/MFA, device certificates, platform attestation, and OAuth device authorization flows kept distinct?
14. Is handling defined for **posture `UNKNOWN/STALE`, MDM outages, and failed CA revocation checks**?
15. Are **active sessions re-evaluated or time-bounded** when posture shifts?
16. Are **risk signal → PDP → PEP** latencies and residual session/token paths assessed?

### 36.3. Joiner–Mover–Leaver and Machine Accounts

17. Does Joiner verify **Start date, Person/Engagement, device assignment, and baseline posture** before unlocking business rights?
18. Does Mover update **old/new entitlements, job-tier policies, local admin, and active sessions**?
19. Does Leaver revoke **IdP/SSO, VPN/ZTNA, device certs, PAM, PATs/API keys, app sessions, and asset assignments** within scope?
20. Are **offline/lost** devices blocked server-side instead of waiting for remote wipe?
21. Does Rehire enforce a **new Engagement** without resurrecting old credentials/roles?
22. Does device handover address **local data, profiles, keys, re-enrollment, and owner binding**?
23. Do BYOD/Contractor/shared devices clarify **scope, privacy, trust issuers, and alternative access**?
24. Do servers/IoT/OT/workloads maintain **host trust separate from workload/service identities**, avoiding conflating machines and pods?

### 36.4. Revocation, Auditing, and Quality

25. Are **revoke requested, provider acknowledged, and effective-access revoked verified** separated?
26. When certs revoke, are gateways/PEPs verified to reject within **committed scope and latency**?
27. Are **stale events, out-of-order JML, device re-enrollment, and duplicate records** handled?
28. Do risk exceptions include **owner, severity, compensating controls, expiry, and reviews**?
29. Do audits capture **`deviceId`, `subjectId`/`workloadId`, action, resource, evidence versions, policy, and decision timestamp**?
30. Are **credentials, cert private keys, tokens, PII, and sensitive device metadata** protected in reports/logs?
31. Do tests cover **positive/negative, stale, lost, revoked, mTLS, attestation, JML, sessions, and BYOD**?
32. When tests fail or cannot run, are they logged as **`FAIL/BLOCKED/INDETERMINATE`** rather than `PASS`?
33. Are test device credentials/accounts **cleaned up and read back** properly?
34. Do KPIs report **coverage, posture freshness, untrusted access, revocation latency, residual sessions, ownerless devices, and exception aging**?
35. When systems lack posture/session readback, do reports disclose **observability limits**?
36. Do **emergency access and post-review** designs avoid total dependence on an outaged infrastructure while controlling risk?

## 37. Conclusion: Device Trust Must Be Evidence-Backed and Time-Bounded

Device trust is an ongoing process, not a one-time sticker placed on a machine.

~~~text
PROPERLY IDENTIFIED DEVICE
    deviceId + asset/owner + cryptographic identity
                    ↓
TRUSTWORTHY EVIDENCE
    MDM/UEM + EDR + PKI/attestation + freshness
                    ↓
CONTEXTUAL EVALUATION
    Person/Engagement or Workload + Resource + Action + Risk
                    ↓
DECISION AND ENFORCEMENT
    Allow / Step-up / Restrict / Deny at IdP/PEP
                    ↓
CONTINUOUS MONITORING
    Posture drift + Device lifecycle + JML + Sessions/tokens
                    ↓
REVOCATION AND VERIFICATION
    Certificates + Sessions + App/Cloud/API + Evidence
~~~

**Key takeaway:** **Device trust does not mean "registered device" or "unexpired certificate."** It requires **verified device identity, fresh posture/attestation evidence, accurate owner or workload binding, and resource-aware access decisions**. Even a compliant machine must never grant access to a Leaver or an unauthorized workload. Organizations must coordinate **IdP/SSO, UEM/MDM, PKI/mTLS, EDR, RBAC/ABAC, SCIM, and PAM** across **Joiner–Mover–Leaver**, addressing lost machines, runtime risk, and residual session/token rights. Control quality is proven by **actual permissions allowed or denied at target systems**, backed by audits, owners, and verifiable revocation.
