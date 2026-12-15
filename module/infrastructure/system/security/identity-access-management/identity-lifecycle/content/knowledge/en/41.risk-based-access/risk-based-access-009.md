# Risk Thresholds in Risk-based Access: Designing Risk Thresholds for Access Decisions

## 1. What is a risk threshold?

In **Risk-based Access Control**, a **risk threshold** is a **policy-defined threshold or set of thresholds** that translates a risk evaluation outcome into a control action, such as **ALLOW once standard conditions are met**, **STEP_UP**, **RESTRICT**, **DENY**, or **REQUIRE_REVIEW**. Thresholds may rely on numeric scores, qualitative classifications, mandatory rules, or a combination thereof.

For example, an internal model scores risk from **0 to 100**: below 30 is considered low; 30 to below 60 medium; 60 to below 85 high; and 85 or above critical. A sign-in scoring 55 might trigger additional MFA, whereas a request to modify an IAM policy with the same score of 55 might be blocked due to action sensitivity.

**A risk threshold is not itself an access permission.** A user lacking a role to read financial data is still denied even with a risk score of 0. A **Leaver** employee does not return to work merely because a familiar IP lowers the risk score. Risk thresholds are an **additive decision layer** that must operate alongside **authentication, authorization, entitlements, tenant isolation, SoD, token policies**, and identity lifecycle state.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this topic connects to **Joiner–Mover–Leaver (JML)**, identity proofing, granting and revoking permissions, **IdP/SSO/MFA, SCIM, RBAC/ABAC/PBAC, service/workload accounts, auditing**, and the goal of eliminating **residual access**.

### Learning objectives

After this lesson, learners can:

1. Define risk scores, thresholds, risk bands, policy outcomes, and hard denies.
2. Design thresholds with exact boundaries and corresponding actions.
3. Select risk signals that are trustworthy, fresh, and provenance-tracked.
4. Distinguish **sign-in, session, transaction, resource, device, and workload** risks.
5. Set thresholds by resource sensitivity rather than applying one number to every request.
6. Handle **UNKNOWN/INDETERMINATE**, bad data, scoring service outages, and risk overrides.
7. Connect thresholds with MFA step-up, Conditional Access, JIT/PAM, and resource authorization.
8. Calibrate thresholds, and measure false positives/false negatives and drift.
9. Govern threshold changes through governance, auditing, and testing.
10. Verify permissions were revoked when identities or contexts change.

## 2. What question do risk thresholds answer?

A policy can split access decisions into three layers:

| Layer | Question | Example |
|---|---|---|
| **Eligibility / hard controls** | Is the subject eligible to be considered for access? | Active employee; tenant matches; no explicit deny |
| **Base authorization** | Does the subject hold permission for the action on the resource? | `BillingReader` role for invoices in `org-a` |
| **Risk threshold decision** | In the current context, what must be strengthened or restricted? | MFA step-up, deny export, session review |

For instance, an API is called with a valid token and correct role, yet from a device reported lost. **Holding the right role does not equal access granted**; a **hard deny from a revoked device** must beat an ALLOW from a low score.

Conversely, a high-scoring request is insufficient to conclude **the user is fraudulent**. A high score is a **signal to trigger controls or investigation**, not a verdict of guilt; most risk scoring systems suffer errors, data skew, or novel situations.

## 3. Distinguishing risk signal, score, band, and threshold

| Term | Meaning | Example |
|---|---|---|
| **Risk signal** | Input data reflecting one aspect of threat | Device posture, IP reputation, impossible travel |
| **Risk feature** | Normalized data from one or more signals | `NewDevice=true`, `sessionAgeMinutes=180` |
| **Risk score** | Aggregated value per model or rules | 67/100 |
| **Risk band** | Semantic grouping of scores | HIGH |
| **Risk threshold** | Cutoff separating bands or actions | Step-up when `score >= 30` |
| **Risk appetite/tolerance** | Risk level acceptable to the organization | Admin APIs tolerate no HIGH risk |
| **Policy outcome** | Post-evaluation action | STEP_UP, RESTRICT, DENY |
| **Risk override / exception** | Policy-controlled exception | Approved JIT grant, never bypassing hard denies |
| **Control effectiveness** | Whether the control is enforced and evidenced | API actually Denies after risk changes |

**A risk score is not automatically fraud probability.** A score of 80/100 from a heuristic model does not mean **80% probability of attack**. It can be interpreted as probability only if the model has been **calibrated** and properly validated for the relevant outcome, population, and timeframe.

## 4. Why avoid a single fixed threshold for all resources?

The impact of an action depends on the resource:

| Resource/action | Typical sensitivity | Control expectation |
|---|---|---|
| View public help page | Very low | May not require tokens |
| Read low-sensitivity internal profile | Low/medium | Valid authentication and permissions |
| Read customer data | High | Device/assurance checks per policy |
| Bulk export personal data | Very high | Fresh authorization, step-up, volume controls |
| Create API keys or long-lived refresh grants | High | MFA/approval and scope bounds |
| Edit IAM policies or grant OrgAdmin | Very high | JIT/PAM, SoD, hard restrictions |
| Restore production backups | High yet requires availability | Independent emergency playbook and auditing |

**Identical risk scores can produce different outcomes**: reading a low-sensitivity report gets stepped-up; exporting all sensitive data is denied; health checks add no friction.

Set thresholds by **resource classification, action, environment, principal type, and risk policy**, without letting thresholds degrade into arbitrary, unauditable ad-hoc exceptions.

## 5. Example risk bands with exact boundary definitions

Assume score is a **finite real number in `[0, 100]`**. An illustrative policy:

| Score range | Risk band | Suggested handling post-base authorization |
|---|---|---|
| **0 ≤ score < 30** | LOW | ALLOW if all mandatory conditions pass |
| **30 ≤ score < 60** | MEDIUM | STEP_UP/recheck device for the requested resource |
| **60 ≤ score < 85** | HIGH | RESTRICT or DENY by sensitivity and action |
| **85 ≤ score ≤ 100** | CRITICAL | DENY sensitive action; alert/investigate per policy |
| **UNKNOWN/invalid** | INDETERMINATE | Do not assume LOW; fail-safe handling per risk |

**These figures are illustrative, not an OAuth, NIST, or IdP standard.** Numbers must be calibrated to environment and measurement goals. Systems may use 3 bands, 5 bands, or rule engines instead of 0–100 numbers.

Boundaries must be consistent across frontend, gateway, PDP, and backend: **30 belongs to MEDIUM, 60 to HIGH, 85 to CRITICAL**. Test **0, 29.999, 30, 59.999, 60, 84.999, 85, 100** to prevent off-by-one bugs.

## 6. Risk thresholds cannot override hard denies

A **hard deny** is a mandatory policy prohibition that cannot be bypassed via low scores or recent MFA.

| Hard control | Example | Why not rely on scores alone? |
|---|---|---|
| **Inactive account/relation** | Leaver employee | No remaining basis for access |
| **No entitlement** | Lacks `BillingApprover` | Lacks base permission |
| **Tenant boundary** | `org-a` token reading `org-b` resource | Prevents cross-tenant leakage |
| **Explicit deny/SoD** | Creator cannot approve same invoice | Mandatory business rule |
| **Compromised/revoked credential** | Token/grant/key revoked | Credential no longer trustworthy |
| **Suspended/lost device** | Device reported lost | Cannot rely on old trust per policy |
| **Expired JIT lease** | PAM grant expired | Elevation window ended |
| **Resource legal/policy restriction** | Data blocked by classification | Cannot be legitimized by scores |

A 5/100 score can lead to ALLOW **only after** all mandatory authorization layers pass. **Successful STEP_UP also grants no new roles, replaces no resource owner approvals, and resolves no SoD conflicts**.

## 7. Factors composing a risk score

Signals may come from multiple layers:

| Signal group | Examples | Source/reliability notes |
|---|---|---|
| **Identity** | User risk, account state, enrollment/recovery history | Authoritative IdP/HRIS per field |
| **Authentication** | MFA method, phishing-resistant factors, failed attempts | Never trust client-asserted assurance claims |
| **Session** | Session age, reauthentication age, refresh reuse | New tokens do not prove recent MFA |
| **Device** | Managed enrollment, compliance, attestation, lost state | Requires trusted device ID/assessment timestamp |
| **Network** | IP reputation, ASN, Tor/proxy indicators | VPN/NAT/proxies cause false positives |
| **Geo/behavior** | Unusual travel, access hours, action sequences | Never infer definite malice from IP/location alone |
| **Resource/action** | Privileged action, export size, data classification | Often reflects impact more than threat likelihood |
| **Workload** | Issuer/subject/audience, CI/CD environment, secret age | M2M lacks human MFA equivalents |
| **Threat intelligence** | Credential leak indicators, known abuse | Requires freshness and false-positive handling |
| **Operational state** | Incidents, compromised services, monitoring outages | Never turn outages into `ALLOW_ALL` |

**Not every system should collect every signal**. Select signals justified by accuracy, necessity, and privacy aligned with control goals.

## 8. Signal provenance, freshness, and confidence

A risk score lacking source info easily creates **false assurance**. Record:

- **`sourceSystem` and `sourceAuthority`** per data type.
- **`observedAt`, `assessedAt`, `receivedAt`, and `expiresAt`/TTL**.
- **`signalVersion`/`modelVersion`** and value interpretation.
- **`confidence`/quality flag** when supplied by sources or validly evaluated.
- Verified **`tenantId`, `identityId`/`deviceId`/`sessionId`/`workloadId`**.
- **Clock skew** and event ordering when they affect conclusions.
- **Collection gaps**, API timeouts, and `UNKNOWN` states.

For instance, **MDM COMPLIANT at 08:00** does not prove compliance at 20:00. **IP risk from the last login** is not necessarily the risk of the current API call. Freshness rules must reflect sensitivity and signal volatility.

**Never default to LOW when PIP/MDM/SIEM fails**. Distinguish **measured low** from **unmeasurable**.

## 9. Risk dimensions should not be summed arbitrarily

Risk generally combines at least **likelihood** and **impact**. If a risk score already folds in resource sensitivity, adding the same impact factor again unknowingly causes **double counting**.

For example, an organization uses:

~~~text
SessionThreatScore = f(authentication, device, network, behavior)
ResourceImpactTier = classification(resource, action)
OverallDecision = policy(SessionThreatScore, ResourceImpactTier, hardControls)
~~~

Other models compute a combined score across signals, yet must document it clearly. A **risk score of 70 from unusual IP** is not equivalent to **a risk score of 70 from suspected account compromise**; both may warrant different actions.

**Hard indicators** like confirmed revoked credentials can trigger DENY directly instead of just adding points. Conversely, correlated weak signals (new IP, new ASN, new geo) should not count as three independent proofs if all stem from one VPN connection.

## 10. User, device, session, and transaction signals are different scopes

| Risk scope | Observed entity | Example | Evaluation cadence |
|---|---|---|---|
| **User/identity risk** | Identity and credentials | Suspected account compromise | Event-driven and per risk policy |
| **Sign-in risk** | Authentication event | New IP + failure pattern | Every login |
| **Session risk** | Authenticated session | Token reuse, posture shift | Throughout session as needed |
| **Device risk** | Machine and management state | Lost, malware, stale posture | When posture/MDM changes |
| **Transaction risk** | Specific action | Full data export | Every sensitive action |
| **Resource impact** | Accessed object | Database secrets, payment approvals | Per classification/version |
| **Workload risk** | Service principal/CI runner | Broad trust subject, leaked secret | Every issuance/use as supported |

**One LOW-risk SSO login does not guarantee every later operation is LOW risk**. A user may sign in normally and suddenly mint an admin PAT, or lose their device after establishing a session.

Risk thresholds must be **evaluated at the right decision points**: sign-in at the IdP, token issuance at the authorization server, and resource actions at the API/PEP.

## 11. Thresholds on authentication flows and Conditional Access

At **IdP/Conditional Access**, risk thresholds can lead to:

- **ALLOW authentication** if identity/credentials pass and baseline policy is met.
- **STEP_UP MFA** when higher assurance is required.
- **REQUIRE_MANAGED_DEVICE** or compliance checks.
- **REAUTHENTICATE** when sessions age out.
- **RESTRICT_SESSION** per app capabilities, e.g., limit downloads.
- **DENY** when high-risk signals/hard denies trigger per policy.
- **ESCALATE_FOR_REVIEW** or open an incident on suspected compromise.

**MFA challenges do not automatically guarantee phishing resistance**. For highly sensitive actions, policy may mandate **phishing-resistant authenticators**, device binding, or specific assurance rather than merely adding an OTP step.

If a session previously completed MFA, policy must separate **still-acceptable assurance** from fresh step-up needs. Never force constant MFA unnecessarily; coordinate **`auth_time`, `amr`/`acr` per IdP contract**, and session freshness.

## 12. Thresholds at resource server authorization

Even after the IdP permits sign-in, resource servers must verify:

~~~text
Request: user iam-482 -> POST /org-a/payments/approve
Authentication: verified access token for payments-api
Base access: role PaymentApprover for org-a/cost-center-7
SoD: invoice.createdBy != iam-482
Resource impact: HIGH
Session risk score: 55
Action policy: STEP_UP if score >= 30
Decision: CHALLENGE_OR_DENY until step-up satisfied
~~~

**Resource authorization must never trust actor, tenant, or `riskScore` claims sent by browsers** without trusted verifiers. Tokens need valid **issuer, audience, expiry, scope**, and session policies; risk scores must come from **protected risk engines/PIPs** with versioning and freshness.

A **PDP Permit** matters only when the **PEP actually blocks or permits the action/resource**. If batch APIs or local admin paths bypass the PEP, accurate thresholds leave those paths exposed.

## 13. Designing Risk × Resource × Action decision tables

Suppose an organization defines 3 impact levels (LOW, HIGH, CRITICAL) and the risk bands from Section 5:

| Risk band | Read internal info (LOW impact) | Export customer data (HIGH impact) | Modify IAM policy (CRITICAL impact) |
|---|---|---|---|
| **LOW** | ALLOW if base authz passes | ALLOW with mandatory assurance | REQUIRE_JIT + strong step-up + approval |
| **MEDIUM** | STEP_UP or restrict per policy | STEP_UP + additional controls | DENY or independent review |
| **HIGH** | RESTRICT/STEP_UP per risk | DENY | DENY + alert |
| **CRITICAL** | DENY per policy | DENY + alert | DENY + incident response |
| **UNKNOWN** | RESTRICT or remediation-only per policy | DENY/REQUIRE_VALID_EVIDENCE | DENY |

This table illustrates **behavior only after hard controls pass**. Requests lacking base permission always DENY regardless of "ALLOW" cells.

**Risk and impact are not always linear**, yet thresholds must stay monotonic/consistent: within the same scope and equal conditions, raising risk must never accidentally widen access from DENY to ALLOW.

## 14. Decision flow: from signal to enforcement

~~~mermaid
flowchart TD
    A["Request from human or workload"] --> B["Verify actor/token/credential"]
    B --> C{"Hard deny or missing base permission?"}
    C -->|"Yes"| D["DENY + audit"]
    C -->|"No"| E["Read trusted risk signals from PIP"]
    E --> F{"Sources fresh and trustworthy?"}
    F -->|"No"| G["UNKNOWN / INDETERMINATE policy"]
    F -->|"Yes"| H["Risk engine computes versioned score/band"]
    H --> I["Policy combines impact/action and thresholds"]
    I --> J{"Outcome?"}
    J -->|"ALLOW"| K["PEP enforce + audit decision"]
    J -->|"STEP_UP"| L["IdP/verifier requires fresh assurance"]
    L --> M{"Step-up valid?"}
    M -->|"Yes"| N["Re-evaluate full policy"]
    N --> C
    M -->|"No"| D
    J -->|"DENY"| D
    J -->|"RESTRICT"| O["PEP enforces restricted rights only"]
    G --> P{"Approved fallback/remediation exists?"}
    P -->|"Yes"| O
    P -->|"No"| D
~~~

The diagram highlights that **risk evaluation never replaces authorization**. After step-up, systems must **re-evaluate base permissions and identity state** before accepting requests. A request eligible at the start may have lost permissions while waiting for verification.

**PEPs must enforce real outcomes**. If the PDP returns RESTRICT while the API lacks restricted actions, never silently convert it to `ALLOW_ALL`; policy must mandate blocking or routing to a safe flow.

## 15. Action-level thresholds rather than user-only thresholds

User-level thresholds can fall short for an application:

~~~text
User: iam-482, session risk = 42 (MEDIUM)
Action A: READ_STATUS      -> impact LOW   -> STEP_UP if policy requires
Action B: EXPORT_CUSTOMERS -> impact HIGH  -> STEP_UP + export controls
Action C: ASSIGN_ORG_ADMIN -> impact CRIT  -> DENY or independent JIT workflow
~~~

A **risk score of 42** need not yield the same outcome across every action. Still, **avoid hardcoding hundreds of thresholds across controllers**: use **versioned central policies**, uniform local enforcement, and a test matrix.

Key parameters:

| Parameter | Meaning |
|---|---|
| **actionId** | READ, EXPORT, APPROVE, DELETE, MANAGE_ACCESS |
| **resourceClassification** | Sensitivity confirmed by data owner |
| **principalType** | Employee, guest, privileged, workload |
| **environment** | Production, staging, development |
| **authnAssurance** | Authentication strength sufficient for action |
| **riskBand/score** | Freshly evaluated risk assessment |
| **entitlementScope** | Approved role/permissions and tenant |
| **approval/JIT lease** | Additional authority when needed |

**Resource classifications must come from authoritative catalogs/sources**. Never trust classification tags attached by clients trying to qualify for looser thresholds.

## 16. Step-up MFA: thresholds leading to extra controls

A common option for MEDIUM risk is **step-up authentication**. Still distinguish:

1. **MFA enrollment**: has the user registered a factor?
2. **MFA challenge**: when is the user prompted to prove it?
3. **Authenticator assurance**: does the factor type satisfy action policy?
4. **Authentication freshness**: how recent was the authentication?
5. **Post-step-up risk**: does a suspected compromise still require blocking?
6. **Authorization**: does the user hold the role and permission for that action?

For example, a password-signed-in user flagged MEDIUM may pass WebAuthn/passkey step-up and get re-evaluated by the resource server. Yet if the system detects **refresh token reuse from an unauthorized source**, step-up alone may not remediate it; policy can force session revocation and investigation.

**Step-up should carry its own TTL/freshness**, never marking accounts "trusted forever" after one MFA. **Never let an OTP success create an Admin role** lacking prior approval.

## 17. UNKNOWN and INDETERMINATE risk: choosing safe behavior

UNKNOWN states arise from:

- Risk service timeouts or outages.
- MDM/device posture not yet reported.
- PIP returning unverified-source attributes.
- Failure to load policy versions.
- Ambiguous user/session mappings.
- Source clock skew invalidating evidence.
- Scoring models unsupported for a new workload class.
- Log collectors halting operations.

| Resource/action | Handling when risk is UNKNOWN |
|---|---|
| Public content | May proceed under standard policy |
| Low-risk internal reads | Restrict/step-up or await review if approved |
| Sensitive data export | DENY or `REQUIRE_TRUSTED_EVIDENCE` |
| Creating privileged credentials | DENY if mandatory risk/assurance missing |
| Critical recovery/incidents | Authorized emergency fallback with compensating audit |

**No score does not equal score = 0**. Nor should every UNKNOWN lock down the entire enterprise in all situations: policy needs pre-approved **failure modes** tailored by action, data, and availability impact.

A safe fallback requires **scope, expiry, approvers, evidence, monitoring, and post-event review**; never implement `riskServiceDown → allowAll`.

## 18. Risk engines and policy engines can be separate components

A sound architecture separates:

- **Signal collectors/PIP**: gather auth, device, network, session, HR, and resource data.
- **Risk engine**: computes score/band, model version, and provenance.
- **Policy administration (PAP)**: defines thresholds, hard controls, and action mappings.
- **Policy decision (PDP)**: combines scores, principals, actions, resources, and hard controls.
- **Policy enforcement (PEP)**: blocks, triggers step-up, or restricts at apps/APIs.
- **Audit/SIEM**: records events and catches bypasses/drift.

~~~mermaid
flowchart LR
    H["HRIS / IAM / IGA"] --> PIP["Trusted PIP"]
    D["MDM / Device"] --> PIP
    ID["IdP / MFA / Session"] --> PIP
    S["SIEM / Threat intel"] --> PIP
    PIP --> RE["Risk scoring engine"]
    RA["Resource & action catalog"] --> PDP["Policy Decision Point"]
    RE --> PDP
    PA["PAP: thresholds / guardrails / versions"] --> PDP
    C["Client / workload"] --> PEP["PEP API / gateway"]
    PEP --> PDP
    PDP --> PEP
    PEP --> T["Target resource/action"]
    PDP --> A["Decision audit"]
    PEP --> A
~~~

**The PDP does not replace the PEP**: a sound risk policy skipped by an API endpoint remains an enforcement hole. Audits must include **batch, CLI, API, direct DB, and service-to-service** paths as appropriate.

## 19. Risk-score freshness and decision caching

Risk scores can be cached to cut latency, yet distinguish:

| Data/cached object | What to consider |
|---|---|
| **Risk signal** | Signal age, source, event invalidation |
| **Computed score** | Scoring model version, `assessedAt`, TTL |
| **PDP decision** | Resource/action, user, session, tenant, `policyVersion` |
| **Authorization role** | Mover/Leaver timestamps, entitlement version |
| **Device compliance** | Posture shifts or lost devices |
| **Token validation** | Exp, revocation epoch, audience, and session |

A **cached ALLOW must never outlive tokens, JIT leases, or revoked permissions**. Even caching a LOW risk score for an hour is unsuitable if sensitive resources require device checks every few minutes.

Cache keys must bind **principal, tenant, action, resource scope, session/credential context, and policy version**; keying solely on `userId` risks reusing a low-sensitivity ALLOW for an admin operation.

**Risk cache TTLs** should match signal volatility and revocation SLAs; no single number fits every application.

## 20. Volatile risk within a single session

A session may start safe and turn risky:

~~~text
09:00  User logs in from managed laptop, score 12 -> LOW
09:30  Token refresh, score 18 -> LOW
10:00  Device reported lost, hard control SUSPENDED
10:01  Old session/token may still be unexpired
10:02  PEP must enforce device revocation/online policy
10:03  Sensitive API request -> DENY per policy
~~~

Do not evaluate risk solely at login. Points requiring **re-evaluation**:

- Authentication assurance or session age shifts.
- Token issuance/refresh, especially for new scopes.
- Increasing resource/action sensitivity (export, delete, grant).
- Device posture changes or credential revocations.
- HR Mover/Leaver events, sponsor/contract expirations.
- Detected account compromise anomalies.
- Expiring emergency/JIT leases.

**One user can hold multiple sessions with different risks**. Never copy Session A's LOW score onto Session B, or reuse a browser login's score for a CI/CD service principal.

## 21. Hysteresis and avoiding constant decision oscillation

If scores wobble around threshold 60:

~~~text
09:00  59 -> MEDIUM
09:01  61 -> HIGH
09:02  58 -> MEDIUM
09:03  62 -> HIGH
~~~

Apps can flap permissions or spam MFA without careful design. **Hysteresis**, **debounce**, **cooldowns**, and **minimum hold times** are techniques to consider:

- **Escalate quickly** when crossing upward into risk, especially on sensitive actions.
- **De-escalate only after** sufficient evidence or stability windows per policy.
- Do not drop from HIGH to LOW merely because one signal briefly stopped firing.
- For compromise indicators, require **reauthentication, revocation, and security review** rather than waiting for scores to drift down.
- Log `currentBand`, `previousBand`, `stateTransitionReason`, `assessedAt`.

**Hysteresis must never disable hard denies or prolong expired rights**. Upon user Leaver, revoked tokens, or ended JIT leases, DENY applies immediately per policy regardless of fluctuating scores.

## 22. Thresholds for privileged accounts and emergency access

For accounts able to modify IAM policies, read secrets, alter backups, or disable security controls:

- **Baseline authorization** must grant only valid roles/permissions; never use LOW risk to escalate privileges.
- **JIT/PAM** activates inside bounded time windows tied to incidents/tickets/owners when needed.
- **Strong authentication/step-up** may be mandatory **across every risk band**.
- **SoD** checks self-approval, role-grant rights, and audit deletion.
- **Transaction risk** evaluates actions like creating keys or exporting secrets, not sign-in risk alone.
- **HIGH/CRITICAL risk** can DENY and trigger investigation before use.
- **Emergency continuity** must be a pre-approved policy with separate limits and evidence.

A LOW-risk operator still cannot spin up **standing OrgAdmin** if policy grants only 20-minute emergency JIT roles. **Risk thresholds add conditions**, never replacing approvals, role catalogs, or hard cutoffs.

If PAM/IdP fails right during recovery, fallback may use a **tested independent break-glass path**. It must log actor, reason, scope, session, and post-review—never simply stripping all risk controls.

## 23. Thresholds for service accounts and workload identities

**Non-human identities** lack human sessions/MFA. Risk signals must fit:

| Workload signal | Risk |
|---|---|
| **Unaccepted issuer** | Forged token/federation or wrong trust |
| **Audience/subject mismatch** | Token meant for another service |
| **Unexpected runner/repository/branch** | CI/CD spoofing a trusted workload |
| **Exposed static key** | Credential replay despite short-lived access tokens |
| **Over-scoped role** | Service needs READ yet holds ADMIN |
| **Workload owner Leaver** | Owner drift; secret previously readable by departed staff |
| **Runtime compromise** | Pod/host hijacked |
| **Unexpected geography/volume** | Potential abuse; inspect infrastructure context |
| **Credential age/rotation failure** | Residual secret risk |

A pipeline running from a new runner is not automatically an attacker; it may be a deployment migration. Yet if the **federation subject fails trust policy**, that is a **hard deny**—never bumping a score to 65 and prompting human MFA.

**Managed identities or short-lived tokens do not waive reviews**. If every namespace can assume a production role, attackers can keep minting valid tokens even if each lasts only minutes.

## 24. Device trust and risk thresholds

**Device registration**, **MDM enrollment**, **compliance**, **attestation**, and **authentication** are distinct states:

| Device fact | Role in risk decisions |
|---|---|
| Registered | Has identity record; does not prove posture |
| Managed/enrolled | Enrolled via a trusted management source |
| Compliant | Meets baseline at checked `assessedAt` |
| Attested | Evidence for certain hardware/key/boot claims |
| Lost/suspended | May trigger hard deny/incident |
| Unknown/stale posture | Never auto-treat as compliant/LOW |
| Expired/revoked certificate | Credential no longer accepted |

**Device risk must bind to resource policy**; BYOD need not ban all access everywhere. Systems may allow BYOD into low-sensitivity pages via browser while blocking exports or admin actions lacking managed devices.

**Never use client-sent serial numbers/IPs as proof of device identity**. PoP, certificates, MDM/attestation verifiers, and trusted sources assist verification within their own bounds.

## 25. Joiner: thresholds must not grant access before start time

Suppose a newcomer's account is created Nov 29 while employment takes effect Dec 01:

~~~text
Account: PROVISIONED
Employment relation: FUTURE_START
Risk score: 8 (LOW)
Request: READ production reports
Base eligibility: FALSE until startAt
Decision: DENY
~~~

Joiner processes should:

1. HRIS/sponsor confirms identity, organization, `employmentRelation`, and `startAt`.
2. IAM/IGA calculates expected rights and role risk tiers.
3. Approve sensitive roles, SoD, and policies prior to provisioning.
4. Pre-stage IdP account/SSO/MFA without granting early production rights.
5. Risk engine evaluates signals only for eligible requests.
6. Resource servers check **hard eligibility + permission + thresholds**.
7. Test **ALLOW when eligible** and **DENY before `startAt` or out of scope**.

Low scores never legitimize **fake accounts, unproofed identities, wrong tenants, or ungranted roles**.

## 26. Mover: low scores do not preserve old roles

When a user moves from Atlas to Nova:

~~~text
Before Mover:
    AtlasEditor = ACTIVE
    risk = LOW

After Mover effectiveAt:
    AtlasEditor = REVOKED
    NovaViewer = APPROVED
    old access token still carries AtlasEditor claim
    risk = LOW
~~~

**Never ALLOW Atlas editing just because risk is LOW**. Require:

- Recomputing **expected rights** and revoking old roles across IdP/SCIM/SaaS/direct ACLs.
- Verifying **current authorization** at backends, even when old JWTs have unexpired `exp`.
- Applying **security epochs, token introspection, denylists, policy re-evaluation, or short TTLs** matching risk/SLAs as needed.
- Blocking **old events/late approvals** from re-granting old roles.
- Maintaining accurate **tenant/organization relations** when users hold multiple valid roles.
- Recording **effective-deny verification**, not merely `IGA ticket CLOSED`.

Risk thresholds are a **layer analyzing compromise likelihood**, never a replacement for **business permission lifecycles**.

## 27. Leaver: hard cutoffs beat every risk score

For Leavers, authoritative sources confirm employment ended:

| Step | State to verify |
|---|---|
| HRIS/contract source | Relation ended with `effectiveAt` |
| IAM/IGA | No out-of-policy entitlements remain |
| IdP/SSO | Accounts/sessions/grants disabled/revoked |
| SCIM/target SaaS | Groups, roles, direct ACLs updated |
| OAuth/resource server | Old tokens Denied within SLA |
| PAM/JIT | Leases and elevated sessions terminated |
| Devices/credentials | PATs, SSH keys, local credentials handled |
| NHI ownership | Service bots transfer owners/rotate secrets if needed |

For a Leaver user, **a risk score of 3 never permits sign-in**. Even if the risk score cannot be retrieved, **hard deny stays active** from Leaver/authorization state.

**SCIM `active=false` does not stop JWTs validated offline by APIs or local PATs**. Processes must **reconcile targets and execute negative access checks** within authorized testing scopes. If a target lacks verification support, mark **UNVERIFIED**, never reporting access fully cut.

## 28. Contractors, guests, and time-bounded sponsorship

External parties carry **`contractEndAt`, sponsor, tenant associations, and access rules differing from employees**.

For example, a guest has LOW risk yet their sponsor departed or contract expired:

~~~text
identityType = EXTERNAL_GUEST
sponsorState = INACTIVE
contractEndAt = 2026-11-30T17:00+07:00
requestAt = 2026-12-01T09:00+07:00
riskScore = 12

Result: DENY because guest access eligibility expired
~~~

Policies may set **lower step-up thresholds for guests** touching sensitive data, grounded in risk and impact assessments. Never assume "all external users are malicious"; thresholds must rest on signals, resource impact, trust, and business needs.

**Guests must never widen scope into another tenant via valid auth/sessions**. Cross-tenant access requires explicit authorization, federation trust, and approvals per organizational policy.

## 29. Token, SSO, and session risks must connect properly

Risk at token issuance may not mirror risk at API invocation:

~~~text
09:00  SSO login, riskScore=14, access token A exp=09:30
09:10  Device marked COMPROMISED
09:11  Risk engine updates riskScore=94
09:12  Token A still has valid signature and unexpired exp
09:13  API executes sensitive operation
~~~

If the API checks only **signature + `exp`**, the 09:13 request ALLOWs despite updated policy requiring DENY. Risk-based access must clarify **when and where re-evaluation occurs**:

| Layer | What to verify |
|---|---|
| **IdP sign-in** | Login/session risk and factor assurance |
| **Authorization server** | Client/user eligibility, scopes, token issuance policy |
| **Refresh grant** | Active grant, rotation/reuse, revoked state |
| **Resource server** | Valid issuer/audience/`exp` plus current permissions/resource risk |
| **Session cache** | Risk state, security epoch, and stale Permits |
| **Audit/SIEM** | Timeline of session risk and action outcomes |

**ID tokens are authentication tokens for OIDC clients**, not arbitrary API access tokens. **Refresh tokens are never bearer credentials for resource servers**. **JWT `exp` never handles rising risk or Mover/Leaver mid-lifetime**; revocation/freshness controls are needed as required.

## 30. Risk evaluation rules and how to choose thresholds

Setting thresholds should be a reasoned process:

1. **Define the decision goal**: cut account takeovers, stop credential replay, curb data exfiltration, or guard admin actions?
2. **Select population/resource/action**: employee sign-in, high-risk exports, or workload token issuance?
3. **Define labels/outcomes** when using real data: confirmed incidents, unauthorized access attempts, fraud cases, benign transactions.
4. **Assess data completeness**: logging coverage, missing cohorts, bad labels, policy shifts.
5. **Design versioned scores/rules** with explainable scope.
6. **Choose thresholds by risk appetite** and false-positive/false-negative costs.
7. **Measure impact** on historical data and controlled trials.
8. **Add score-independent hard denies/step-up policies**.
9. **Approve changes and roll out** to small cohorts before broad enforcement.
10. **Monitor drift/outcomes and recalibrate periodically**.

**Avoid picking 70 merely because it sounds "dangerous"**. When 0–100 scores rely on uncalibrated heuristics, document their technical meaning, limits, and expected threshold behavior.

## 31. Illustrative scoring example — and its limitations

A manual scoring scheme might use:

~~~text
Initial score = 0
New unmanaged device                    +25
Unfamiliar network with weak reputation +20
Authentication anomalies                +25
Sensitive bulk export action            +15
Known session token reuse               +40

score = min(100, sumOfApplicableWeights)
~~~

Suppose a request shows **new device + unusual network**: score is 45, falling in MEDIUM per the earlier table. Yet this example illustrates clear caveats:

- **Weights are not derived from any security standard**.
- Signals can be **correlated**; independent addition double-counts.
- If resource impact already sits in the action matrix, scoring bulk export again double-counts it.
- "Known token reuse" may require a **hard deny**, not merely +40.
- Missing inputs must never become **0 points**.
- Output 45/100 cannot be read as 45% probability.

In deployments, use **documented risk models with confidence/coverage and historical replay tests** or reasoned policy rules; avoid shipping the weights above as default production formulas.

## 32. Risk threshold evaluation JSON output

Example of a normalized decision context:

~~~json
{
  "assessmentId": "risk-assessment-2026-0192",
  "assessmentVersion": "v3",
  "assessedAt": "2026-11-23T09:15:00+07:00",
  "validUntil": "2026-11-23T09:17:00+07:00",
  "principal": {
    "identityRef": "iam-user-482",
    "identityType": "EMPLOYEE",
    "tenantId": "org-a",
    "employmentRelationRef": "emp-org-a-482"
  },
  "sessionRef": "session-482-03",
  "deviceRef": "dev-org-a-000482",
  "resource": {
    "resourceId": "payments/invoice-782",
    "classification": "HIGH",
    "action": "APPROVE_PAYMENT"
  },
  "signals": [
    {
      "signalType": "NEW_DEVICE",
      "value": true,
      "source": "device-trust-service",
      "observedAt": "2026-11-23T09:14:00+07:00"
    },
    {
      "signalType": "NETWORK_REPUTATION",
      "value": "UNFAMILIAR",
      "source": "network-risk-service",
      "observedAt": "2026-11-23T09:14:30+07:00"
    }
  ],
  "riskScore": 45,
  "riskBand": "MEDIUM",
  "modelVersion": "risk-rules-v12",
  "policyVersion": "payments-risk-threshold-v6",
  "baseAuthorization": "PERMIT",
  "hardDeny": false,
  "requiredControl": "STEP_UP_PHISHING_RESISTANT_MFA",
  "finalDecision": "CHALLENGE_PENDING",
  "evidenceCoverage": "SUFFICIENT_FOR_THIS_POLICY",
  "correlationId": "payments-request-782-04"
}
~~~

**This is a custom illustrative schema**, not a standard format for any IdP, OAuth server, or PDP. **`riskScore`, signal sources, and `assessmentValidUntil`** must come from trusted sources. Never put **raw IPs, tokens, credentials, or unnecessary PII** into widely distributed logs.

`CHALLENGE_PENDING` is not ALLOW. Post-step-up, emit a **final authorization decision** carrying updated actor/session, resource/action, and evidence while re-checking hard controls.

## 33. Illustrative YAML of a versioned threshold config

~~~yaml
policy:
  id: payment-risk-threshold
  version: v6
  organization: org-a
  score:
    min: 0
    max: 100
    requireFiniteNumber: true
    bands:
      - name: LOW
        minInclusive: 0
        maxExclusive: 30
      - name: MEDIUM
        minInclusive: 30
        maxExclusive: 60
      - name: HIGH
        minInclusive: 60
        maxExclusive: 85
      - name: CRITICAL
        minInclusive: 85
        maxInclusive: 100
  hardControls:
    - DENY_IF_IDENTITY_RELATION_INACTIVE
    - DENY_IF_RESOURCE_TENANT_MISMATCH
    - DENY_IF_NO_BASE_ENTITLEMENT
    - DENY_IF_EXPLICIT_POLICY_DENY
    - DENY_IF_CREDENTIAL_REVOKED
    - DENY_IF_JIT_LEASE_EXPIRED
  actionPolicy:
    APPROVE_PAYMENT:
      impact: HIGH
      LOW: ALLOW_IF_ASSURANCE_SUFFICIENT
      MEDIUM: STEP_UP_PHISHING_RESISTANT_MFA
      HIGH: DENY
      CRITICAL: DENY_AND_ALERT
      UNKNOWN: DENY
    READ_INTERNAL_STATUS:
      impact: LOW
      LOW: ALLOW
      MEDIUM: STEP_UP_IF_ASSURANCE_STALE
      HIGH: RESTRICT
      CRITICAL: DENY
      UNKNOWN: RESTRICT_OR_REMEDIATE
  assessment:
    maxAgeSecondsForHighImpact: 120
    rejectClientSuppliedRiskScore: true
  audit:
    logSignalsByReference: true
    includeRawCredentials: false
~~~

**This is illustrative YAML**, not an official config for Keycloak, Entra ID, Spring Security, or any product. Numeric cutoffs are not mandatory standards. In practice, **schema validation** must check contiguous bands with zero overlaps, zero gaps, all required actions covered, and nothing outside 0–100.

`DENY_IF_NO_BASE_ENTITLEMENT` must not infer from unverified claims. Resource servers must enforce true object- and tenant-level authorization.

## 34. Pseudocode: applying thresholds without overriding hard controls

~~~text
evaluateRiskBasedAccess(request, trustedNow):
    identity = verifyPrincipalAndCredential(request)
    if identity.unverified:
        return DENY_AUTHENTICATION

    resource = loadAuthoritativeResourceAndTenant(request.resource)
    policy = loadCurrentApprovedPolicy(resource, request.action)
    if policy.unavailable:
        return DENY_OR_APPROVED_CONTROLLED_FALLBACK

    if not identity.activeFor(resource.organization, trustedNow):
        return DENY_INACTIVE_RELATION
    if not resource.tenantMatches(identity, request):
        return DENY_CROSS_TENANT
    if not authorizeBaseEntitlement(identity, request.action, resource):
        return DENY_NO_PERMISSION
    if violatesHardDenyOrSoD(identity, request, policy):
        return DENY_HARD_CONTROL

    assessment = getTrustedCurrentRiskAssessment(
        identity, request.session, request.device,
        request.action, resource, trustedNow
    )

    if assessment.missingOrInvalidOrStale:
        return policy.outcomeForUnknownRisk(request.action, resource)

    score = assessment.score
    if not isFiniteNumber(score) or score < 0 or score > 100:
        return policy.outcomeForUnknownRisk(request.action, resource)

    band = policy.findExactlyOneRiskBand(score)
    outcome = policy.outcomeFor(band, resource.classification, request.action)

    if outcome == STEP_UP:
        result = verifyFreshAuthenticationWithRequiredAssurance(request)
        if not result.satisfied:
            return DENY_OR_CHALLENGE
        return reevaluateAllHardControlsAndRiskPolicy(request, currentTrustedNow())

    recordSanitizedDecision(policy.version, assessment.id, outcome)
    return enforceAtResourceServer(outcome, request, resource)
~~~

**Never push all business authorization into risk scores** and skip hard denies. Upon step-up success, **avoid infinite recursion**: re-run with updated session assurance, challenge retry caps, loop guards, and current score/authorization checks.

A **PDP decision** requires PEP enforcement. If policy returns RESTRICT while the API lacks a restricted mode, never silently turn it into Permit.

## 35. Illustrative Java: exact-boundary band classification

The Java code below handles only **score banding** and one sample outcome function; **it is not a production authorization engine**. It follows Section 5 rules without validating tokens or user permissions.

~~~java
public final class RiskThresholds {
    public enum Band {
        LOW, MEDIUM, HIGH, CRITICAL, UNKNOWN
    }

    public enum Decision {
        ALLOW_AFTER_BASE_AUTHZ, STEP_UP, DENY
    }

    private RiskThresholds() {}

    public static Band classify(Double score) {
        if (score == null || !Double.isFinite(score)
                || score < 0.0 || score > 100.0) {
            return Band.UNKNOWN;
        }
        if (score < 30.0) return Band.LOW;
        if (score < 60.0) return Band.MEDIUM;
        if (score < 85.0) return Band.HIGH;
        return Band.CRITICAL;
    }

    // Example for a HIGH-impact operation only.
    // Must be called AFTER authentication, entitlement,
    // tenant and hard-deny checks have succeeded.
    public static Decision highImpactDecision(
            Band band, boolean assuranceSatisfied) {
        if (band == null || band == Band.UNKNOWN) {
            return Decision.DENY;
        }
        return switch (band) {
            case LOW -> assuranceSatisfied
                    ? Decision.ALLOW_AFTER_BASE_AUTHZ
                    : Decision.STEP_UP;
            case MEDIUM -> Decision.STEP_UP;
            case HIGH, CRITICAL -> Decision.DENY;
            case UNKNOWN -> Decision.DENY;
        };
    }
}
~~~

**This function grants no permissions**; it assumes mandatory checks already succeeded elsewhere. Never read **`Double score`** straight from client requests to decide ALLOW. Switch expressions fit modern Java versions supporting them; adjust syntax for older Java.

In production, load thresholds from a **versioned policy source**, verify **`assessedAt`, signal quality, identity relation, action/resource**, audit, and enforce via PEPs. If the risk engine outputs **NaN, Infinity, -1, or 101**, `UNKNOWN` must trigger defined handling rather than being coerced to LOW.

## 36. Calibration techniques: false positives and false negatives

Lower thresholds catch more suspicious cases yet raise **false positives**; higher thresholds cut friction yet risk more **false negatives**. Exact relationships depend on models, labels, actions, and populations.

| | Actually attack/abuse | Actually legitimate |
|---|---|---|
| **Rule blocks/alerts** | True Positive (TP) | False Positive (FP) |
| **Rule allows through** | False Negative (FN) | True Negative (TN) |

Common metrics:

~~~text
Precision = TP / (TP + FP)
Recall (TPR) = TP / (TP + FN)
False Positive Rate = FP / (FP + TN)
False Negative Rate = FN / (FN + TP)
~~~

Formulas are meaningful only when **labels are trustworthy**. Missing an incident report does not automatically mean True Negative, and a SIEM alert is not automatically ground-truth attack.

**Base rates matter deeply**: when attacks are rare, a seemingly low FPR still creates excessive MFA prompts or lockouts. Evaluate **security, handling time, business impact, accessibility, and availability**, never optimizing one metric in isolation.

## 37. Calibrating scores, selecting thresholds, and validating over time

If a score is intended as a probability, perform **probability calibration** on reliably labeled datasets; if it is merely a rank order, call it an **ordinal/heuristic score**.

Steps:

1. **Split data chronologically** to prevent train/test leakage from the same incident or session.
2. **Evaluate by resource/action/persona**: employees, guests, workloads, privileged.
3. **Check precision/recall/FPR** and impacts across candidate thresholds.
4. **Validate on fresh time periods** and scenarios unseen during training.
5. **Analyze drift** across source IPs, devices, factors, and user behavior.
6. **Keep hard deny rules outside scoring** so models cannot "offset" them with points.
7. **Measure step-up/deny impact** on UX and operations.
8. **Document threshold rationale**, approvers, and rollback plans.

A threshold tuned for **routine logins** may fail for **production data exports**. If a model trained on sign-in events, do not assume it predicts API fraud accurately.

**Never interpret 80 as "80% compromised"** lacking matching calibration and validation.

## 38. Shadow mode, canaries, and threshold rollouts

Lowering a threshold from 60 to 40 can cause sudden spikes in challenges or blocks. A rollout process:

- **Offline replay** against historical data noting full assumptions/limits.
- **Shadow evaluation**: compute projected outcomes without enforcing to gauge impact, without exposing sensitive data.
- **Canary rollout** on a small user/app/resource cohort with owners and rollback plans.
- **Safety checks**: hard denies remain enforced in all modes; never weaken production protection unapproved.
- **Outcome telemetry**: step-up completions, Denies, false-positive investigations, API latency.
- **Threshold version comparisons**: policy v5 vs v6 over exact populations and normalized exposure.
- **Clear approval/rollback criteria** if outages, false positives, or bypasses climb.

**Shadow mode is never a place to turn off hard denies** in production. A new risk rule may run in shadow, while mandatory safety rules stay enforced.

If the risk scoring system fails during canary, fall back to the **approved UNKNOWN handler**, never using an unverified new policy to widen access.

## 39. Drift, monitoring, and threshold tuning cycles

Once in production, monitor:

| Signal | Meaning |
|---|---|
| **Risk score distribution** | Scores suddenly clustering at extremes |
| **Challenge rate** | Step-up rate by action/resource/client |
| **Challenge success/failure** | Assurance quality and UX |
| **Deny/incident confirmations** | Policy effectiveness and error rates |
| **Risk UNKNOWN rate** | Signal/source coverage gaps |
| **Signal freshness violations** | MDM/IdP/PIP delivering stale data |
| **Policy version divergence** | PDP/PEP applying different thresholds |
| **Unexpected ALLOW post-revoke** | Broken hard controls/cached decisions |
| **False positive impact** | Misblocked users, productivity/outages |
| **Privilege bypass paths** | APIs skipping risk/authorization policies |
| **Authentication method drift** | Users shifting factors, new devices |
| **Decision latency** | Risk lookups delaying transactions |

Risk shifts come from **new attacks**, **legitimate business changes**, or **broken input data**. Never lower scrutiny by bumping thresholds when blocks spike without root-cause analysis.

Assign **owners, review cadences, and emergency rollbacks** for thresholds. **Never treat a single score tuning as permanent configuration**.

## 40. Privacy, fairness, and threshold explainability

Risk-based access consumes human-related data such as IPs, approximate locations, device IDs, activity times, and behavioral anomalies. Systems must govern **collection, purpose, accuracy, access permissions, and retention**.

| Topic | Principle |
|---|---|
| **Data minimization** | Use only signals needed for access control |
| **Source transparency** | Record sources, `assessedAt`, policy/model versions |
| **Sensitive attributes** | Never use sensitive traits as unfounded risk factors |
| **Proxy discrimination** | Check disparate impact from geo, language, networks, or device ownership |
| **Accessibility** | Step-up must offer usable options for accessibility needs |
| **Appeal/remediation** | Provide channels for false positives, lost devices, or failing factors |
| **Retention/access** | Limit who reads risk histories and how long they stay |
| **Explainability** | Provide helpful `reasonCode`s without leaking easily gamed anti-fraud logic |

A rising risk score because a user travels, uses VPN, or switches phones does not imply dishonesty. **IP/geo can act as indirect proxies** for personal situations or work setups, stepping up certain cohorts more often despite legitimate work.

Track **false positives, friction, and accessibility** across context cohorts under privacy rules. Avoid leaking detector secrets in error messages; return safe codes like `MFA_REQUIRED`, `DEVICE_STATE_STALE`, or `RISK_ASSESSMENT_UNAVAILABLE` as permitted.

## 41. Audit trail for Risk thresholds

Every access-affecting risk decision should log:

| Group | Attributes | Why needed |
|---|---|---|
| **Event** | `eventId`, `eventType`, `correlationId` | Trace sequence |
| **Actor** | Verified `principalRef`, `principalType`, `issuer` | Who requested |
| **Session/device** | `sessionRef`, `deviceRef`, `authenticationRef` | Context evidence |
| **Target** | `tenantId`, `resourceId`, `action` | Enforcement scope |
| **Risk** | `assessmentRef`, score/band, freshness, `modelVersion` | Applied thresholds |
| **Policy** | `policyId`/version, hard controls, required assurance | Decision rationale |
| **Decision** | ALLOW/STEP_UP/RESTRICT/DENY/UNKNOWN | PDP outcome |
| **Enforcement** | PEP action result, target operation/result | Proves execution |
| **Time** | `eventTime`, `receivedAt`, `evaluationAt` | Investigate ordering/drift |
| **Exception** | `approvalRef`, owner, `expiresAt` if any | Exception control |

Log example **without raw tokens**:

~~~json
{
  "eventId": "risk-decision-2026-1292",
  "eventType": "RISK_BASED_ACCESS_DECISION",
  "correlationId": "req-payments-782-04",
  "principalRef": "org-a/iam-user-482",
  "tenantId": "org-a",
  "resourceRef": "payments/invoice-782",
  "action": "APPROVE_PAYMENT",
  "assessmentRef": "risk-assessment-2026-0192",
  "riskScore": 45,
  "riskBand": "MEDIUM",
  "modelVersion": "risk-rules-v12",
  "policyVersion": "payments-risk-threshold-v6",
  "hardControlsResult": "PASS",
  "baseAuthorization": "PERMIT",
  "requiredControl": "STEP_UP_PHISHING_RESISTANT_MFA",
  "decision": "CHALLENGE_PENDING",
  "enforcementStatus": "NO_BUSINESS_ACTION_EXECUTED",
  "evaluatedAt": "2026-11-23T09:15:00+07:00"
}
~~~

**PDP sending CHALLENGE does not mean the user completed it**; once step-up passes, emit a new event and re-evaluate authorization. **Logging ALLOW does not prove backend completion** when operations run asynchronously.

Store audit trails where **privileged principals cannot arbitrarily alter/delete them**, with suitable integrity/access controls. Never keep raw refresh tokens, private keys, OTP seeds, or session cookies in logs.

## 42. Threat model for risk thresholds

| Threat | Example | Measures to consider |
|---|---|---|
| **Score injection** | Client sends `riskScore=0` | Risk assessment strictly from trusted server sources |
| **PIP spoofing** | Device claims `compliant=true` | Verifier/MDM and provenance |
| **Score tampering** | Attacker modifies model weights | Access controls, signed/versioned changes, audits |
| **Policy downgrade** | Raising high threshold from 60 to 99 | SoD approval, version diffs, deployment controls |
| **Risk lookup outage** | Service timeout → code falls back to Permit | UNKNOWN fail-safe and controlled continuity |
| **Cache confusion** | Read API Permit reused on admin endpoint | Full cache keys with action/resource/tenant |
| **Cross-tenant mix-up** | `org-a` risk applied to `org-b` | Namespaced principal/resource matching |
| **Expired token acceptance** | LOW risk bypasses `exp` | Mandatory token verifiers |
| **Replay/credential theft** | Old refresh token reused | Family revocation and hard indicators |
| **Missing enforcement path** | Batch API skips calling PDP | PEP coverage/integration tests |
| **Decision oscillation** | Score flips 59↔61 continuously | Hysteresis that never weakens hard denies |
| **Data poisoning** | Fake logs drive model risk down | Data validation, separated truth labels |
| **Privacy overreach** | Collecting full personal location histories | Minimization, retention/access reviews |
| **Alert suppression** | Admin turns off SIEM to lower risk | Independent auditing/monitoring |

Specifically, **risk engines directly impact availability**. If a buggy rule rates every account CRITICAL, require an **approved rollback/incident playbook**, never letting one individual shut off all security policies unaudited.

## 43. Governance: who can set or modify thresholds?

| Role | Responsibility | Boundaries |
|---|---|---|
| **Security/risk owner** | Approves risk appetite and high-impact thresholds | Cannot drop hard controls at whim |
| **Resource/data owner** | Sets impact and controls for resources | Cannot grant organization-wide permissions |
| **IAM/IdP owner** | Implements sign-in/session/step-up policies | Does not override app owner authorization |
| **Application owner** | Implements PEP and action-level enforcement | Never trusts client-supplied scores |
| **Risk engineering** | Builds and calibrates models/rules | Must document provenance, metrics, validation |
| **SRE/operations** | Runs pipelines and incident rollbacks | Cannot waive audits or approved security bounds |
| **SOC** | Investigates risk alerts and false positives | Alerts are not ground truth alone |
| **Independent auditor** | Reviews policy changes/effectiveness | Lacks implicit right to edit prod policies |

Threshold changes should include **policy diffs, test results, risk rationale, affected population, expected challenge/deny volume, approvers, rollout plans, rollback rules, and audit references**.

**Never let developers or operators governed by a threshold self-approve relaxing it** when SoD mandates separation. Emergency outage modes require compensating controls and post-event review.

## 44. Exceptions, manual reviews, and expiration rules

Valid business needs may hit risk engine false positives—e.g., an employee traveling unable to use an old device. An **exception** must specify:

- **Request/`incidentRef`** and business justification.
- Exact **subject, resource, action, tenant, and environment** exempted.
- Authorized **risk/approval owner**, independent where required.
- **Controls still mandatory**, e.g., auth assurance, base RBAC, SoD.
- **Compensating controls** like VPN/bastion, read-only limits, heightened auditing.
- **`startsAt`/`expiresAt`** and automatic expiration workflows.
- **Re-review** if device/role/tenant or threat state shifts.
- **Audits and negative tests** after expiry.

**Exceptions must never fabricate artificially low scores**. Preserve the original assessment and log a separate **override decision reference**. Never force `riskScore=0` simply because a manager approved letting the user work.

**Hard denies cannot be exempted** unless explicitly permitted by policy. Missing entitlements, revoked tokens, or tenant mismatches stay blocked even when an unusual-network exception is valid.

## 45. Practice scenario: Mover employee and sensitive transaction

**Context:** Lan works in **`org-a`**, previously held `AtlasEditor`, and just moved to the Nova team. Lan signs into SSO from a new device to view reports, then tries approving a payment.

### 45.1. Inputs and policy

~~~text
Identity: iam-lan-482
Employment: ACTIVE org-a
Role after Mover: Nova ReportViewer
Old AtlasEditor: REVOKED
Device: REGISTERED, compliance UNKNOWN
Network: new ASN
Risk score: 55 (MEDIUM)

Request A: READ Nova report
Request B: EDIT Atlas report
Request C: APPROVE_PAYMENT
~~~

### 45.2. Ordered decision-making

| Request | Base entitlement | Risk handling | Outcome |
|---|---|---|---|
| **READ Nova** | Holds Viewer | MEDIUM may STEP_UP/VERIFY_DEVICE | ALLOW after extra checks pass |
| **EDIT Atlas** | Revoked post-Mover | Hard deny: `NO_PERMISSION` | DENY even if MFA succeeds |
| **APPROVE_PAYMENT** | Lacks `PaymentApprover` | Hard deny: `NO_PERMISSION` | DENY before risk threshold |

Crucial point: **MFA step-up only re-verifies the subject**; it does not turn `ReportViewer` into `PaymentApprover`. If the target still retains a direct Atlas ACL, audits must flag **permission drift** and verify effective permissions at endpoints.

### 45.3. Rising risk mid-session

At 14:00, MDM updates the device to **SUSPENDED** due to suspected loss. The user still holds an unexpired access token. At 14:01, the client calls the Nova API:

~~~text
Session token: cryptographically valid
Risk: HIGH or device hard deny per policy
Device state: SUSPENDED
Outcome: DENY / revoke session per policy
~~~

If the API relies solely on the cached sign-in score of 55 without seeing the new device state, that is a **risk freshness/enforcement gap**. Use cache invalidation or online policies at resource servers.

### 45.4. Post-event verification

Audits link **HRIS Mover event, IGA role delta, IdP session, risk assessments, MDM state, PDP policy version, PEP decisions, token/session revocations, and target readback**. If an API lacks logs or still ALLOWs, never report all access was blocked.

## 46. Practice scenario: CI/CD workload obtaining production tokens

**Context:** Service **`billing-sync`** build pipelines use workload federation to fetch cloud tokens. Policy initially restricts access to an approved repository, protected branch, and production environment.

### 46.1. Trust and risk signals

| Signal | Normal | Anomalous |
|---|---|---|
| **Issuer** | Accepted CI platform | Unrecognized issuer |
| **Subject** | Approved repo and branch | Fork or unauthorized branch |
| **Audience** | Correct cloud token exchange | Wrong token audience |
| **Environment** | Valid production approval | Dev job claiming prod role |
| **Role** | `BillingReader` and narrow deploy | `OrgIAMAdmin` |
| **Credential** | Federated short-lived | Newly appeared static PAT/secret |

A run from an unfamiliar branch must never be salvaged by **human MFA step-up** if the **federation subject fails hard trust policy**. Risk thresholds can alert/constrain weak signals; **signature, issuer, audience, and principal trust** are baseline authentication prerequisites.

### 46.2. When the owner becomes a Leaver

Whoever configured the pipeline leaves the company. The workload still needs to run, so IAM must **transfer service ownership**, strip the departed engineer's CI/CD access, and review shared secrets/trust. **Never delete the service just because its owner left**, yet never let the departed employee keep minting tokens via retained keys or workflow edit rights.

**Short-lived tokens protect only a single usage window**; they do not stop an uncontrolled principal from **repeatedly requesting fresh tokens**.

## 47. Risk threshold test suite

| Test | Scenario | Expected outcome |
|---|---|---|
| T01 | Score 0, valid base authorization | LOW; ALLOW if all hard controls pass |
| T02 | Score 29.999 | LOW per illustrative policy |
| T03 | Score exactly 30 | MEDIUM, not LOW |
| T04 | Score 59.999 | MEDIUM |
| T05 | Score exactly 60 | HIGH |
| T06 | Score 84.999 | HIGH |
| T07 | Score exactly 85 | CRITICAL |
| T08 | Score exactly 100 | CRITICAL |
| T09 | Score -1/101/NaN/Infinity/null | UNKNOWN/invalid; never forced LOW |
| T10 | User lacks entitlement, score 0 | `DENY_NO_PERMISSION` |
| T11 | Expired token, score 0 | 401/`invalid_token` per API contract |
| T12 | Leaver user, score 0 | Hard deny |
| T13 | `org-a` tenant requests `org-b` resource | Deny cross-tenant |
| T14 | SoD forbids self-approve, LOW score | Deny self-approval |
| T15 | MFA step-up succeeds yet role revoked | Deny post-re-evaluation |
| T16 | Device LOST while risk cache says LOW | Hard deny or fitting policy block |
| T17 | PIP timeout during sensitive export | DENY/`REQUIRE_EVIDENCE`, never `allowAll` |
| T18 | PIP timeout on low-sensitivity feature | Approved fallback applied |
| T19 | Client self-sends `Risk-Score: 0` header | Client data rejected |
| T20 | Risk score `assessedAt` stale | UNKNOWN/refresh per policy |
| T21 | Risk oscillates 59↔61 | Safe escalation; hysteresis never skips hard denies |
| T22 | Cached Permit from read API used on admin API | Rejected across mismatched actions |
| T23 | Policy version shifts mid-request | Revalidate/log consistent version |
| T24 | Mover retains old-role token | Out-of-scope action never ALLOWed |
| T25 | Guest contract expired yet score LOW | Deny access eligibility |
| T26 | CI/CD subject wrong branch | Deny trust/identity policy |
| T27 | Service principal owner Leaver | Transfer/rotate review; no auto-grant |
| T28 | Valid DPoP proof yet wrong token audience | Deny |
| T29 | LOW risk yet JIT lease expired | Deny |
| T30 | Emergency fallback during risk engine outage | Approved path only, audited |
| T31 | Batch endpoint skips PDP/PEP | Integration test catches bypass |
| T32 | Simulated risk raised LOW → CRITICAL | Revoke/restrict per action policy |
| T33 | RESTRICT returned yet API lacks restrict mode | Deny/challenge instead of `allowAll` |
| T34 | Single false SIEM alert | Do not conclude compromise without investigation |
| T35 | Unapproved/unversioned threshold edit | Blocked by deployment controls |
| T36 | Threshold rollback during outage | Audit and confirm hard denies remain active |
| T37 | Identical score across READ and EXPORT | Outcomes differ per impact policy |
| T38 | False-positive signal while user travels | Remediation/appeal without dropping authorization |
| T39 | Target lacks enforcement logs | Mark UNVERIFIED, never PASS |
| T40 | Risk policy lacks coverage for new resource | Fail-safe/explicit policy default |

**Unit-level tests** must pair with **integration tests at IdP, PDP, PEP, SaaS/resource servers, cloud IAM, and workload identities**. Use **fake clocks, test principals, test tenants, and authorized data**; never lock accounts or mutate production policies just to test a threshold.

## 48. Threshold design exercises

### Exercise A — Banding right on boundaries

Given policy:

~~~text
LOW       0 <= score < 30
MEDIUM   30 <= score < 60
HIGH     60 <= score < 85
CRITICAL 85 <= score <= 100
UNKNOWN  missing/invalid/untrusted
~~~

Classify **29.9, 30, 60, 84.99, 85, null, and 101**. Answers: **LOW, MEDIUM, HIGH, HIGH, CRITICAL, UNKNOWN, UNKNOWN**.

### Exercise B — Evaluating hard denies before scores

A user scores 15 and passes passkey authentication, yet tries exporting another tenant's data. Answer: **DENY per tenant authorization**, without waiting on risk bands.

### Exercise C — Risk service outage

A payment SaaS receives no risk scores. Reading help pages may continue per policy; creating production API keys must **DENY or await trusted evidence**. Answers depend on **action classification and approved failure modes**, never allowing an `ALLOW_ALL` fallback.

### Exercise D — Mover with old token

A user loses `AtlasAdmin` at 10:00 while their old token expires at 10:20. Risk is LOW at 10:05. Answer: **do not ALLOW AtlasAdmin**; enforce revocation/online policy or mechanisms meeting current-rights SLAs; file a finding if the API still lets it through.

## 49. Self-check questions

**Question 1. Does a risk score of 0 mean access is permitted?**

No. Authentication, base authorization, hard controls, tenant, and resource/action policies must all pass; low scores are only a supporting signal.

**Question 2. Does a risk score of 80/100 mean an 80% chance of being hacked?**

Not inherently. It can be read as probability only if the model underwent matching calibration and validation.

**Question 3. If the risk score equals exact threshold 60, which band does it enter in our example?**

**HIGH**, because MEDIUM ends strictly below 60.

**Question 4. Does successful MFA step-up grant the user new permissions?**

No. MFA raises assurance; it never replaces approvals/RBAC/ABAC/SoD.

**Question 5. If scores cannot be fetched, can we default to LOW?**

No. Route to UNKNOWN/INDETERMINATE and failure modes per risk policy.

**Question 6. Why can the same score block export while allowing routine read?**

Because resource impacts/action sensitivities and requirements differ.

**Question 7. Can hysteresis keep a Permit alive after Leaver?**

No. Hard denies and expired eligibility cannot be extended by hysteresis.

**Question 8. A workload token is unexpired yet its federation subject is wrong—how to handle?**

Deny per trust and token validation; never use a low risk score to legitimize it.

**Question 9. Must risk be re-evaluated mid-session?**

Yes, when actions rise in sensitivity, device/identity/token states shift, or policies require it; never rely solely on sign-in risk.

**Question 10. Why store `modelVersion` and `policyVersion` in audits?**

To explain applied thresholds, compare phases, and debug drift/rollbacks; omitting them leads to misjudging historical decisions under today's rules.

## 50. Risk threshold implementation checklist

| Question | Evidence/control |
|---|---|
| Distinguished risk score, band, threshold, and outcome? | Risk model contract and policy glossary |
| Defined policy owner and risk appetite? | Approval/references, resource scope |
| Hard denies separated from scores? | No permission, inactive, tenant mismatch, revoked credential |
| Thresholds cover exact 0–100 cleanly? | Boundary unit tests, zero gaps/overlaps |
| Handled NaN/Infinity/null/out-of-range? | UNKNOWN/INDETERMINATE outcome |
| Separated user/session/device/workload/transaction scopes? | Feature contracts and correlation |
| Signals carry provenance/source authority? | Issuer, MDM/PIP, `assessedAt`, version |
| Freshness thresholds defined for sensitive resources? | Cache/PIP TTLs and tests |
| Action/resource sensitivity differentiated? | Resource catalog and impact matrix |
| Backend/PEP authorization enforced? | Object/action/tenant tests |
| MFA step-up has fitting assurance/freshness? | IdP verification, `auth_time`, policy |
| Successful step-up re-evaluates base permissions? | Re-evaluation, loop guards |
| Cached ALLOW invalidated on revocation? | Security epochs/invalidation/rechecks |
| UNKNOWN risk handled safely? | Per-action fail-safes and approved fallbacks |
| JIT/PAM/SoD in place for special privileges? | Approvals, leases, target audits |
| Emergency handling defined for risk service outages? | Scoped/expiring playbooks and post-reviews |
| Workload-specific trust rules present? | Issuer/subject/audience/role/owner |
| Device posture/lost-state integrated? | Registry/MDM/PKI evidence |
| Joiner before `startAt` Denied despite LOW risk? | HRIS `effectiveAt` + negative tests |
| Mover old roles Denied despite unexpired tokens? | Target authorization/readback |
| Leaver blocked within SLA before token `exp`? | Revocation/epoch/introspection and target Deny |
| Guests/contractors track sponsor/`endAt`? | Contract authority and access cutoffs |
| Approvals and expiring exceptions controlled? | Independent owners, expiries, audits |
| Policies/models versioned? | Signed/diffed changes, rollback plans |
| Shadow/canary and impact measurement active? | Risk, FP/FN, availability reports |
| Drift and signal outages monitored? | Monitoring, model performance, source gaps |
| Privacy/fairness safeguards applied? | Minimized features, redaction, impact checks |
| Audits record decisions and PEP outcomes? | EventId, policyVersion, source/time/operation |
| Authorized negative tests run on real APIs? | Enforcement evidence within test scope |
| Marked UNVERIFIED when target evidence lacks? | Never mark PASS when unknown |

## 51. Summary

**Risk thresholds** translate **verified risk evaluations** into control actions such as **conditional ALLOW, STEP_UP, RESTRICT, DENY, or REVIEW**. They must rely on **trustworthy signal sources, clearly defined score/band semantics, exact boundaries, data freshness, resource/action sensitivity, and versioned policies**. Risk scores are merely one input; **they never override base permissions, tenant boundaries, hard denies, SoD, or revoked credentials**.

In **Joiner–Mover–Leaver** lifecycle management, **HRIS/sponsorship sources** establish employment basis and duration; **IAM/IGA** manages expected entitlements and approvals; **IdP/SSO/MFA** supplies authentication assurance; **SCIM** syncs users/groups; **OAuth/OIDC and credential lifecycles** govern tokens/grants; and **RBAC/ABAC/PBAC, PDP/PEP, and resource servers** must enforce rights at every resource. **Non-human identities, devices, privileged/PAM, and emergency paths** demand distinct signals, thresholds, trust, and evidence.

A high-quality implementation **treats UNKNOWN differently from LOW, re-evaluates on context shifts, protects caches from stale Permits, calibrates thresholds with data, manages false positives/fairness/privacy, versions and audits decisions, and verifies access is genuinely denied at target systems**. The objective is **reducing unauthorized access risks without mistaking a low risk score for perpetual rights**, thereby curbing excess privilege and **residual access**.
