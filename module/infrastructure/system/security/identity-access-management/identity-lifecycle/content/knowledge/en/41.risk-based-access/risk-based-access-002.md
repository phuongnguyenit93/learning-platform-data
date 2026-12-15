# Risk Signals in Risk-based Access: Collecting, Evaluating, and Using Risk Signals for Access Control

A **risk signal** is an observation or analytical output that helps a system assess **threats associated with an identity, authentication session, device, network, action, resource, or access context**. A signal may be an observed fact such as "multiple consecutive failed logins," a verified attribute such as "device does not meet management policy," or an inference from a model such as "unusual activity pattern."

In **risk-based access**, a signal is **not** the final decision. An IP address on a suspicious list may raise caution; a session from a managed device may reduce some concern; deleting sensitive data may require stronger controls than viewing a public dashboard. The system must **combine signals with policy, confidence, validity windows, and granted entitlements** to choose an appropriate action.

For example, Lan uses her corporate account to log into an accounting application from a company device. Within minutes, the system sees two requests: reading an internal report and modifying a supplier's bank account details. Both originate from the same IP, yet the second operation **carries higher business risk**, so it may require additional verification and independent approval. **Risk signals** describe the context; **authorization/SoD** must still prevent one person from both creating and approving an unauthorized change, even when all authentication signals are "clean."

This lesson belongs to the **Risk-based access** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module covers **IAM identity lifecycle management across Joiner–Mover–Leaver**, from verification, account creation, and entitlement granting to review and revocation upon role changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Risk signals help detect suspicious changes across those stages, augmenting point-in-time decisions, but **never replace granting and revoking permissions based on valid authority**.

After this lesson, you will be able to identify risk signal categories; evaluate **provenance, freshness, quality, and spoofability**; design a collection–normalization–correlation–evaluation pipeline; distinguish signals from risk scores and policy decisions; build **step-up MFA, access restriction, blocking, or investigation** responses by risk level; handle false positives and missing signals; integrate with JML, IdP/SSO/SCIM, authorization, and service identities; and design audits, KPIs, and practical test suites.

> **Core principle:** A risk signal is merely **evidence with defined confidence and validity period**. Never convert a single signal directly into a conclusion that "the user is compromised," never auto-grant permissions solely because a risk score is low, and never bypass business controls just because authentication succeeded.

## 1. How do risk signals, risk scores, and access decisions differ?

Three concepts are frequently conflated:

| Component | Definition | Example |
| --- | --- | --- |
| **Risk signal** | Observation/attribute/assessment about a risk factor | `deviceManaged=false` |
| **Risk feature** | Normalized variable for system evaluation | `deviceAssurance=LOW` |
| **Risk score/level** | Aggregated evaluation output at a point in time | `riskLevel=HIGH` |
| **Policy decision** | Security action based on risk, entitlement, and policy | `STEP_UP_REQUIRED` |
| **Enforcement outcome** | PEP/IdP/API executing the decision | Require strong auth then allow, or Deny |
| **Business outcome** | Transaction result after authorization | Supplier change approved and committed |

Example:

```text
Signals:
  - Unmanaged device
  - Sign-in from new network
  - Action attempting to modify financial data

Evaluation:
  - Risk level: HIGH
  - Confidence: MEDIUM
  - Policy version: access-risk-v12

Decision:
  - Require step-up via phishing-resistant method
  - Mandate independent business approval
  - Do not auto-grant additional permissions

Outcome:
  - Step-up succeeds
  - But user lacks permission to edit bank details
  - API returns Deny
```

**Low risk does not create new permissions. High risk does not by itself prove fraud.** Entitlement is the foundational requirement; risk-based controls form an additional decision layer.

### 1.1. Authentication risk and transaction risk

- **Authentication risk:** probability/risk that an authentication attempt is not performed by the legitimate subject.
- **Session risk:** risk within an active session, such as session anomalies or hijacking.
- **Authorization/access risk:** risk of allowing a principal to execute an action on a resource in a specific context.
- **Transaction risk:** impact and anomaly indicators of a business transaction, such as changing a payout bank account or bulk exporting data.
- **Lifecycle risk:** risk from stale permissions lacking valid basis during Joiner–Mover–Leaver or provisioning drift.
- **Workload risk:** risk from service principals, credentials, workload posture, and trust configuration.

A well-designed system does not collapse everything into a single "high-risk user" score applied identically to every action.

## 2. Why can static RBAC/ABAC alone be insufficient?

RBAC answers which roles a subject holds. ABAC/PBAC allows evaluating subject, resource, and environment attributes. Yet many threats **change over time**:

- A device managed yesterday may be flagged unsafe today.
- An account may have just shown logins using leaked credentials.
- A session may have been issued tokens before HR published a Leaver event.
- A user with read permission begins exporting abnormal volumes.
- A service principal may have created a new credential outside workflow.
- An access request was properly approved, yet the source IP is currently abused.

Risk signals provide data so the system can **re-evaluate per session, action, and event**, rather than relying solely on roles/groups at sign-in time.

### 2.1. Example of two requests with the same role

| Attribute | Request A | Request B |
| --- | --- | --- |
| User role | `finance-reader` | `finance-reader` |
| Resource | Internal report | Internal report |
| Device | Corporate managed, compliant posture | Unfamiliar device |
| MFA session | Recently strong-authenticated | Old MFA, low assurance |
| Network | Familiar environment | Unverified ASN/proxy |
| Data requested | One report | Bulk export of many documents |
| Potentially appropriate outcome | Permit per policy | Step-up, restrict export, or review |

**Both still require resource-level authorization checks**. Risk signals do not legitimize `finance-reader` access for an unauthorized tenant.

## 3. Classification of risk signals

Signals can be grouped into multiple families and should not be limited to IP and geolocation alone.

| Group | Example signals | Key reminders |
| --- | --- | --- |
| **Identity/account** | Newly created account, password reset, recent role elevation, pending Leaver | Lifecycle events are not compromise by themselves |
| **Authentication** | Multiple failures, unfamiliar sign-in, MFA reset, phishing-resistant MFA | MFA success does not prove every action is legitimate |
| **Credential** | Exposed key, suspected token replay, overdue secret rotation | Credential status must be checked from a trusted source |
| **Device posture** | Managed/unmanaged, patch level, device compliance, EDR alert | Device signals can be stale or inaccurate |
| **Network/IP** | IP reputation, proxy/Tor/VPN signal, new ASN, unusual source | Legitimate NAT/VPN can cause false alerts |
| **Geo/travel** | New access region, physically implausible travel speed | GeoIP is only an estimate; check VPN/proxy |
| **Behavior/UEBA** | Rare access pattern, unusual hours, download spike | Models are easily skewed by job changes |
| **Application/resource** | Sensitive data, admin action, cross-tenant request | Action risk differs from identity risk |
| **Authorization/SoD** | Self-approval, role conflict, direct grant outside IGA | May be a policy hard deny, not just points added |
| **Session/context** | New session, token age, failed device binding, downgraded assurance | Consider token/session lifecycle and caching |
| **Threat intelligence** | IOC, malicious domain/IP, credential exposure alert | Data can be wrong or expired |
| **Workload/service** | CI job from unusual branch, non-standard cloud key creation, broadened trust | Not all identities have interactive MFA |
| **Control health** | IdP/EDR/SIEM failing, incomplete data | Never equate missing signals with "safe" |
| **Business transaction** | Bank account edit, exceeding limit, changing approver | Requires independent business policy |

## 4. Identity- and lifecycle-related signals

An account does not exist outside of time. JML and entitlement changes alter the risk context:

- A Joiner's account was just created, not yet completing mandatory enrollment.
- A Mover switched from maker to checker role, yet the old direct grant was not revoked.
- A Leaver took effect, yet the target account remains enabled.
- A user received an admin role outside an access request.
- A privileged group membership was recently modified.
- An account was re-enabled after disable without approval.
- The owner of a service identity departed, and credentials were not rotated.

### 4.1. Distinguishing authoritative state from heuristics

**HR Leaver effective** can be an **authoritative lifecycle state** requiring access denial per policy. It should not merely nudge a risk score slightly higher and still permit sign-in if offboarding obligations require Deny.

Similarly:
- Policy-defined SoD violations can be **hard constraints**.
- Out-of-scope roles can be denied independently of risk scores.
- A user not validly provisioned cannot use "low risk" to be granted permissions.

Risk-based access is an **additive control** and must never turn mandatory conditions into score-weighted options.

### 4.2. JML data must be versioned

A `Mover approved` event arriving after a Leaver has taken effect must not reactivate permissions. The risk signal pipeline must retain:
- Stable `identityId`.
- `sourceEventId`, `effectiveAt`.
- HR relationship version/generation.
- Processing timestamp and source.
- Current authoritative state.

## 5. Authentication signals: Password, SSO, and MFA

Common signals:

| Signal | Observation | Appropriate interpretation |
| --- | --- | --- |
| `failedLoginBurst` | Many login failures in a short window | Could be password spray, forgotten password, client bug |
| `newAuthenticatorEnrolled` | New factor added | Could be legitimate onboarding or takeover |
| `recentMfaReset` | Recent factor reset | Check approvals and recovery method |
| `phishingResistantMfa` | Session recently achieved strong assurance | Reduces certain risks; does not waive permission checks |
| `sessionAge` | Time since authentication | Evaluate against action sensitivity and policy |
| `idpSignInRisk` | IdP detected anomaly signs | Source output; requires provenance/confidence |
| `tokenReplaySuspected` | Signs of abnormal token reuse | Requires containment and verification |
| `federationTrustChanged` | Issuer/trust policy altered | May be valid but requires validation |

### 5.1. MFA is not a cure-all for every risk

If a user's session was just hijacked, requesting step-up can help depending on binding mechanisms, however:
- Attackers can perform MFA fatigue.
- Factor reset can be abused.
- A stolen session cookie can bypass the login flow if the backend does not re-enforce.
- Successful authentication does not allow bypassing SoD or resource authorization.

For high-risk actions, prioritize **phishing-resistant methods and context-bound authentication** where possible; do not use unlimited repeated OTP prompts as the default response.

### 5.2. Risk signals at IdP and API are not identical

The IdP may know about logins from a new device; the API knows the user is exporting sensitive data. Correlation is needed, without letting the API trust a self-supplied risk label from the client.

## 6. Device posture and device trustworthiness

Signals may include:
- Registered/managed device.
- Device meets compliance policy.
- Disk encryption, screen lock, OS/patch version.
- EDR malware alerts.
- Valid certificate/attestation.
- Device identifier bound to session.

**A Device ID is an identifier, not proof the device is always safe.** Posture can change after evaluation; data sources may go offline or report late.

### 6.1. Device freshness

Example:
- 09:00: MDM reports device COMPLIANT.
- 09:10: EDR detects a suspicious process.
- 09:12: App receives a privilege escalation request.

If the system merely caches COMPLIANT from 09:00 and misses the EDR alert, the decision may lack critical information. Every signal needs **observedAt, validUntil/TTL, and a staleness handling policy**.

### 6.2. Avoid simplistic discrimination by device type

A personal device does not default to malware; a corporate device does not default to absolute safety. Policies may require managed devices for **sensitive resources**, but should justify this by risk and provide valid access alternatives rather than judging the person from the device label.

## 7. Network, IP reputation, and geography

Network signals can help detect:
- IPs known to originate attacks.
- Proxy/VPN/Tor exit nodes per classification feeds.
- Unusual ASN/network paths.
- Logins from previously unobserved regions.
- Access across multiple IPs contradicting device/session binding.

### 7.1. GeoIP has margins of error

Location inferred from an IP may represent:
- A VPN exit point.
- A cloud proxy.
- A mobile carrier.
- Centralized NAT.
- IP registration location, not the physical device.

Therefore **never conclude "this person is in country X" from GeoIP alone**. Represent it as a *location estimate* with source, timestamp, and confidence.

### 7.2. Impossible travel

A system can compute **implied travel speed** between two logins:

\[
v = \frac{d(\text{location}_1,\text{location}_2)}{\Delta t}
\]

Where `d` is estimated distance and `Δt` is time difference. If speed exceeds a policy threshold, `impossibleTravelSuspected` may be emitted.

**However, this threshold cannot serve as conclusive proof**, because:
- IP geolocation can be wrong.
- The user may be using a VPN or proxy.
- Both logins may traverse the same SSO broker while logs capture an intermediary IP.
- Misused service automation may run under the account.
- Clock skew and ingest delay can reorder events.

The signal must be combined with **device binding, session lineage, known corporate egress, MFA, and activity patterns**.

### 7.3. IP reputation is a time-bounded signal

An IP can change owners or risk levels. IOCs should not have infinite TTLs; store feed source, version, confidence, and observedAt.

## 8. User behavior and UEBA

**User and Entity Behavior Analytics (UEBA)** looks for deviations between current activity and baselines. Examples:
- Sharp spike in accessed resources.
- First-time access to a data group.
- Large downloads outside typical hours.
- Admin behavior after months of read-only use.
- Multiple API 403/404s across different objects.
- Rare API call sequences.
- One account/service identity active simultaneously in different regions.

### 8.1. "Anomalous" does not equal "malicious"

A new Joiner, Mover, or incident responder may act differently than before, causing models to flag anomalies despite legitimate work. Needed:
- Role/workload- and phase-appropriate baselines.
- Context from change calendars, change tickets, and on-call rosters.
- Severity/impact of the action/resource.
- Post-triage feedback mechanisms.
- Evaluation of drift and model updates.

### 8.2. Cold start

New users or new applications lack history. **Absence of a baseline** cannot be mechanically treated as "low risk" or "high risk". Policies during cold start should lean on role, device, authentication assurance, and resource sensitivity.

### 8.3. Avoid feedback loops

If a model treats "blocked by risk engine" as a confirmed attacker label, it can reinforce its own errors. Ground truth should come from **verified investigation conclusions and independent signals** with clear certainty levels.

## 9. Resource and transaction risk: Impact of the action

Risk depends not just on "who is calling" but also on "what they want to do."

| Action | Risk/impact | Controls typically considered |
| --- | --- | --- |
| View low-sensitivity dashboard | Low | Baseline authentication and authorization |
| Read sensitive HR data | Higher | Managed device, appropriate MFA assurance |
| Bulk export | Potentially high | Step-up, quotas, anomaly detection |
| Edit supplier bank account | High | Transaction verification, independent approval |
| Change admin role | High | PAM/JIT, resource owner approval |
| Revoke system credentials | High | Dual control or audited emergency procedure |
| Disable audit logging | Very sensitive | Hard deny or special procedure |
| Production restore | Major impact | Change/incident approval, JIT scope |

### 9.1. Resource sensitivity must come from a trusted source

Clients must not self-declare `resource.classification=PUBLIC` to lower risk. Classification data must come from an **authoritative resource registry, data catalog, or policy system**.

### 9.2. Transaction SoD is a hard barrier

If Binh created a payment voucher, a "LOW" risk score must not let Binh self-approve that same voucher when maker-checker policy forbids it. **SoD and business authorization must be enforced independently**.

## 10. Risk signals for service identities and non-human accounts

Machine identities usually lack personal location or interactive MFA. More suitable signals include:

- Service principal newly created outside IaC or registration workflows.
- Expiring keys/certificates or overdue rotation.
- API key detected in a repository/log.
- Workload federation trust with abnormally broad subject/audience.
- Token issued from an unauthorized repository/branch.
- Kubernetes ServiceAccount used outside expected namespace.
- CI/CD job using production credentials from a test pipeline.
- Sudden escalation of cloud IAM permissions on a workload.
- Service identity with a Leaver owner or decommissioned workload.
- API pattern deviating from purpose: read-only collector starts calling delete.
- A key used across multiple undeclared workloads.
- App-only token acting on behalf of an unauthorized user.

### 10.1. Distinguishing credentials from principals

One principal may have multiple API keys. Suspected exposure of Key A does not automatically mean other keys or principals are compromised, yet requires evaluating:
- All credentials and consumers of the principal.
- Permissions assigned to the principal.
- Derived tokens/sessions.
- Owner and workload.
- Which key can be isolated/revoked without breaking service.

### 10.2. Do not apply human "impossible travel" logic to bots

A workload running concurrently across multiple regions can be completely normal. For service identities, baselines should follow **deployment topology, expected issuer, pipeline identity, and resource scope**, rather than employee travel distance.

### 10.3. Limitations of workload attestation

A valid OIDC token from CI can prove token origin per trust policy, but does not guarantee job code is safe or permissions are not overly broad. Verify repository/environment, artifact provenance, and approvals for sensitive actions.

## 11. Collecting and normalizing risk signals

A risk engine can ingest data from:
- HRIS/lifecycle.
- IdP/SSO, MFA.
- MDM/EDR.
- SIEM/threat intelligence.
- API gateways and application audits.
- IGA/entitlement registries.
- PAM/JIT.
- Cloud IAM and secret managers.
- CI/CD/workload platforms.
- Resource catalogs/data classification.

```mermaid
flowchart LR
    H[HR / IAM lifecycle] --> ING[Signal ingestion]
    I[IdP / SSO / MFA] --> ING
    D[MDM / EDR] --> ING
    N[Network / threat intel] --> ING
    A[API / PAM / SIEM] --> ING
    W[Workload / CI-CD / Cloud] --> ING
    ING --> VAL[Validate source, timestamp, schema]
    VAL --> C[Normalize / deduplicate / correlate]
    C --> STORE[Fresh signal store]
    STORE --> E[Risk evaluator]
    E --> POL[Policy engine PDP]
    POL --> PEP[IdP / Gateway / App PEP]
    PEP --> AUD[Audit outcome and feedback]
    AUD --> F[Review and tuning]
```

### 11.1. Each source has different authority

| Attribute | Preferred source | Warning |
| --- | --- | --- |
| HR relationship/effective date | Approved HRIS or lifecycle registry | Do not use email address as HR status |
| Authentication assurance | Authoritative IdP/authenticator | Do not accept from client body |
| Device compliance | Verified MDM/EDR | Posture can be stale |
| Threat indicators | Evaluated feeds, SOC analysis | IOCs have false positives |
| Roles/entitlements | IAM/target grants | Desired ≠ effective |
| Resource sensitivity | Data/resource catalog | Do not trust query params |
| Business approval | Approval workflow/case registry | Client-sent Ticket ID does not prove approval |
| API activity | PEP/resource server audit | May not cover every endpoint |
| Workload trust | Cloud IAM/CI issuer/registry | Do not trust repository name alone |
| Risk engine health | Monitoring/control-plane telemetry | Missing data is not low risk |

### 11.2. Risk signals are not raw data dumps

Do not send entire HR records, EDR process trees, or raw request bodies to a risk engine just to compute one attribute. Send **normalized signals** and **references** to protected sources, combined with proper access controls and retention.

## 12. Risk signal data model

A signal record should capture **semantics, scope, provenance, time, and confidence**:

| Field | Role |
| --- | --- |
| `signalId` | Unique ID for dedupe/audit |
| `signalType` | Clearly defined signal type |
| `subjectRef` | Stable human/service identity ID |
| `sessionId / requestId` | Session or request scope |
| `deviceRef / workloadRef` | Device/workload source if applicable |
| `resourceRef` | Related resource |
| `sourceSystem` | Authoritative emitting source |
| `observedAt` | When event was actually observed |
| `ingestedAt` | When received into pipeline |
| `validUntil` | Limit for using signal in decisions |
| `severity / confidence` | Suggested risk level and certainty |
| `sourceTrustLevel` | Trust level assigned to source |
| `evidenceRef` | Reference to evidence, without secrets |
| `schemaVersion` | Data contract version |
| `correlationId` | Event linkage |
| `evaluationContext` | Permitted device/tenant/env/case scope |

### 12.1. Illustrative JSON

```json
{
  "signalId": "sig-2026-01172",
  "signalType": "RECENT_MFA_FACTOR_RESET",
  "subjectRef": "iam-user-1042",
  "sessionId": "session-ref-88",
  "sourceSystem": "trusted-idp-audit",
  "observedAt": "2026-11-23T01:20:00Z",
  "ingestedAt": "2026-11-23T01:20:04Z",
  "validUntil": "2026-11-24T01:20:00Z",
  "severity": "ELEVATED",
  "confidence": "HIGH",
  "sourceTrustLevel": "AUTHORITY",
  "evidenceRef": "idp-event-5190",
  "schemaVersion": "risk-signal-v2",
  "correlationId": "auth-flow-2048"
}
```

Both the data and TTL are **illustrative**, not rules or standard defaults. The risk validity window for an MFA reset must be chosen based on threat model, risk appetite, and actual evaluation results.

### 12.2. Do not let clients choose their own risk

An HTTP header like `X-Risk-Level: LOW` from a client cannot be a trusted source. Risk claims passed between gateway and backend require **trusted channels, signed tokens with proper `issuer/audience/expiry`, or equivalent trust verification**, preventing client injection or override.

## 13. Signal quality: Freshness, confidence, and coverage

Three questions cannot be skipped:

1. **Freshness:** Does the signal still reflect current state?
2. **Confidence:** To what degree is the signal confirmed?
3. **Coverage:** Has the system observed enough required sources?

| Situation | Appropriate interpretation |
| --- | --- |
| EDR reported COMPLIANT 2 days ago | Likely stale; do not use as current posture |
| GeoIP reports a new country | Confidence is not absolute |
| IdP confirms user DISABLED | Authoritative identity state |
| SIEM shows no attack events | Could be missing logs, not necessarily safe |
| Threat intel indicator un-updated | Check TTL/feed freshness |
| SCIM revoke requested but target timed out | Effective access is unknown |
| App does not report session activity | UNKNOWN rather than "no active session" |
| Device just quarantined | Immediately update signal store/policy cache |

### 13.1. Signal states when missing or expired

Can use:

- `PRESENT_VALID`: present and eligible for use.
- `PRESENT_STALE`: data exists but is expired.
- `MISSING_EXPECTED`: expected but not yet received.
- `NOT_APPLICABLE`: inapplicable to subject/action type.
- `SOURCE_UNAVAILABLE`: connector/source failure.
- `CONFLICTING`: multiple sources yield contradictory results.
- `UNVERIFIED`: provenance not verified.

**MISSING must not be encoded as "0 risk points" by default**. It is a distinct state requiring policy handling.

### 13.2. Confidence is not severity

A feed reporting "IP linked to botnet" could be very severe if true, yet have low confidence. Conversely, "device missing a minor patch" might have high confidence yet low impact for low-sensitivity resources.

## 14. Validity periods and time decay

Many signals lose value over time:
- Login from an unfamiliar network today differs from one a year ago.
- Password reset yesterday differs from one six months ago.
- An hourly updated IOC has a different TTL than an HR Leaver.
- Device posture requires more continuous verification than a role catalog.

A reference model for **transient signals**:

\[
w_{\text{effective}}(t) = w_0 \cdot e^{-\lambda (t-t_0)}
\]

Where `w0` is initial weight, `t0` is observation time, and `λ` is a calibrated decay parameter. This is a **mathematical example**, not a universal formula for all risks.

**Do not apply decay to soften hard constraints** such as an effective Leaver, revoked credential, or disallowed role. Those conditions must be evaluated on **current state**, never "expiring their risk" as time passes.

### 14.1. Temporal validity

May require all of:
- `observedAt`: when the phenomenon occurred.
- `validFrom/validUntil`: meaningful validity window.
- `ingestedAt`: when the system learned of it.
- `effectiveAt`: when HR/policy takes effect.
- `evaluatedAt`: decision time.

Do not rely solely on queue arrival order; sources can deliver late or out of order.

## 15. Combining signals: Avoiding mechanical point addition

An **illustrative scoring example for learning**:

| Feature | Suggested points |
| --- | ---: |
| Session recently strongly authenticated from managed device | 0 |
| Unverified new source IP | +15 |
| Recent MFA reset | +25 |
| Device posture fails policy | +30 |
| Privileged action on production | +20 |
| High-confidence credential exposure signal | +50 |

If summed from 0–100, a risk engine might map:
- 0–29: LOW.
- 30–59: MEDIUM.
- 60–79: HIGH.
- 80–100: CRITICAL.

**These numbers and thresholds only illustrate the mechanism** and are insufficient for direct production use. Signals correlate with one another, affect actions differently, and need calibration with real data.

### 15.1. Double-counting signals with the same root cause

Example:
- New IP.
- New country.
- New ASN.
- Impossible travel.

All four may stem from **a single new VPN**. Adding full points as four independent pieces of evidence exaggerates risk. Group by **causal origin**, account for correlation, and use supplementary sources like device binding.

### 15.2. Do not average when prohibiting conditions exist

If a Leaver user is effective and the account must be disabled, ten "trusted device" signals must not average out to Permit. Design order:
1. Check **hard deny/eligibility**.
2. Check subject/resource/action authorization.
3. Evaluate contextual risk when still eligible.
4. Apply controls like step-up/limit/review.

### 15.3. Calibration

A score of 80 does not automatically mean "80% probability of attack." Probability interpretation requires a **calibrated model**, validation datasets, metrics, and proper testing. Levels LOW/MEDIUM/HIGH may simply be **policy labels**.

## 16. From signals to decisions: Policies and actions

A risk policy should clarify **subject eligibility, entitlement, resource sensitivity, confidence, and risk level**.

| Condition | Potentially appropriate action | Notes |
| --- | --- | --- |
| Missing entitlement | **Deny** | Do not check risk score to "compensate permissions" |
| Effective Leaver user | **Deny / revoke** per policy | Lifecycle constraint |
| Low risk, normal action | Permit if authorized | Still audit and check resources |
| Medium risk, low session assurance | Step-up MFA | Assess risk and MFA capability |
| Non-compliant device posture, sensitive data | Block or limited mode only | MFA is not always enough |
| High risk + privileged action | Deny, JIT/reapproval, or SOC review | Per risk appetite |
| Confirmed credential exposure | Revoke/contain session | Do not merely alert |
| Hard SoD conflict | Deny and log finding | Cannot bypass due to low risk |
| Risk source unavailable | Policy fallback per sensitivity | Do not default to Permit |
| Authorized emergency recovery | Dedicated audited break-glass flow | No arbitrary bypass |

### 16.1. "Step-up" is an outcome, not a permission

**Step-up MFA** verifies higher assurance. After step-up succeeds, the backend **must still verify entitlement, tenant, and SoD**. If the user lacks permission, do not Permit.

### 16.2. Adaptive authentication differs from dynamic authorization

- **Adaptive authentication:** changes authentication requirements based on risk.
- **Dynamic authorization:** can change the decision for an action/resource per request or point in time.
- **Continuous access evaluation:** re-evaluates while a session exists or upon key events, depending on IdP/API capabilities.

Do not assume an IdP logout/step-up automatically invalidates every already-issued access token at APIs.

## 17. PDP/PEP architecture with a Risk Signal Service

```mermaid
sequenceDiagram
    participant U as User / Workload
    participant PEP as App / API Gateway PEP
    participant R as Risk Signal Service
    participant PDP as Policy Decision Point
    participant ID as Trusted IAM / Resource Catalog
    participant AUD as Audit
    U->>PEP: Request action on resource
    PEP->>ID: Resolve principal, role, lifecycle, resource
    ID-->>PEP: Trusted subject/resource context
    PEP->>R: Request fresh signals for subject/session/action
    R-->>PEP: Signals, confidence, freshness, coverage
    PEP->>PDP: Evaluate entitlement + constraints + risk
    PDP-->>PEP: Permit / Deny / Step-up / Limit / Review
    alt Deny
        PEP-->>U: 403 / policy result
    else Step-up required
        PEP-->>U: Challenge via approved auth flow
        U->>PEP: Fresh assurance evidence
        PEP->>PDP: Re-evaluate action with current context
        PDP-->>PEP: Final decision
    else Permit
        PEP->>PEP: Enforce resource/business checks
        PEP-->>U: Authorized response
    end
    PEP->>AUD: Event and policy outcome without secrets
```

### 17.1. What if the risk service fails?

Policy must specify behavior by action type:
- For **admin/financial/secret permissions**, block or require extra assurance workflows when mandatory signals are missing.
- For **low-sensitivity resources**, bounded fallbacks with short TTL and auditing may be used.
- For **essential emergency services**, secure, controlled, and post-audited break-glass routes must exist.

**There is no single fail-open/fail-closed choice universally right for every action**. However, authorization must never be dropped simply because the risk engine is unavailable.

### 17.2. Preventing trusted context spoofing

Only trust risk claims produced by an authoritative service over a protected connection, signed tokens with proper `issuer/audience/expiry`, or equivalent trusted channels. Clients must never set `riskLevel=LOW` or `deviceCompliant=true` and be trusted by the backend.

## 18. Handling conflicting signals

Example:
- MDM reports device COMPLIANT.
- EDR reports suspicious malware.
- IdP records strong MFA session.
- Risk feed notes unusual source IP.

Do not simply pick the "newest source" while ignoring **authority and semantics**. Required steps:
1. Verify device/session linkage.
2. Compare timestamps and scope of each source.
3. Determine which source is authoritative for which attribute.
4. Distinguish device compliance state from detection alerts.
5. Mark `CONFLICTING` if unresolved.
6. Apply fallback policy for sensitive actions/resources.
7. Open a finding with the owner to investigate the data.

**Do not "reassure yourself" with one good signal to override all bad signals** when they measure different dimensions.

## 19. Controlled normalization and evaluation pipeline

A sound pipeline:

```text
Raw sources
   ↓ authenticate producer
Event schema validation
   ↓ check timestamps, source, scope
Canonical subject/session/resource correlation
   ↓ identity history and source version
Feature normalization and freshness check
   ↓ no raw secret / no client-supplied risk label
Risk evaluation with correlation and hard constraints
   ↓ explainable reasons, confidence, version
Policy decision for action/resource
   ↓ Permit / Step-up / Limit / Deny / Review
Enforcement at IdP, gateway or application
   ↓ audit, triage, safe feedback
```

### 19.1. One event should not apply to every account with a similar name

Use **canonical identity IDs** and native IDs with security boundaries. Emails or display names can change/be recycled. Device, session, and workload bindings need trusted sources to avoid attributing one person's signal to another.

### 19.2. Deduplication

Events may arrive multiple times via SIEM and IdP. Deduplicate based on event/source ID and version when trustworthy. Do not drop distinct events solely because they share the same action, as two actual failures represent two signals.

## 20. Example schema of a risk evaluation

```yaml
riskEvaluationId: risk-eval-20261123-0901
principal:
  identityId: iam-user-1042
  principalType: HUMAN
sessionRef: session-818
request:
  action: reports.export
  resourceRef: finance/reports/org-17
  environment: production
evaluation:
  evaluatedAt: "2026-11-23T03:12:00Z"
  riskLevel: HIGH
  confidence: MEDIUM
  modelVersion: rule-engine-v4
  policyVersion: risk-access-policy-v12
signals:
  - signalId: device-compliance-190
    signalType: DEVICE_POSTURE_NON_COMPLIANT
    confidence: HIGH
    freshness: CURRENT
  - signalId: network-191
    signalType: NEW_NETWORK
    confidence: MEDIUM
    freshness: CURRENT
  - signalId: mfa-192
    signalType: RECENT_MFA_FACTOR_RESET
    confidence: HIGH
    freshness: CURRENT
coverage:
  mandatorySourcesAvailable: true
  missingOptionalSources:
    - behavioral-history
authorization:
  baseEntitlement: ALLOWED
  sodConstraint: CLEAR
decision:
  action: STEP_UP_REQUIRED
  reasonCodes:
    - SENSITIVE_EXPORT
    - DEVICE_POSTURE_REVIEW
  policyRef: risk-access-policy-v12
```

**This is illustrative YAML, not a standard schema**. Do not log raw access tokens, passwords, session cookies, biometric data, or unnecessary private data. Real systems need post-step-up states and final outcomes distinct from the initial decision.

## 21. Rule-based decision example, avoiding "AI verdict"

Policy-as-code/rule engines can provide clear explainability:

```text
evaluateAccess(context):
    principal = resolveTrustedPrincipal(context)
    resource = resolveTrustedResource(context)
    action = context.requestedAction

    if principal.lifecycle == TERMINATED:
        return DENY("LIFECYCLE_INELIGIBLE")

    if not authorizedByCurrentEntitlements(principal, action, resource):
        return DENY("NO_ENTITLEMENT")

    if violatesHardSoD(principal, action, resource, context):
        return DENY("SOD_CONFLICT")

    signals = getFreshAuthenticatedSignals(
        principal, context.session, action, resource
    )

    coverage = assessRequiredSourceCoverage(signals, resource)
    if coverage.missingMandatory:
        return fallbackForResourceSensitivity(resource, context)

    evaluation = riskEvaluator.evaluate(
        signals,
        correlationGroups = true,
        policyVersion = currentRiskPolicy()
    )

    if signals.confirmedCompromisedCredential:
        return DENY_AND_CONTAIN("CREDENTIAL_COMPROMISE")

    if evaluation.high and resource.sensitive:
        return STEP_UP_OR_REVIEW("ELEVATED_CONTEXTUAL_RISK")

    if context.session.assuranceBelowRequired(resource):
        return STEP_UP("INSUFFICIENT_AUTH_ASSURANCE")

    return PERMIT_WITH_AUDIT("AUTHORIZED_AND_ACCEPTABLE_RISK")
```

**This is architectural pseudocode**, not for direct production use. Outcomes like `STEP_UP_OR_REVIEW` must be executed via stateful workflows with concrete approvals. After step-up, **re-evaluate current policy**; do not treat old results as permanent grant tokens.

### 21.1. Policies for non-applicable signals are mandatory

For a service principal, lacking device GPS or human MFA may be **NOT_APPLICABLE** rather than a broken data source. Policies must select signal sets by subject/workload type.

## 22. Step-up MFA, access restriction, and session control

Risk-based outcomes:

| Outcome | Enforcement consequence |
| --- | --- |
| `PERMIT` | Allow action if entitled; audit |
| `STEP_UP` | Require higher assurance proof; re-evaluate |
| `LIMITED_ACCESS` | Narrow set of actions/resources only, when allowed by policy |
| `READ_ONLY_MODE` | Block writes/deletes while keeping essential functionality |
| `DENY` | Block request/action |
| `REVOKE_SESSION` | Terminate identified session as supported |
| `CONTAIN_CREDENTIAL` | Revoke/disable key or token, open incident |
| `REVIEW_REQUIRED` | Await authorized human approval |
| `ALERT_ONLY` | Record/alert without changing decision |
| `EMERGENCY_FLOW` | Use dedicated emergency control path |

### 22.1. Critical point about access tokens

If a self-contained access token carries roles/claims verified offline by APIs, updating a risk score at the IdP may **not immediately alter that token**. Potentially required:
- Introspection or server-side session state.
- Policy enforcement at the API.
- Appropriate token expiry.
- Revocation/deny lists where supported.
- Continuous evaluation hooks if supported by the platform.

**Do not claim "user blocked" just because IdP risk level=HIGH** while the resource server still Permits old tokens.

### 22.2. Avoiding endless challenge loops

If step-up succeeds yet a "new network" signal keeps risk HIGH, do not repeatedly prompt the user for MFA on every request. Policy should cover **fresh assurance, action sensitivity, challenge cooldowns, and decision TTLs**. However, cooldowns must never override new hard constraints.

## 23. Risk signals and Joiners

For Joiners:
- New account has no behavioral history (**cold start**).
- New MFA enrollment.
- No device compliance history yet.
- Roles granted for the first time.
- Identity proofing has its own outcome and confidence.
- Employment start date not yet effective.

### 23.1. Do not flag "suspicious" just for being new

It is normal for a new user to access new systems. Rely on:
- HR effective date.
- Verification/activation method.
- Managed device.
- Baseline role definitions.
- Resource sensitivity.
- Onboarding period.

If `employmentStartAt` has not arrived, granting permissions must follow **lifecycle eligibility**, not risk-model guesses.

### 23.2. Joiner provisioning race conditions

If the IdP issued a session while SCIM has not finished updating roles, apply:
- `PENDING_PROVISIONING` status.
- No auto-granting broad permissions from low risk.
- Audit target readback.
- Require step-up or block actions until entitlements are valid, per policy.

## 24. Risk signals and Movers

Movers can create:
- Combinations of old/new roles violating SoD.
- Old sessions retaining claims for previous roles.
- Unremoved direct SaaS grants.
- Users accessing data of former departments.
- Unupdated workload/owner permissions.

Example of Binh switching from Maker to Checker:
1. HR has `effectiveAt`.
2. IAM computes new desired entitlements.
3. Old Maker permissions must be revoked per policy.
4. IdP group is removed, yet DB/SaaS direct grant remains.
5. Risk signal `ENTITLEMENT_DRIFT_AFTER_MOVER` is emitted.
6. API/SoD must still Deny self-approval.
7. Remediation workflow and target readback produce `VERIFIED_REVOKED`.

**This is not merely login risk**. A completely legitimate user still poses risks from residual permissions after a Mover event.

## 25. Risk signals and Leavers

Leavers emit authoritative events:
- Employment relationship terminated.
- Account disable expected.
- PAM/IdP sessions need termination.
- Refresh tokens/API keys/PATs need handling by type.
- Target service/DB/SaaS accounts need deprovisioning.
- Any privileged action after the Leaver timestamp merits inspection.

### 25.1. Do not turn Leaver into a "compensatable" risk score

When policy mandates departed employees no longer have access, it is a **hard deny condition**. Ten positive signals like managed device, familiar IP, and successful MFA cannot restore eligibility.

### 25.2. Leavers and residual sessions

A `POST_LEAVER_ACCESS_ATTEMPT` signal raises suspicion, but requires distinguishing:
- User attempting to sign in.
- Job using an old PAT.
- Old session/token still accepted by APIs.
- Backend having a separate account legitimately continuing operations.

**Do not conclude the Leaver directly accessed systems solely from a key they created**. Map credential–principal–workload–consumer and request logs.

## 26. Risk signals and access requests / access reviews

Risk can be evaluated at multiple points:
- When requesting permissions.
- Before approving sensitive permissions.
- When activating a JIT role.
- When a session uses permissions.
- When an access review comes due.
- When roles/targets change.

For example, a production admin request from an account with an unusual MFA reset should:
- Check policy and entitlement.
- Require an independent approver.
- Possibly require stronger MFA assurance.
- Restrict duration and scope.
- Save audits without auto-labeling the user fraudulent.

### 26.1. Risk does not replace reviewers

A risk engine can provide **risk explanations** for reviewers to consider; it should not automatically turn "low risk" into resource owner approval if the process requires approval.

### 26.2. Risk after recertification

If a reviewer KEEPs a role, yet a Leaver or credential compromise occurs afterward, the old KEEP decision must not **re-provision permissions**. Policies must check current state and version before provisioning.

## 27. Privileged signals, PAM/JIT, and break-glass

For privileged access, key signals include:
- JIT request outside on-call schedule.
- Activation from an unmanaged device.
- MFA reset shortly before requesting admin.
- Admin role recently granted manually.
- Session executing commands outside scope.
- Target vault credential checkout from an unusual path.
- Role not revoked after TTL.
- Admin session opened directly outside PAM.
- Break-glass used repeatedly for routine work.

### 27.1. Risk must not blindly block designed recovery

When IdP/EDR suffers an outage, device compliance or risk feeds may be unavailable. If the system blocks all access, operations cannot recover services.

Design a **pre-approved emergency flow**, including:
- Independent recovery identities when needed.
- Appropriate dual control/escrow.
- Scope and time window.
- Manual/buffered logging if SIEM is down.
- Post-use review.
- Revoke/rotate credentials after use.

**Break-glass does not mean "ignore all policies when the risk service fails"**. It is a high-risk workflow with compensating controls.

## 28. Handling false positives and false negatives

| Concept | Example | Consequence |
| --- | --- | --- |
| **False positive** | Corporate VPN triggers impossible travel | Legitimate users overly blocked/stepped-up |
| **False negative** | Stolen token operates from familiar IP | Dangerous request Permitted |
| **Data gap** | MDM offline, risk engine treats missing as OK | Risk underestimated |
| **Concept drift** | Team shifts to remote work while model learns old office pattern | Unhelpful alert spikes |
| **Adversarial behavior** | Attacker uses legitimate proxy to lower signals | Evades some rules |
| **Feedback bias** | Only blocked cases are investigated | Errors on Permitted traffic go unmeasured |

### 28.1. Explanation and appeal mechanisms

For access restricted by risk signals:
- Inform users of appropriate verification/recovery steps without exposing details enabling bypass.
- Provide support/appeal channels when factors/devices are unavailable.
- Log internal reason codes and decision versions.
- Separate real incidents from erroneous signals.
- Adjust baselines/sources based on evidence.

### 28.2. Fairness and privacy assessment

Do not directly or indirectly use sensitive personal attributes to create unfounded access restrictions. Evaluate the system against legitimate scenarios such as:
- Remote workers.
- Frequent business travelers.
- Systems using VPNs.
- New users lacking history.
- Different assistive accessibility devices.

**Risk signals must tie to justifiable security needs, not assumptions about personal traits.**

## 29. Security of signal sources: Spoofing, poisoning, and trust boundaries

An attacker may:
- Inject header `X-Device-Managed: true`.
- Send requests with `userRisk=LOW` in JSON.
- Forge events via unsigned webhooks.
- Drop logs of real behavior.
- Alter timestamps to make an IOC appear expired.
- Abuse APIs to alter risk policies.
- Poison baselines with steady "fake normal" activity.
- Use compromised connector credentials to emit green signals.

Defenses:
1. Authenticate producers and protect transport.
2. Validate schema, issuer, signatures, or appropriate attestation mechanisms.
3. Verify source authorization per signal type.
4. Prevent replay using event IDs, timestamps, and nonces as needed.
5. Never trust client-asserted principals/resources.
6. Control modification rights to signal stores, policies, and models.
7. Maintain immutable/tamper-evident audits where required.
8. Monitor collector health and dropped events.
9. Cross-check independent sources for sensitive signals.
10. Maintain an incident flow if the risk pipeline is compromised.

### 29.1. Do not automatically use risk model outputs as ground truth

If a model auto-generates labels and retrains on them without review, attackers or noise can reinforce bias. Require **verified feedback, versioning, and drift monitoring**.

## 30. Personal data and retention of risk signals

Risk signals may contain:
- IPs, device IDs, estimated geolocation.
- Login history.
- Application activity.
- Contract/lifecycle details.
- Security incident labels.
- Behavioral anomaly scores.

Requirements:
- Collect only fields needed for policy and investigation.
- Restrict access on a need-to-know basis.
- Document explicit purposes.
- Never store raw passwords/tokens/OTPs/cookies.
- Define separate retention schedules for **raw events, features, scores, decisions, and audit evidence**.
- Review applicable data protection rules and contracts with Legal/Privacy.
- Maintain mechanisms to handle inaccurate data or historical corrections without silently altering audits.
- Audit who viewed/exported the data.

### 30.1. A feature store is not a forever log archive

A risk feature like `failedLoginCountLast10Minutes` may lose value after a short window, whereas audits of **enforced Deny decisions and policy versions** may require longer retention for investigations. Avoid applying one arbitrary TTL uniformly.

### 30.2. Pseudonymization can still permit linkage

If a feature store holds substitute IDs alongside a mapping table to real people, it must still be protected under linkable-data requirements. Never call it "absolutely anonymous" data.

## 31. Risk evaluation auditing and explainability

A significant decision should record:
- `riskEvaluationId`.
- Principal/session/request/resource IDs.
- Evaluation time and action.
- Signal IDs/types used.
- Source freshness/coverage/confidence.
- Risk level/score (if any) and model/rule version.
- Policy version.
- Hard constraints applied.
- Decision: Permit/Step-up/Deny/Limit/Review.
- Enforcement outcome at PEP.
- Post-step-up re-evaluation if applicable.
- Case/incident/finding correlation.
- May use **evidence references** instead of raw payloads.

### 31.1. Do not log sensitive data for debugging convenience

Avoid raw:
- Access tokens, refresh tokens, API keys.
- Passwords, OTP/TOTP seeds, passkey private keys.
- Session cookies.
- Full HR records.
- Unnecessarily high-precision location.
- Request bodies holding out-of-purpose financial/PII data.

### 31.2. A "Permit" decision does not prove a business commit

An API may be Permitted by the PDP yet fail or be blocked by business rules. During investigation, link **policy decision, PEP action, and business result** instead of relying on a single event.

## 32. Guarding against using risk signals to expand permissions

A dangerous mistake: "Low risk, so automatically grant contextual privileges." Risk-based access must operate within **the ceiling of approved permissions**.

| Situation | Proper handling |
| --- | --- |
| User lacks `payments.approve` | Deny even on low risk |
| Holds `report-reader`, but cross-tenant request | Deny per resource authorization |
| Credential exposed, role remains | Contain/revoke credential, not just add risk |
| HR Leaver effective | Deny and deprovision |
| Access request expired | Do not reactivate due to familiar IP |
| Self-approval violating SoD | Deny per business rules |
| JIT role lacks valid activation | Do not auto-activate on trusted device |
| Staging-only service key | Do not allow in production on low risk |

**Low-risk is a favorable security condition, not an approval, role assignment, or entitlement source.**

## 33. Real-world scenario 1: "Impossible travel" caused by VPN

Lan logs into the IdP at 09:00 from a home network; at 09:05 a login is logged from another country. The risk engine flags `IMPOSSIBLE_TRAVEL` and raises HIGH.

Further investigation shows:
- Both requests used the same managed device and valid session.
- The second traversed the corporate VPN.
- The VPN's GeoIP egress sits in another country.
- No EDR alerts or abnormal actions exist.
- Fresh MFA was just completed.

**Conclusion:** location signals must be interpreted alongside network architecture. Do not auto-tag Lan permanently as compromised. Step-up may be required per risk policy while verifying, then update the known egress list/baseline and audit the rationale.

**Lesson:** IP/geo estimates have alerting value but require provenance, confidence, device/session context, and feedback.

## 34. Real-world scenario 2: Mover retains old permissions despite secure login

Binh moves from Finance Maker to Audit Reviewer. During the first 2 hours post-Mover, the IdP removed the old group, yet the SaaS still retains a direct Maker role.

| Signal | Meaning |
| --- | --- |
| `HR_MOVER_EFFECTIVE` | Old role is no longer appropriate |
| `IDP_ROLE_REMOVED` | Desired/group state changed |
| `TARGET_DIRECT_GRANT_PRESENT` | Target permission still lingers |
| `SESSION_MFA_STRONG` | Authentication has high assurance |
| `SOD_CONFLICT` | Risk of overlapping permissions |
| `API_MAKER_ACTION_ATTEMPT` | Action requiring inspection |

Do not permit Maker operations just because "MFA was strong and IP is familiar." Enforce **authorization/SoD Deny**, revoke the direct grant, handle the session, and verify the target.

**Lesson:** Lifecycle and entitlement drift signals can outweigh login anomalies, yet revocation actions must rely on authoritative policy.

## 35. Real-world scenario 3: Workload API key appears from an unfamiliar pipeline

Service principal `deploy-orders-prod` normally receives short-lived tokens from a protected production CI environment. Suddenly a token exchange occurs from an unapproved branch.

Indicators:
- Valid issuer, yet subject claim differs from expected trust scope.
- Job run lacks production approval.
- New key/secret created outside IaC.
- Request performs a production deploy action.
- Target resource is a critical cluster.

Handling steps:
1. Check trust issuer/subject/audience and policy version.
2. Block the invalid token exchange at the provider.
3. Inspect issued access tokens/sessions.
4. Revoke/rotate credentials as needed.
5. Reconcile audits, CI runs, artifacts, and deployment outcomes.
6. Tighten trust conditions and role scope.
7. Open an incident if evidence of abuse exists.
8. Do not use human user step-up MFA to resolve an app-only workflow.

**Lesson:** Service identities need risk signals covering workload provenance and credential lifecycle, not merely network/geolocation.

## 36. Real-world scenario 4: Risk service fails during a sensitive transaction

A financial API is protected by risk evaluation. During a network incident, the device signal service times out. A user holding `payment-maker` is creating a transaction.

Weak design:
- Map timeout to `deviceRisk=0`.
- Allow all transactions.
- Omit auditing missing data.

Better design:
- Log `SOURCE_UNAVAILABLE` and apply fallback policy.
- Check mandatory base entitlements/SoD.
- For sensitive actions, block, reduce functionality, or require stronger assurance/approval per policy.
- Implement circuit breakers and wait time limits.
- Audit dependency failures.
- Monitor SLAs, restore sources, and re-evaluate as appropriate.

**Lesson:** Missing signals represent **uncertainty**, not proof of safety.

## 37. Real-world scenario 5: MFA reset followed by admin role request

A user just reset their factor due to a lost phone, then requests JIT production admin.

Risk signals:
- `RECENT_MFA_FACTOR_RESET`.
- `NEW_DEVICE`.
- `PRIVILEGED_ACCESS_REQUEST`.
- `INCIDENT_TICKET_PRESENT`.
- `PAM_APPROVAL_PENDING`.

Actions:
1. Verify legitimate recovery process and actor.
2. Require appropriate assurance method.
3. Do not grant admin before required JIT/owner approval.
4. Bound resource scope and duration.
5. Record sessions/audits per policy.
6. Upon task completion, revoke/verify and run post-use review.

**Lesson:** Signals heighten scrutiny; they do not replace grant authority.

## 38. Real-world scenario 6: Threat intel flags bad IP while device and session look stable

A security feed flags an IP as suspicious. The IdP sees a managed device, fresh token, and the user reading low-sensitivity data.

Investigation finds:
- The IP is a shared NAT gateway.
- The threat intel entry is weeks old with no fresh confirmation.
- No out-of-scope actions appear in well-covered logs.
- No session anomalies exist.

Do not treat the feed hit as proof of compromise. The system can:
- Apply step-up factoring sensitivity if required by policy.
- Check feed freshness, confidence, ASN, and use case.
- Update triage/allowlisting in a controlled, time-bounded way.
- Continue monitoring rather than blocking all work.

**Lesson:** Signals must be checked in **context and within validity bounds**, never treating every IOC as eternal truth.

## 39. Risk signal test matrix

| Test case | Expected result |
| --- | --- |
| Entitled user with normal signals | Permit per resource policy |
| Unentitled user, risk LOW | Deny |
| Effective Leaver, device COMPLIANT | Deny/deprovision per policy |
| Mover with lingering direct grant | Drift signal and enforce policy/revoke |
| Self-approval violating SoD | Deny regardless of risk |
| Recent MFA reset + admin request | Step-up/approval per policy |
| Recent phishing-resistant MFA | Assurance considered; does not bypass authorization |
| IdP risk label from client header | Ignored/rejected |
| Malformed signal schema | Quarantine/validation error |
| Unsigned/untrusted source event | Do not attach authority |
| Duplicate event ID from retry | Properly deduped, not double-counted |
| Two genuinely distinct identical events | Not erroneously dropped |
| Abnormally future timestamp | Validate/flag anomaly |
| Signal past TTL | STALE, not used as CURRENT |
| MDM unresponsive | SOURCE_UNAVAILABLE per policy |
| Device signal inapplicable to service principal | NOT_APPLICABLE |
| SIEM lacks logs due to collector failure | Do not infer LOW |
| GeoIP via legitimate VPN | Check context, reduce false positives |
| Expired IP feed | Do not use indefinitely as current IOC |
| Four geo/network signals from one root cause | Avoid duplicate scoring |
| Valid unexpired JWT after risk change | API enforcement still checks state/policy |
| Step-up succeeded but resource does not belong to user | Deny |
| Step-up succeeded but SoD conflict | Deny |
| Low session assurance on sensitive resource | Appropriate challenge |
| Repeated challenge after valid step-up | No endless challenge loop |
| HIGH risk during PAM/IdP outage | Controlled recovery flow |
| Unfamiliar branch requests production token | Workload trust/policy Deny |
| Workload uses out-of-inventory key | Risk finding + owner review |
| Service principal owner Leaver | Transfer owner/rotate per risk |
| Confirmed credential exposure | Revoke/contain and verify |
| Compromised/poisoned risk feed | Protect source and isolate signals |
| New policy version applied to historical action | Historical decisions keep original version |
| Missing cloud resource classification | UNKNOWN and fallback per sensitivity |
| Client self-declares resource PUBLIC | Do not trust client metadata |
| Client sets `riskScore=0` | Rejected/ignored |
| High-confidence but low-impact signal | Distinguish confidence from severity |
| Low-confidence high-impact feed | Escalate/verify per policy |
| Stale device posture after EDR alert | Stop treating as currently COMPLIANT |
| Payment API has role but lacks checker | Business authorization Deny |
| Risk model uses block labels as ground truth | Prevent feedback bias |
| Risk service timeout | Fallback policy, audit, and SLA |
| Policy cache un-updated after Leaver | Block stale decisions |
| Old Mover event arrives after Leaver | Do not regrant |
| Data export audit contains raw token | Redact/incident handling |
| Cross-tenant resource request | Deny per tenant scope |
| "Impossible travel" for new user without baseline | Do not infer attack lacking data |
| Different devices sharing same IP | Do not merge sessions without basis |
| Missing device GPS on workload | Do not convert into human risk |
| Risk explanation contains secret | Block before logging/response |
| SOC review confirms false positive | Feedback with provenance/approval |
| Risk engine disables legitimate recovery access | Investigate policy/fail-mode, no arbitrary bypass |

**Test suites must exercise valid, invalid, missing, expired, spoofed, and conflicting signals**, alongside PEP enforcement verification at the resource.

## 40. KPIs and operating risk signals

| KPI | Meaning |
| --- | --- |
| **Signal source coverage** | How many IdP/EDR/API/workload sources supply data |
| **Freshness/latency** | Time from observation to evaluation availability |
| **Missing mandatory signals** | Frequency of required data unavailability |
| **Conflicting signals** | Correlation and data quality |
| **False positive rate** | Decisions obstructing legitimate access |
| **False negative findings** | Missed risky cases found via investigation |
| **Step-up completion rate** | User ability to complete controls |
| **Step-up abandonment/support load** | Usability and accessibility impact |
| **Challenge loop rate** | Policy bugs causing repeated authentication |
| **Risk-driven deny rate** | Requests blocked due to risk conditions |
| **Privilege misuse detection lag** | Delay detecting suspicious actions |
| **Post-Leaver access attempts** | Access after offboarding timestamp |
| **Mover residual entitlement findings** | Old permissions lingering post-role change |
| **Unmanaged privileged service credentials** | Risks from non-human identities |
| **Policy drift/override rate** | Rate of non-standard changes or bypasses |
| **Model/rule calibration quality** | Alignment between labels and investigation outcomes |
| **Appeal/exception closure** | Resolution time for false alerts |
| **Audit decision completeness** | Share of decisions with signal IDs, policy, outcomes |
| **Enforcement coverage** | How many APIs/PEPs actually use risk decisions |
| **Time to contain compromised credential** | Speed reducing access after verification |
| **Break-glass post-use review** | Rate of post-event emergency access reviews |

### 40.1. Do not optimize solely for Deny count

A system blocking all requests achieves a high "dangerous request block rate" yet **fails operational needs**. Evaluate security, business impact, false positives, latency, and privacy together.

### 40.2. Ground truth quality

False positive/negative rates are hard to measure accurately because all traffic cannot be investigated. Declare **test samples, confirmed/suspected labels, and coverage**, rather than reporting metrics as certain probabilities when data is incomplete.

## 41. Risk signal design and implementation checklist

1. Have **risk signals, risk scores/levels, policy decisions, and enforcement outcomes** been clearly separated?
2. Are hard constraints like Leaver, entitlements, and SoD enforced **before or independently** of risk scores?
3. Is there a catalog of signal types with clear semantics across **human, workload, device, network, resource, session, and transaction**?
4. Does each signal have source, observedAt, ingestedAt, validUntil, and confidence?
5. Is source/provenance authentication in place against header spoofing and webhook replay?
6. Are severity, confidence, and authority distinguished?
7. Is it clear which source is authoritative for HR/device/role/resource?
8. Are stale, missing, conflicting, not-applicable, and source-unavailable handled distinctly?
9. Do policies avoid treating GeoIP/IP reputation as absolute accuracy?
10. Is double-counting signals with a common root cause prevented?
11. Are separate baselines defined for new users, Movers, remote workers, and service workloads?
12. Do action/resource sensitivities and data classifications come from trusted sources?
13. Are risk scores calibrated and not mistaken for unverified probabilities?
14. Are proper step-up workflows and post-challenge authorization re-evaluations in place?
15. Are MFA loops prevented and users unable to complete challenges supported?
16. Do IdP and resource servers synchronize risk sufficiently for existing tokens/sessions?
17. Are TTLs defined for cached risks/decisions alongside invalidation on revoke/Leaver?
18. Are strong responses configured for credential compromise rather than merely adding points?
19. Does a risk service outage have separate fallbacks for low-risk, privileged, and emergency tasks?
20. Do audits capture signal IDs, policy versions, evaluation times, outcomes, and PEP results?
21. Is redaction active to prevent raw tokens, passwords, OTPs, private keys, and excess PII in logs?
22. Is the feature store protected with distinct retention schedules for raw events/features/decisions?
23. Do workflows exist for SOC triage, appeal/false-positive feedback, and policy review?
24. Do JML events trigger review/containment of residual target permissions?
25. Does signal coverage include service principals, cloud keys, CI pipelines, and workload federation?
26. Are model drift, source compromise, and adversarial manipulation evaluated?
27. Are tests verifying in-scope Permits, out-of-scope Denies, and step-ups on critical resources?
28. Is there evidence that **PEPs actually enforce** risk decisions rather than dashboards merely displaying HIGH?
29. Are observed actions distinguished from business transaction commits during investigations?
30. Can you explain **which signals, from which sources, valid when, led to which decision, and who is accountable**?

## 42. Self-check questions

**Question 1.** Is a risk signal the same as a risk score or a conclusion that an account is compromised?

**Answer:** No. A signal is an observation/assessment with a source, scope, and confidence. A risk score aggregates signals; concluding compromise requires evidence/investigation, and access decisions belong to policy.

**Question 2.** A user has LOW risk yet lacks `finance.approve` permission. Can they be allowed to approve?

**Answer:** No. Low risk does not create entitlements. The API must Deny per authorization.

**Question 3.** An IdP reports a sign-in from a new country. Is the user definitely in that country?

**Answer:** No. GeoIP has errors and can reflect VPN/proxy/NAT; evaluate device, session, network, and data sources.

**Question 4.** EDR has sent no signals for 2 hours. Can we set `deviceRisk=LOW`?

**Answer:** Not automatically. Record SOURCE_UNAVAILABLE or STALE, and select a fallback per resource sensitivity and policy.

**Question 5.** Does successful MFA allow a creator to self-approve a transaction when SoD forbids it?

**Answer:** No. MFA is authentication assurance; it does not replace SoD policy or business authorization.

**Question 6.** Why must risk be evaluated per action/resource instead of a single score per user?

**Answer:** Reading a dashboard and editing an IAM policy have vastly different impacts even with the same user/session. Risk and control requirements must consider **transaction sensitivity and resource context**.

**Question 7.** Recent MFA reset is a risk signal—does every reset mean an attack?

**Answer:** No. Resets can be legitimate when a device is lost; inspect approvals, recovery methods, other signals, and behavior.

**Question 8.** A Leaver user has a managed device and familiar IP. Can the risk engine lower the score and permit sign-in?

**Answer:** No, if policy requires blocking once Leaver is effective. This is a hard lifecycle constraint independent of positive signals.

**Question 9.** Should service principals use impossible travel like human users?

**Answer:** Not by default. Workloads legitimately run multi-region; use deployment/workload provenance, trust issuers, credential lifecycles, and action/resource scopes.

**Question 10.** Why might four network anomalies be weaker than four independent sources?

**Answer:** They may share a single VPN or proxy root cause, so scoring them independently causes overcounting. Correlation/causal grouping is needed.

**Question 11.** An API token was issued before the IdP flagged the user HIGH risk. Is the token guaranteed to be blocked immediately?

**Answer:** No. It depends on whether the API checks policy/session state, introspection, TTL, or revocation controls. Effective access must be verified at the resource server.

**Question 12.** MDM says COMPLIANT while EDR reports malware. Which signal wins?

**Answer:** Verify sources, timestamps, device, and semantics; do not blindly let "newest signal wins." Mark CONFLICTING if needed and apply risk-based fallback per action.

**Question 13.** Does successful step-up MFA mean every subsequent request must be Permitted?

**Answer:** No. Entitlements, tenant, SoD, and current security state must be re-checked. Fresh MFA does not grant new roles.

**Question 14.** Why must a risk engine store policy/model versions and signal IDs in audits?

**Answer:** To reconstruct why a decision was made at that time, check source quality, support reviews, and distinguish current policy from historical policy.

**Question 15.** If a user is repeatedly challenged despite passing MFA, where might the bug lie?

**Answer:** Step-up state/assurance TTL is not persisted, or policy keeps treating the same signal as unresolved risk. Design challenge cooldowns and re-evaluation without relaxing hard constraints.

**Question 16.** Can risk signals be used to auto-grant admin permissions during an incident?

**Answer:** No. Emergency/JIT access requires dedicated workflows, eligibility, approval/dual control, and auditing. Risk informs control adjustments, not admin provisioning.

## Conclusion

**Risk signals form the observation layer enabling risk-based access to respond to continuously shifting contexts, yet they are neither independent verdicts on people nor a permission-granting mechanism.** Systems must ingest signals from **IdP/SSO/MFA, HR/JML, devices, networks, threat intel, APIs/authorization, PAM, and service workloads** tracking **provenance, freshness, confidence, and coverage**; reconciling and avoiding double-counting, missing-data assumptions, or spoofed sources. Policy then decides **Permit, step-up, limited access, Deny, or investigation** based on action/resource sensitivity, entitlements, SoD, and current lifecycle state. Mandatory constraints such as **effective Leaver, absent permissions, revoked credentials, and transaction SoD** must never be "offset" by low-risk signals. Verifying PEP enforcement, governing token/session caches, protecting personal data, auditing decisions, and handling false positives are essential. Combined with **Joiner–Mover–Leaver, SCIM, RBAC/ABAC/PBAC, JIT, and non-human accounts**, organizations can **reduce residual access and detect context-aware anomalies while maintaining operability, transparency, and control**.
