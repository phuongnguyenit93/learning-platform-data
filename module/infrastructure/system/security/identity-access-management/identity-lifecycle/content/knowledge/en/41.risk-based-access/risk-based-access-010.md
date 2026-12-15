# Risk Decision Evaluation in IAM Identity Lifecycle Management

## 1. What is risk decision evaluation?

**Risk decision evaluation** is the process of verifying whether a **risk-based access** system renders **accurate, well-grounded, consistently enforced decisions that deliver sound security outcomes** for access requests.

In an **Identity and Access Management (IAM)** system, decisions may include:

- **ALLOW:** permit after satisfying authentication and authorization conditions.
- **STEP_UP:** require stronger authentication proof, such as phishing-resistant MFA.
- **CHALLENGE/VERIFY:** demand additional verification of device state or context.
- **LIMIT:** grant a narrower scope, read-only mode, or shorter session duration.
- **REQUIRE_APPROVAL:** mandate sign-off from an authorized approver per policy.
- **JIT/PAM:** activate privileges strictly within an authorized time window.
- **DENY:** refuse when exceeding acceptable risk or violating mandatory rules.
- **SUSPEND/QUARANTINE:** temporarily isolate an identity, device, or workload upon severe indicators.
- **MONITOR:** allow with heightened monitoring when permitted by policy.

Evaluating risk decisions does not stop at asking **"what is the risk score?"**, but must ask:

1. Are the risk signals **trustworthy, fresh enough, and relevant** to the request?
2. Did the policy **pick the right action** for the protection objective?
3. Does the decision respect **RBAC/ABAC/PBAC, SoD, tenants, roles, and the Joiner–Mover–Leaver (JML) lifecycle**?
4. Does the **Policy Enforcement Point (PEP)** at IdP/API/PAM actually enforce the action?
5. Does the decision reduce risk, or does it generate excessive false positives, disruptions, and residual access paths?
6. Is there **audit evidence** to investigate, measure, and tune?

**Central principle:** a risk score is not a permission; an `ALLOW` decision at the risk evaluation step also **never replaces business authorization** at APIs, DBs, or target systems.

## 2. Distinguishing signal, score, risk decision, and effective access

| Layer | Question | Example | Common mistake |
|---|---|---|---|
| **Risk signal** | What indicator was observed? | Unmanaged device, new IP | Treating a lone signal as certain proof of intrusion |
| **Risk feature** | How is the signal normalized? | `device_trust=unknown` | Losing provenance, freshness, and confidence |
| **Risk score/level** | What is the estimated risk level? | `HIGH` or 82/100 | Treating 82 as an 82% probability of hack |
| **Policy evaluation** | Which rule applies? | High risk + admin action → STEP_UP | Ignoring SoD and entitlements |
| **Risk decision** | How should the request be handled? | STEP_UP, DENY, LIMIT | Equating step-up with ALLOW |
| **Enforcement** | What did the system actually do? | IdP prompts passkey then proceeds | Logging only "request accepted" |
| **Business authorization** | What resource rights does the subject hold? | `report:read` tenant A | Granting access just because MFA passed |
| **Observed outcome** | What happened after the decision? | API 403, session revoked, incident | Failing to reconcile effective access |

### 2.1. Two-layer decision example

Linh signs in from a new device and requests exporting a Finance report:

- **Risk engine:** moderate risk → STEP_UP.
- **IdP:** additional verification succeeds.
- **RBAC:** Linh holds `finance_reader`, lacking `finance_exporter`.
- **API:** DENYs the `report:export` action.

That is the **system working correctly**, not a bug where Linh passed MFA yet got blocked from exporting data.

## 3. Goals of risk decision evaluation

An evaluation program balances multiple objectives simultaneously:

| Goal | Meaning |
|---|---|
| **Security effectiveness** | Reduce unauthorized access and expected loss |
| **Decision correctness** | Choose actions aligned with policy, risk, and entitlements |
| **Coverage** | Every protected access path goes through decisions |
| **Timeliness** | Detect and respond before rights are abused |
| **Consistency** | Consistent outcomes across apps, tenants, and environments |
| **Explainability** | Reason codes, policy/signal provenance, and versions |
| **User experience** | Avoid needless challenges/denies |
| **Availability** | Prevent outages from faulty signals or unreachable dependencies |
| **Fairness** | Avoid unfounded disparate impacts across user/device cohorts |
| **Auditability** | Accurately reconstruct decisions and verify enforcement |
| **Governance** | Owners, approvals, overrides, change controls, and periodic checks |

### 3.1. There is no "block more = safer" rule

An engine always returning `DENY` cuts accepted requests yet makes services **unusable**. Measure quality by **ability to separate legitimate from dangerous activity**, effectiveness of mitigations, and cost of errors.

## 4. Elements constituting a risk decision

A complete decision typically inspects:

1. **Subject:** human identity/user, account, or workload principal.
2. **Lifecycle:** ACTIVE, PREJOINER, MOVER, LEAVER, SUSPENDED, RETIRED.
3. **Authentication:** IdP issuer, MFA/assurance, session age.
4. **Device/workload:** device trust, attestation, endpoint management.
5. **Network/context:** access origin, IP signal quality, and estimated location.
6. **Behavior:** velocity, anomalous access patterns, trusted events.
7. **Resource:** API, dataset, application, privileged endpoint.
8. **Action:** READ, EXPORT, WRITE, GRANT, DELETE, ISSUE_CREDENTIAL.
9. **Entitlement:** role, group, permission, grant source, and scope.
10. **Data sensitivity:** classification, tenant, business criticality.
11. **Policy:** risk tolerance, hard constraints, SoD, approval rules.
12. **Time:** permission validity, freshness, session TTL, and JML effective dates.
13. **Threat state:** confirmed compromise, verified alerts, token replay.
14. **Compensating controls:** step-up, JIT, read-only, session restrictions.
15. **Auditability:** whether explainability and enforcement readback are possible.

**Risk evaluation must bind to a specific action on a specific resource**. The risk of `view_public_dashboard` differs from `change_iam_policy` even for the exact same user and device.

## 5. Reference architecture for risk-based access

```mermaid
flowchart TD
    REQ["User / workload access request"] --> PEP["PEP: IdP, gateway, API or PAM"]
    PEP --> PDP["PDP: policy + risk decision"]
    PDP --> SIGNAL["Risk signals / device / behavior / threat"]
    PDP --> IAM["IAM / IGA: lifecycle, roles, entitlements"]
    HR["HRIS / VMS: Joiner-Mover-Leaver"] --> IAM
    IDP["IdP / SSO / MFA session"] --> PDP
    RES["Resource metadata: tenant, classification"] --> PDP
    POLICY["Versioned RBAC / ABAC / PBAC / SoD"] --> PDP
    PDP --> ACT{"Decision"}
    ACT -->|"ALLOW / LIMIT"| API["Target API / SaaS / DB"]
    ACT -->|"STEP_UP"| MFA["Step-up MFA / reauthentication"]
    ACT -->|"DENY / QUARANTINE"| STOP["Reject / containment"]
    ACT -->|"REVIEW / JIT"| REVIEW["Approver / PAM workflow"]
    MFA --> PEP
    REVIEW --> PEP
    API --> OBS["Enforcement readback / outcome"]
    STOP --> OBS
    PDP --> AUD["Decision audit / evidence"]
    OBS --> AUD
    AUD --> MET["Metrics / investigation / calibration"]
    MET --> POLICY
```

This is a logical architecture: IdP, risk engine, PDP, PEP, or PAM may live inside one product. Clearly separate **signal sources**, **policy evaluation**, **enforcement**, and **outcome observation**.

### 5.1. The risk engine must not allow bypassing the PEP

If the PDP returns `DENY` yet a legacy API bypassing the gateway still accepts access tokens, the decision is ineffective. Evaluations must test **real access paths**, not just engine dashboard outputs.

## 6. Evaluation flow for an access request

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / workload
    participant P as PEP / IdP / API
    participant R as Risk + Policy Engine
    participant S as Signal / IAM sources
    participant T as Target resource
    participant A as Audit / Reconciliation
    C->>P: Request action on resource
    P->>R: Evaluate subject, action, resource, context
    R->>S: Fetch current risk + lifecycle + entitlements
    S-->>R: Versioned data with freshness/provenance
    R->>R: Hard rules + risk score + action policy
    R-->>P: Decision + reason + obligations + TTL
    alt STEP_UP
        P->>C: Challenge with approved authentication
        C-->>P: Proof of step-up
        P->>R: Re-evaluate current context
        R-->>P: Current final decision
    else DENY
        P-->>C: Access denied
    end
    opt Final decision permits requested scope
        P->>T: Call with validated identity/context
        T->>T: Authorize resource-level action
        T-->>P: Allowed result or 403
    end
    P->>A: Enforcement outcome and correlation
    R->>A: Risk/policy decision evidence
```

### 6.1. Step-up is not an "unconditional allow" branch

After passkey/MFA succeeds, policy must **re-evaluate session, resource, and entitlements**. If the identity was disabled or roles were revoked during the challenge, grant no access.

## 7. Risk signals: selecting proper sources and context

| Signal group | Examples | Caution needed |
|---|---|---|
| Authentication | MFA failures, password spraying, suspicious logins | Repeated mistakes can stem from UX issues |
| Device | Managed/unmanaged, compliance, attestation | Device status lags |
| Network | Tor/proxy risk, ASN, unfamiliar IP | Corporate VPNs or shared IPs add noise |
| Location | Unusual geographic jump | GeoIP is typically an estimate, not GPS |
| Behavior | Export/download spikes, anomalous patterns | Must compare against job characteristics |
| Threat intel | Known malicious sources, compromise indicators | IOCs have false positives and expiries |
| User/HR context | Leaver, Mover, contractor expiry | Must use authoritative sources and effective dates |
| Session/token | Token replay, session age, impossible token use | Ensure accurate correlation and clocks |
| Resource | Data classification, sensitive roles | Missing metadata can underestimate risk |
| Administrative action | IAM role edits, OAuth client secret creation | May need step-up/approval despite low login risk |

### 7.1. Never treat GeoIP as "proof the employee is in Country X"

IPs route through VPNs, cloud egress, ISP NATs, or proxies. Use it as a **confidence-weighted risk signal**, not sole grounds for grave conclusions lacking explicit policy.

### 7.2. Risk sources themselves must be auditable

Record `signal_source`, `observed_at`, `collected_at`, `expires_at` or freshness window, confidence, and version. Never trust `device_trust=high` or `is_admin=false` self-declared via unauthenticated HTTP.

## 8. Data quality: missing and stale data

Input signals are rarely perfect:

- HRIS has not sent the latest Mover.
- IdP caches old roles.
- Device has not checked in with EDR.
- Behavioral models lack Joiner baselines.
- Risk intelligence feeds fail or expire.
- SaaS local roles are out of sync with IAM.
- Multiple accounts mis-map to one identity.

### 8.1. Separating "LOW" from "UNKNOWN"

`UNKNOWN` means **insufficient evidence**, not low risk. For example:

```text
device.trust = UNKNOWN
device_signal_age = 48h
resource.sensitivity = HIGH
requested_action = EXPORT
```

Never map `UNKNOWN → TRUSTED` to avoid friction. Appropriate actions are **CHALLENGE, LIMIT, RECHECK, or DENY** per risk level and policy.

### 8.2. Data properties to inspect

| Criterion | Question |
|---|---|
| Completeness | Is all critical information present to decide? |
| Freshness | Is the signal still inside its permitted time window? |
| Provenance | Which source emitted it, and is it authenticated? |
| Integrity | Could callers alter or swap it? |
| Consistency | Do HRIS/IdP/IAM/SaaS contradict each other? |
| Semantic validity | Do values/ranges match definitions? |
| Correlation | Does the signal truly belong to this identity/device/session? |
| Tenant isolation | Are tenant B signals prevented from deciding tenant A? |

## 9. Risk scores: reading and interpreting properly

Risk scores may be **LOW/MEDIUM/HIGH tiers**, 0–100 integers, calibrated probabilities, or model outputs with defined meanings.

**Never assume a score of 80/100 equals an 80% probability of compromise.** Semantics must be documented in the risk provider's contract.

### 9.1. Illustrative weighted model

```text
risk_score =
    0.30 * identity_anomaly
  + 0.25 * device_risk
  + 0.20 * behavior_anomaly
  + 0.15 * network_risk
  + 0.10 * resource_exposure_context
```

Each feature in this hypothetical example is normalized to `[0,100]`. Coefficients **illustrate how signals combine**, not standard thresholds/algorithms. Real deployments must evaluate signal correlation, missingness, calibration, and error costs.

### 9.2. Never let scores replace hard constraints

If `identity.lifecycle_status=TERMINATED`, a low score **must not grant access**. Mandatory constraints like Leaver, SoD denies, tenant mismatches, or resource policies **take precedence** over scores.

## 10. Risk levels and decision policies

An illustrative matrix:

| Risk level | Routine resource | Sensitive data | Privileged admin |
|---|---|---|---|
| **LOW** | ALLOW if entitled | ALLOW or STEP_UP per policy | STEP_UP/JIT/approval if needed |
| **MEDIUM** | STEP_UP or LIMITED | STEP_UP + restricted scope | REQUIRE_APPROVAL/JIT or DENY |
| **HIGH** | DENY, VERIFY, or session restriction | DENY/QUARANTINE | DENY and investigate |
| **UNKNOWN** | Risk-aware fallback | CHALLENGE/LIMIT | Never auto fail-open |
| **CONFIRMED COMPROMISE** | Block/revoke per incident policy | Block/revoke | Immediate block/containment |

**This matrix is only an example**, not a universal threshold table. Final decisions must factor **confidence, action, data, operational conditions, and specific policies**.

### 10.1. Explicit "deny overrides" rules

For mandatory prohibitions like terminated principals, missing permissions, or cross-tenant calls, engines must never yield `ALLOW` simply because risk score is low or MFA passed.

### 10.2. Risk actions need uniform semantics

`LIMIT` should specify **which scope is restricted**, `STEP_UP` specifies required authentication assurance, and `REVIEW` specifies **authority, deadline, and expiration action**. Decisions lacking obligations risk inconsistent PEP interpretations.

## 11. Evaluating thresholds and costs of errors

Thresholds partition risk scores into actions. Choosing thresholds requires weighing:

- **False negatives:** genuinely dangerous activity allowed through.
- **False positives:** legitimate activity blocked or overly challenged.
- **Friction:** task completion delays and step-up abandonment rates.
- **Business impact:** blocked admin access vs viewing internal docs.
- **Attack adaptation:** adversaries shifting behavior to dodge signals.
- **Capacity:** alert/manual-approval volume operations can handle.

### 11.1. Illustrative thresholds

```text
score < 30  -> LOW
30..69      -> MEDIUM
>= 70       -> HIGH
```

**Do not use directly in production**: calibration and testing on evaluated data are required. These numbers are not standard recommendations.

### 11.2. Error costs vary by action

Mistakenly allowing `finance:export_all` is far graver than allowing `view_public_help`. Set thresholds by **resource/action risk tier**, not one global cutoff for every API.

## 12. Risk layers: identity, session, transaction, and resource

| Layer | Assessed object | Example |
|---|---|---|
| **Identity risk** | Is the user/workload hijacked or ineligible? | Leaver, compromised service identity |
| **Sign-in risk** | Is this authentication event anomalous? | Untrusted network, suspicious auth |
| **Session risk** | Is the current session still trustworthy? | Token replay, MFA age |
| **Transaction risk** | Is this specific operation high-risk? | Bulk export, role grant |
| **Resource risk** | How sensitive is the data/app? | Payroll, secrets, admin policies |
| **Relationship risk** | Does the relationship permit the task? | Expired contractor contract |
| **Workload risk** | How trusted are CI job/node/certificates? | Untrusted pipeline environment |

### 12.1. Do not substitute sign-in risk for transaction authorization

A user logging in safely in the morning does not imply afternoon permission to **export all customer data**. High-sensitivity actions may require **action-time step-up or approval**.

### 12.2. Separate risk severity from entitlements

"Linh is an admin" does not make logins suspicious, yet **high-impact admin actions** warrant stricter response policies even without clear compromise signals.

## 13. How RBAC, ABAC, and PBAC participate

- **RBAC** specifies which roles grant which permissions.
- **ABAC** evaluates subject, action, resource, environment, and conditions.
- **PBAC** governs decision policies and obligations.
- **Risk engines** supply features or intermediate risk determinations.
- **PEPs** must enforce outcomes on actual access paths.

### 13.1. Conceptual decision expression

```text
PERMIT =
  subject.active
  AND subject.has_required_entitlement
  AND resource.tenant == subject.allowed_tenant
  AND NOT sod_conflict
  AND risk_obligation_satisfied
  AND policy_constraints_satisfied

DENY otherwise (or return a non-permit action like STEP_UP)
```

This is not a standard formula for every PDP; it merely illustrates **risk as an added condition, not a replacement for permissions**.

### 13.2. Risk scores do not grant roles

A "high trust" login does not mint `cloud_admin`. Lacking the role, even a passed challenge must be denied on unauthorized operations.

### 13.3. Policy precedence requires testing

If one policy returns ALLOW while a hard-deny rule spots a Leaver, clear precedence must ensure **hard deny wins**, preventing flawed rule combination.

## 14. Adaptive MFA and step-up: evaluating effectiveness

**Adaptive MFA** demands higher authentication assurance as context or risk rises.

Example:

1. User logs in using a method suitable for routine access.
2. Accessing `payroll:export`, PDP returns `STEP_UP`.
3. IdP/app issues a challenge via a phishing-resistant mechanism per policy.
4. Upon success, the engine **re-evaluates** entitlements, session, and risk.
5. API permits the action only if permissions and conditions remain valid.

### 14.1. Metrics to watch

- Challenge completion rate.
- Challenge abandonment rate.
- Repeated challenges per session/user.
- Distribution of authentication methods used.
- Detection rate on verified risky sessions.
- Time to complete actions.
- Helpdesk/account lockout rate caused by challenges.
- Rate of unauthorized access slipping through post-step-up.

### 14.2. Do not assume MFA solves every risk

Attackers hijacking an **already-open session**, running phishing proxies, or manipulating apps can still cause damage. Combine token binding/session monitoring, authorization, and incident containment where supported.

## 15. Dynamic risk and continuous access evaluation

Risk is not evaluated once at login. Signals shift while sessions live:

- Token replay or session hijacking detected.
- Device compliance flips from trusted to compromised.
- Identity transitions to Leaver.
- Admin permissions stripped via recertification.
- Security incident flags credential exposure.
- Resource classification rises in sensitivity.

### 15.1. Required capabilities

- Event-driven and sensitive-action-time re-evaluation.
- Appropriate session/token TTLs.
- Event propagation to PEPs/resource servers where supported.
- Ability to revoke refresh grants, access tokens, or sessions per design.
- API enforcement/target readback.
- Auditing `ALLOW → STEP_UP → DENY` transitions.

### 15.2. Never promise instant revocation of every JWT

A resource server verifying JWTs locally keeps trusting tokens until TTL expiration lacking introspection, denylists, session versions, or dynamic policy checks. Evaluating risk decisions must measure **true effective latency**, not merely logging `risk=high`.

## 16. JML Joiner: risks of new identities

Newcomers **lack behavioral history**, devices may remain unenrolled, and accounts can be pre-provisioned ahead of start dates.

### 16.1. What to check

1. HRIS/VMS/authoritative sources confirm Joiner and effective date.
2. Identity proofing and account creation bind to the right person.
3. Baseline roles match job and organization.
4. Devices are enrolled and trust levels verified.
5. IdP/MFA enrollment finishes per policy.
6. Missing behavior baselines never default to "high-risk attacker."
7. No production permissions before effective dates if prohibited by policy.
8. Safe bootstrap/assisted authentication workflows exist.

### 16.2. Fair decision evaluation

History-less Joiners should not face indefinite blocks; use **trusted onboarding flows, temporary limited permissions, and assisted verification** with clear auditing.

## 17. JML Mover: evaluating risk during role transitions

**Movers** switch departments, projects, managers, or contract types. Risk decisions must reflect **old and new** permission changes.

Example:

```text
Before: SALES / sales_export
After:  FINANCE / finance_read
Risk:
  sales_export still assigned after effective Mover date

Expected:
  Revoke old access or restrict to separately approved overlap.
  Grant new rights only after current approval/policy checks.
```

### 17.1. Risks of excess permissions

- Old roles remain due to nested IdP groups.
- App local grants unremoved via SCIM.
- Direct entitlements outside RBAC groups.
- Old tokens/sessions retaining old scopes.
- PAM eligible roles persisting after duty changes.

Risk engines can escalate review priority, yet remediation must **remove effective target permissions**.

### 17.2. Multiple valid assignments

Users may work across two projects simultaneously. Evaluations must not treat old-group rights as unauthorized if **a separate valid grant source remains active**. Attribute permissions by relationship/assignment.

## 18. JML Leaver: hard constraints and risk responses

**Leaver** can trigger mandatory prohibitions independent of scores.

Example:

```text
if authoritative_relationship_status == TERMINATED
   and no other valid relationship grants this access:
    deny_new_access()
    revoke_refresh_grants()
    start_target_deprovisioning()
    verify_access_removed()
```

### 18.1. Do not wait for high scores to revoke

Once HRIS confirms a relationship ended, IAM must enforce rules per effective timestamp and authority, **never waiting for suspicious login behavior**.

### 18.2. Residual access paths

- IdP account disabled yet SaaS local session stays alive.
- SCIM disables User yet app direct grants stay unremoved.
- Refresh token revoked yet access JWT stays unexpired.
- SSH keys, PATs, API keys, or local passwords stay valid.
- Privileged PAM sessions remain open.
- Service account owner is Leaver while the workload remains valid under a new owner.

### 18.3. Scope must be explicit

When one contract ends while the person retains another valid assignment, revoke permissions tied to the ended contract while evaluating separately justified permissions per policy.

## 19. Risk-based access for service/workload identities

**Non-human identities** (NHIs) lack interactive human MFA. Fitting risk signals include:

- Workload attestation/issuer trust.
- Cloud managed identity or Kubernetes ServiceAccount bindings.
- Certificate/key versions, expiries, revocations.
- CI/CD repository, workflow, environment, and branch trust.
- Network segments and API audiences.
- Scope drift between deployments and service catalogs.
- Secret exposure or token replay.
- Ownerless or decommissioned accounts.
- Unusual API call rates/destinations.

### 19.1. Do not apply "ask user for OTP" to bots

Instead of interactive `STEP_UP MFA`, workload policies can:

- **REJECT** token assertions with wrong issuer/subject/audience.
- **REQUIRE_ATTESTATION** or credential rotation.
- **LIMIT** API scopes and tenants.
- **QUARANTINE** compromised workloads.
- **REQUIRE_APPROVAL/JIT** for privileged automation.
- **SHORT_LEASE** database/cloud credentials.
- **REVOKE** credentials at issuers and verify targets.

### 19.2. Owner Mover/Leaver differs from service retirement

Engineer An leaving a team does not mean `svc-report-sync` should halt if the workload still serves a purpose. IAM revokes An's access, transfers ownership, and reviews secrets An could access; service risk decisions rely on **actual workload state and trust**.

## 20. Risk in access requests and approvals

An access request may hold valid approvals yet still carry high risk because:

- Roles contain sensitive permissions.
- Data classifications shifted.
- Requester and approver collide under SoD.
- Requests span across tenants or projects.
- Approvals are stale against current policy.
- Roles are granted to Leavers or suspended accounts.
- Requested scopes exceed business purpose.
- JIT windows are unusually long.

### 20.1. Risk does not replace authorized approvers

Engines can demand extra approvals or shrink scopes, yet never turn an unauthorized reviewer into valid authority. Approval evidence must log **approver, authority, request snapshot, policy version, decision, TTL**.

### 20.2. Evaluate risk both before and after approval

Right before connectors provision roles, **recheck lifecycle, current entitlements, policy, and request version**. Yesterday's valid approval cannot justify provisioning after today's Leaver.

## 21. Risk and PAM/Privileged Access

For `cloud_admin`, `iam_policy_update`, `vault_root`, or `production_db_write`, risk decisions may require:

1. Privileged role **eligible** yet inactive by default.
2. Just-in-Time activation with justification and TTL.
3. Phishing-resistant MFA/step-up.
4. Independent SoD-compliant approval.
5. Privileged Access Management (PAM) session controls.
6. Recording/auditing per policy.
7. Continuous monitoring during privileged sessions.
8. Revocation/review upon rising risk or incidents.
9. Role/session/credential readback post-completion.

### 21.1. Never rely solely on sign-in scores

An admin signing in from a trusted device can still execute high-blast-radius operations. **Transaction risk** and granted permissions must drive proportionate controls.

### 21.2. Break-glass

Emergency access may follow routes distinct from routine approvals to avoid widespread outages; require **clear policies, bounds, alerts, audits, and independent post-reviews**. Never treat emergency flows as skipping all risk evaluation.

## 22. IdP, SSO, OAuth, and the token lifecycle

Risk-based decisions in IAM span:

- **IdP sign-in:** authentication-time risk.
- **SSO sessions:** users spanning multiple apps via one session.
- **OAuth access tokens:** carrying permissions/scopes, expiry, and audience.
- **Refresh tokens:** minting new tokens while grants stay valid.
- **Resource APIs:** checking authorization and current state per design.
- **SaaS local sessions:** potentially surviving outside IdP sessions.

### 22.1. Revoke at the right layer

| Event | What to do | Not automatically guaranteed |
|---|---|---|
| Sign-in risk HIGH | Deny/step-up or restrict session | Erasing all previously issued tokens |
| Account disabled | Block refresh/issuance per AS policy | All SaaS sessions dying immediately |
| Refresh grant revoked | Stop minting new access tokens under grant | Old JWT access tokens immediately blocked by APIs |
| API token expired | API rejects token post-expiry | Browser IdP session having ended |
| Resource role revoked | PEP/API strips permissions | Cached token claims updating immediately |
| Device compromised | Quarantine/revoke device-bound grants | All unrelated bot credentials revoked |

### 22.2. Risk decisions cannot rest on unvalidated tokens

Even a cryptographically valid JWT can mismatch **issuer, audience, expiry, tenant, or scope**. Resource servers must validate token contracts alongside resource-level policies.

## 23. SCIM, directories, and post-risk-decision reconciliation

A risk engine may output `DISABLE_ACCOUNT` or `REVOKE_ROLE` via workflow; **SCIM/Directory/Target APIs** actually apply the change.

### 23.1. Logical flow

```text
Risk decision: subject compromised
  -> IAM desired state: SUSPENDED
  -> IdP session/token revocation where supported
  -> SCIM PATCH/DELETE or target disable
  -> Role/group direct grant cleanup
  -> Target readback
  -> Effective access validation
  -> Audit VERIFIED or UNVERIFIED
```

### 23.2. Never equate SCIM success with access revoked

Targets may still hold **local roles, API keys, live sessions, or shadow accounts**. Evaluating risk decision quality must inspect **remediation coverage** across independent access paths.

### 23.3. Account reconciliation catches false confidence

If the PDP says DENY while the account gets suspended only in IAM and stays active in SaaS, that is an **enforcement failure**, not necessarily a risk model bug. Separate **bad predictions** from **broken decision execution**.

## 24. Pre-deployment evaluation: policy correctness

**Ex-ante evaluation** checks policies/risk models before broad enforcement.

Steps:

1. Define protection goals and threat scenarios.
2. Classify actions/resources by sensitivity.
3. List hard constraints: Leaver, tenant mismatch, SoD, denylisted principals.
4. Inspect sources, schemas, freshness, and tenant isolation.
5. Author policy decision tables with explicit outcomes.
6. Build positive/negative test fixtures.
7. Verify score-independent authorization invariants.
8. Simulate impact across legitimate traffic.
9. Project false positives, challenge burdens, and support capacity.
10. Review changes across security/IAM/app owners per SoD.
11. Roll out in shadow mode or canary.
12. Define controlled, audited rollback/kill-switches.

### 24.1. Invariants immune to thresholds

```text
INVARIANT-1: Leaver without valid assignment -> never grant.
INVARIANT-2: Missing permission -> never grant requested action.
INVARIANT-3: Cross-tenant access -> deny unless explicitly authorized.
INVARIANT-4: Invalid token issuer/audience -> deny.
INVARIANT-5: SoD violation -> enforce approved deny/exception process.
INVARIANT-6: Challenge success != privilege escalation.
```

## 25. Post-deployment evaluation: outcome evaluation

**Ex-post evaluation** examines how decisions performed in practice.

| Question | Observation source |
|---|---|
| What did the PDP return? | Decision logs |
| Did the PEP enforce the right action? | Gateway/IdP/PAM enforcement logs |
| Did the user finish the challenge? | MFA/authentication events |
| Did the API permit only the right resource? | Authorization logs/readbacks |
| Were security incidents confirmed? | Incident outcomes/threat investigations |
| Were legitimate users disrupted? | Support tickets, business operations |
| Which permissions were revoked? | IGA/SCIM/PAM/target reconciliation |
| Time lag from risk HIGH to containment? | Correlated timestamps |
| Unintended disparities across user cohorts? | Privacy-preserving aggregate metrics |
| Which policy version caused shifts? | Versioned decision evidence |

### 25.1. Do not use "user logged in successfully" as safe ground truth

Attackers can log in successfully. Conversely, legitimate users fail if devices are unenrolled. Ground truth requires **verified investigations**, reliable labels, and awareness of missing data.

## 26. Confusion matrix for risk decisions

To evaluate detection, define the **positive class** (e.g., "genuinely risky session") and measurement window.

| | Actually risky | Actually legitimate |
|---|---:|---:|
| **Flagged high risk / block** | True Positive (TP) | False Positive (FP) |
| **Not flagged** | False Negative (FN) | True Negative (TN) |

Common metrics:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\quad
\mathrm{FNR}=\frac{FN}{FN+TP}
\]

### 26.1. Hypothetical example

Suppose a **reliably labeled** set has:

- TP = 80
- FP = 20
- FN = 40
- TN = 860

Yielding precision = 80%, recall ≈ 66.7%, FPR ≈ 2.27%, FNR ≈ 33.3%.

**This is illustrative data only**, not performance of any specific IAM product.

### 26.2. Biases to avoid

- Investigating only blocked cases, leaving **FNs undetected**.
- Incident labels arriving late or missing.
- Treating challenge success as "harmless" even though attackers can pass challenges.
- Thresholds shifting while evaluation sets stay inconsistent.
- Reporting accuracy alone when the positive class is very rare.

## 27. Base rate, precision–recall, and investigation cost

When attacks are rare, even low-FPR models generate many false alerts.

### 27.1. Thought experiment

Across 100,000 access attempts, if only 100 are risky and a model flags 1% of legitimate traffic, false positives far outnumber true positives. Therefore compute:

- Precision at exact thresholds.
- Recall on verified high-risk cases.
- Alert volume per shift.
- SOC/helpdesk review capacity.
- Disruption cost of misblocking legitimate users.
- FN cost/impact on sensitive resources.

### 27.2. Never pick policies from a single KPI

High-precision/low-recall models miss real incidents. High-recall models challenging everyone ruin productivity and trust. Optimize **Pareto trade-offs** per action/risk tier.

## 28. Calibration: do scores match incident probability?

**Calibration** applies probabilistically only if scores **are defined as probabilities or have a calibrated mapping**.

For example, a model predicts `risk probability = 0.8` across sessions. If among **reliably observed and labeled** sessions in that group, actual incident rates diverge sharply from 80%, the model is uncalibrated.

### 28.1. Evaluation tools

- Reliability diagrams/calibration curves.
- Expected Calibration Error (ECE), noting binning limits.
- Brier score or log loss for probabilities.
- Precision–Recall curves across thresholds.
- Stability over time, apps, tenants, actions, and risk tiers.

### 28.2. What if scores are only ordinal?

A 0–100 score from weighted rules may simply rank order. Never **measure probability calibration** without defined conversions; evaluate **ranking quality, threshold outcomes, and stability** instead.

### 28.3. Score drift after data changes

Swapping EDR vendors, IdP risk APIs, or network architectures can shift feature and score distributions without real threat changes. Maintain baselines and change management.

## 29. Human review and decision quality

Risk-based access may require **manual review** for sensitive operations or conflicting data.

### 29.1. What must reviewers see?

- Subject and relationship status.
- Exact resource/action/tenant.
- Risk level and **reason codes**, not just a bare number.
- Key signals and freshness.
- Current rights, grant sources, and SoD findings.
- Request/approval context.
- Options for ALLOW/LIMIT/STEP_UP/DENY/ESCALATE.
- Decision deadline and exception process.
- Links to audit evidence without exposing raw secrets.

### 29.2. Guarding against rubber-stamping

If reviewers approve every HIGH-risk case in seconds, run quality audits. Still, **speed alone does not prove negligence**; inspect case complexity, auto-suggested evidence, and independent sampling.

### 29.3. Never allow arbitrary overrides

Manual overrides require **authority, rationale, scope, TTL, compensating controls, second reviews where needed, and auditing**. Never use overrides to defeat Leaver/cross-tenant hard-denies outside specific policies approved by designated authority.

## 30. Explainability: explaining decisions for auditing

A risk decision must clarify **why** STEP_UP/DENY occurred without leaking logic easily exploited by attackers.

### 30.1. Example reason codes

```text
RISK_DEVICE_UNTRUSTED
RISK_SIGNIN_ANOMALY
RISK_TOKEN_REPLAY
RISK_THREAT_SIGNAL_CONFIRMED
RISK_SOURCE_UNAVAILABLE
POLICY_LEAVER_DENY
POLICY_TENANT_SCOPE_MISMATCH
POLICY_SOD_CONFLICT
POLICY_PRIVILEGED_STEP_UP_REQUIRED
POLICY_RESOURCE_HIGH_SENSITIVITY
```

### 30.2. Separating user-facing vs audit messages

- **User-facing:** "Additional verification required" or "Insufficient permissions for this operation."
- **Security/auditor:** reason codes, policy versions, signal sources, and valid context.
- **Restricted evidence:** sensitive technical causes for investigations.

Never send full thresholds, secret threat indicators, or engine bypass clues to untrusted clients.

### 30.3. Explainability does not guarantee fairness/correctness

A decision with complete reason codes can still be wrong if features are flawed or policy is unfair. Outcome testing and governance remain essential.

## 31. Fairness, accessibility, and privacy

Risk signals can disproportionately affect remote workers, international travelers, assistive-tech users, or groups on unstable networks.

### 31.1. Checks to perform

- Challenge/deny disparities across user groups by **technical access conditions** and valid risks.
- Impacts of shared VPNs/networks or unenrolled corporate devices.
- Cases where users cannot use a specific MFA factor.
- Newcomers flagged due to sparse activity.
- Unwanted correlations between features and sensitive attributes.
- Availability of **safe alternative verification paths** per policy and accessibility.

### 31.2. Privacy-by-design

- Collect signals strictly for explicit security purposes.
- Avoid storing exact coordinates, full activity logs, or excess PII.
- Pseudonymize/aggregate for evaluations where fitting.
- Control read access to features and risk evidence.
- Retention, legal holds, and data subject rights per rules.
- Prevent tenant A data from leaking into tenant B reports.

**Never infer sensitive personal traits from access behavior** to decide permissions lacking valid basis and fitting policies.

## 32. Evaluating risk decisions with Java/Spring

In Java backends, treat risk decisions as **structured policy results**, not a single `isRisky` boolean.

### 32.1. Mock definition

```java
// PSEUDOCODE, not a pre-built Java/Spring library.
enum RiskAction {
    ALLOW, STEP_UP, LIMIT, REQUIRE_APPROVAL, DENY, QUARANTINE
}

record RiskDecision(
    RiskAction action,
    String decisionId,
    String policyVersion,
    String[] reasonCodes,
    String[] obligations,
    long validForSeconds
) {}

RiskDecision evaluate(AccessRequest request) {
    Subject current = identitySource.loadCurrent(request.subjectId());
    Resource resource = resourceCatalog.load(request.resourceId());

    if (current.isTerminatedFor(request.tenantId())) {
        return deny("POLICY_LEAVER_DENY");
    }
    if (!authorization.hasPermission(current, resource, request.action())) {
        return deny("POLICY_PERMISSION_MISSING");
    }
    if (sodPolicy.conflicts(current, resource, request.action())) {
        return deny("POLICY_SOD_CONFLICT");
    }

    RiskSignals signals = riskSource.fetchVerifiedSignals(
        current.id(), request.deviceRef(), request.sessionRef()
    );

    if (signals.isStaleOrUntrusted()) {
        return requireVerificationOrDenyByPolicy(resource.riskTier());
    }
    if (signals.hasConfirmedCompromise()) {
        return quarantine("RISK_THREAT_SIGNAL_CONFIRMED");
    }
    if (signals.isMediumRisk() || resource.requiresStepUp()) {
        return stepUp("POLICY_STEP_UP_REQUIRED");
    }
    return allowWithScopedObligations(resource, request.action());
}
```

### 32.2. Mandatory safeguards in real code

- Load subject from authenticated sources; never trust client-sent roles/tenants.
- Verify OAuth access token/issuer/audience before trusting principals.
- Validate resource ownership/scope at APIs, not just gateways.
- Version policy evaluations and obligation semantics.
- Avoid TOCTOU against current JML/role states.
- Define explicit timeouts/fallbacks when risk sources fail.
- Audit decisions, policies, and PEP enforcement.
- Never log tokens, passwords, private keys, or raw biometrics/PII.
- Test cross-tenant, revocations, stale roles, and bypass paths.

## 33. Example JSON of a risk decision

```json
{
  "event_id": "RISK-EVT-2026-1123-092",
  "decision_id": "RD-2026-8112",
  "correlation_id": "CORR-7711",
  "subject": {
    "type": "HUMAN",
    "identity_id": "I-1042",
    "relationship_status": "ACTIVE",
    "tenant_id": "tenant-company"
  },
  "request": {
    "action": "report:export",
    "resource_id": "finance-report-P1",
    "resource_risk_tier": "HIGH",
    "client_app_id": "finance-portal"
  },
  "signals": {
    "device_trust": "UNKNOWN",
    "device_observed_at": "2026-11-23T08:00:00Z",
    "sign_in_anomaly": "MEDIUM",
    "signal_source_version": "risk-feed-v7"
  },
  "assessment": {
    "risk_level": "MEDIUM",
    "risk_score": 55,
    "score_scale": "illustrative-ordinal-0-100",
    "policy_id": "FINANCE-RISK-ACCESS",
    "policy_version": "v12"
  },
  "decision": {
    "action": "STEP_UP",
    "required_assurance": "PHISHING_RESISTANT_MFA",
    "reason_codes": [
      "RISK_DEVICE_TRUST_UNKNOWN",
      "POLICY_RESOURCE_HIGH_SENSITIVITY"
    ],
    "result": "PENDING_CHALLENGE"
  },
  "enforcement": {
    "pep_id": "finance-gateway",
    "status": "PENDING",
    "verified_at": null
  }
}
```

Data and scores are **purely illustrative**. This event proves neither step-up completion nor access granted. Subsequent events must record `CHALLENGE_COMPLETED` and **authorization outcome** or `DENIED`.

## 34. Auditing: can risk decisions be reconstructed?

A useful event should include:

| Group | Fields |
|---|---|
| Identity | `subject_id`, `issuer`, `tenant`, `relationship_source_version` |
| Session | `session_ref`, `authn_method`, `mfa_context`, `token/grant_ref` |
| Request | `action`, `resource_id`, `scope`, `target_system` |
| Risk | `risk_level/score`, `score_semantics`, `feature_version` |
| Source | `signal_sources`, `observed_at`, `freshness`, `confidence` |
| Policy | `policy_id`, `policy_version`, `hard_rule_hits` |
| Decision | `action`, `reason_codes`, `obligations`, `ttl` |
| Enforcement | `pep_id`, `attempt/result`, `step_up_ref` |
| Outcome | `target_response`, `verified_at`, `incident_ref` |
| Correlation | `event_id`, `decision_id`, `correlation_id`, `causation_id` |
| Lifecycle | `HRIS/SCIM/PAM event refs`, `effective_at` |

### 34.1. Never log raw secrets

Never log **access/refresh tokens, session cookies, client secrets, passwords, private keys, or full Authorization headers**. Use references, versions, and minimized signal metadata.

### 34.2. Never "rewrite" historical decisions

If policy v12 decided STEP_UP and policy v13 later changed to DENY, retain two events with their respective timestamps/versions. Never overwrite old logs to make the engine look infallible.

## 35. Reconciliation: from decision to effective access state

A risk decision can fail because **the PEP did not enforce or the target kept another access path**.

Example:

```text
Risk decision:
  subject I-1042 = HIGH
  action = DENY and DISABLE_ACCOUNT

Observed:
  IdP account = DISABLED
  SaaS account = ACTIVE
  SaaS local role = finance_exporter
  refresh grants = REVOKED
  access JWT = NOT YET EXPIRED
  PAM active session = PRESENT

Conclusion:
  RISK_DECISION_ACCEPTED
  EFFECTIVE_ACCESS_PARTIALLY_REVOKED
  REMEDIATION_REQUIRED
```

### 35.1. Evidence levels

1. **Decision issued:** PDP returned DENY/STEP_UP.
2. **Enforcement accepted:** PEP received the decision.
3. **Enforcement applied:** PEP/target reported handling it.
4. **Target readback:** account/role state updated.
5. **Effective access verification:** protected access path actually denies.
6. **Residual exceptions:** unverified targets/sessions carry owners and deadlines.

### 35.2. Never confuse model errors with connector errors

- Engine scores LOW on a confirmed compromised session → **risk detection/evaluation error**.
- Engine returns DENY yet gateway ALLOWs → **enforcement error**.
- Gateway DENYs yet SaaS local account stays active → **coverage/reconciliation gap**.
- User wrongly challenged due to bad device signal → **data quality / false positive**.

Accurate classification fixes **the right layer**.

## 36. Shadow mode, canaries, and evaluating new policies

Never deploy new thresholds straight across all users if they risk halting work.

### 36.1. Shadow mode

```text
Production policy v12 -> enforce actual decision
Candidate policy v13  -> evaluate same allowed context, log only
Compare:
  changed ALLOW->STEP_UP
  changed ALLOW->DENY
  privileged coverage
  expected false positives
  detection of known bad cases
```

In shadow mode, the candidate **does not enforce**, so projected outcomes must be tagged counterfactual rather than real incidents/challenges.

### 36.2. Canary rollout

- Pick an appropriate test cohort with owners and support capacity.
- Track auth successes, challenge completions, helpdesk load, and incident signals.
- Segment canaries by app/risk tier/tenant where needed.
- Establish stop conditions and audited rollbacks.
- Keep hard constraints active regardless of experiment.
- Account for data and workload differences between canary and full production.

### 36.3. A/B testing and ethics

Never intentionally weaken mandatory protections or permit out-of-policy access to gather "control group data." Run A/B tests strictly across **variants that all meet current safety/legal rules**, with proper approvals.

## 37. Concept drift and quality monitoring over time

Previously strong risk models/policies degrade when:

- Employee behavior changes (remote work).
- IP ranges/VPNs shift.
- Providers change device signals/semantics.
- Novel attack patterns emerge.
- Joiner/contractor ratios spike.
- New tenants behave differently.
- Models run on stale training data.
- Role/resource sensitivity shifts.

### 37.1. Tracking drift layers

| Type | Example |
|---|---|
| **Data drift** | Device `UNKNOWN` share jumps from 5% to 30% |
| **Concept drift** | Relationship between signals and compromise shifts |
| **Policy drift** | Thresholds/obligations diverge across tenants unowned |
| **Enforcement drift** | A new app bypasses the gateway |
| **Entitlement drift** | Direct role grants diverge from IGA |
| **Label drift** | Incident classification definitions change |

### 37.2. Never let drift auto-edit policies unchecked

Drift alerts should trigger **investigation, data review, impact analysis, and versioned changes**. Auto-loosening thresholds because challenges climbed can open security holes.

## 38. Failure modes and risk engine availability

Risk providers can time out, return stale data, emit invalid scores, or suffer network partitions.

| Incident | Risk | Response |
|---|---|---|
| Risk API timeout | Cannot decide in time | Bounded retries/timeouts, risk-tier fallback |
| IdP unreachable | Cannot fetch account status | Never auto-ALLOW privileged requests |
| HR feed delayed | Misses recent Leavers | Source version/freshness alerts, reconciliation |
| Device trust unknown | Mistaken for trusted | Challenge/limit per policy |
| Threat feed stale | Misses or false alarms | Confidence/freshness checks |
| Score NaN/out-of-range | Broken policy branch | Schema/range validation, safe fallback |
| PDP down | PEP cannot retrieve decisions | Explicit fail behavior per resource risk |
| PEP cache stale | DENY never reaches target | Cache TTL/invalidation and tests |
| SIEM delayed | Late detections | Durable event queues and lag alerts |
| MFA provider outage | Users cannot step-up | Approved alternatives; never skip hard constraints |

### 38.1. Fail-open vs fail-closed by operation type

Reading public data and granting `cloud_admin` require different fallbacks. **Never set "risk engine down → allow all"**; equally avoid global outages by having **approved graceful degradation** for low-risk operations.

### 38.2. Circuit breakers do not replace policies

Circuit breakers only stop hammering failing backends; they **hold no authority to flip DENY to PERMIT**. Fallback actions must be specified by security policy.

## 39. Manual overrides, exceptions, and post-event reviews

Occasionally risk sources misfire when staff handle urgent incidents. Overrides require:

1. A request bound to a **business/incident reason**.
2. An independent authorized approver, with MFA/step-up if applicable.
3. Exact scope of permissions/actions/resources.
4. TTL and revocation deadline.
5. Compensating controls: session monitoring, read-only, PAM/JIT.
6. Preserved snapshot of initial signals/policy.
7. No expansion to unrelated tenants/resources.
8. Auto-expiry and readback.
9. Alerting/auditing and post-event review.
10. Root-cause fix for why the false positive occurred.

### 39.1. Never use overrides to unblock Leavers arbitrarily

Someone whose relationship ended without valid assignments **must not regain access** via helpdesk overrides. Any legal/incident exception demands dedicated authority, tight time bounds, and strict post-review.

## 40. End-to-end example: Finance export after Mover

Suppose an enterprise runs HRIS, IdP/OIDC, IAM/IGA, SCIM-enabled SaaS, PAM, and a reporting app.

### 40.1. Initial state

Linh belonged to Sales with `sales_report_exporter`. After moving to Finance, desired role is `finance_report_reader`. The app still retains a local `sales_report_exporter` from earlier provisioning.

### 40.2. Access request

Linh logs in from a laptop with out-of-sync EDR and requests exporting a Finance report. The risk engine observes:

```text
identity ACTIVE in Finance
device trust UNKNOWN (telemetry stale)
sign-in anomaly MEDIUM
resource sensitivity HIGH
action report:export
current entitlement finance_reader only
```

### 40.3. Risk decision and authorization

The engine suggests STEP_UP due to device signals and sensitivity, yet **RBAC/ABAC lacks `report:export` permission**. The API returns DENY after checking policy. Proper evaluation notes:

- Should STEP_UP run for requests already rejected by early authorization?
- Can policy **deny missing permissions first** to cut friction?
- Do error responses leak permission details?
- Are audit reasons retained without leaking sensitive logic?

### 40.4. Discovering residual access

Reconciliation spots local `sales_report_exporter` still active post-Mover. Even though today's Finance request was DENIED, **the old Sales permission** remains a risk. IAM opens a target revocation task rather than treating the login risk decision as complete remediation.

### 40.5. Subsequent Leaver

When HRIS emits a valid Leaver, hard rules block new grants/tokens and trigger offboarding. If a legacy API still accepts an old access token, mark `PARTIALLY_VERIFIED` until sessions/tokens/roles are handled per policy.

### 40.6. Lesson

A risk decision may be **right for one request** while **excess permissions survive on another access path**. Program quality requires both **policy correctness and effective access governance**.

## 41. KPIs and SLOs for evaluating risk decisions

| KPI | Meaning | Measurement caveats |
|---|---|---|
| **Risk decision coverage** | % in-scope requests receiving PDP decisions | Never ignore bypass paths |
| **Policy enforcement compliance** | % decisions enforced accurately by PEPs | Separate ALLOW, STEP_UP, DENY |
| **True-positive detection / recall** | % labeled incidents detected | Ground truth may be incomplete |
| **False-positive rate** | % legitimate requests flagged | Segment by app/action |
| **Precision** | % high-risk flags genuinely dangerous | Sensitive to base rate |
| **Step-up completion** | % challenges finished | Passing does not mean safe |
| **Unnecessary challenge rate** | Unneeded challenges per policy/outcome review | Needs clear criteria |
| **Risk response latency** | Time from signal to enforcement | Distinguish detection vs revocation |
| **Leaver effective-access lag** | Residual access remaining post-Leaver | Read targets/sessions |
| **Untrusted/missing signal coverage** | % decisions lacking reliable inputs | Never turn UNKNOWN into LOW |
| **Manual override rate** | Share needing exceptions | Watch for abuse/rubber-stamping |
| **Policy drift frequency** | Unapproved changes/version mismatches | Enforce change governance |
| **Risk assessment explainability** | % decisions carrying reason/policy refs | Quality of explanation matters |
| **Cross-tenant denial coverage** | % tenant violation tests blocked | Never probe real data |
| **Security incident loss** | Real impact when controls fail | Requires post-incident inputs |
| **Session containment latency** | Verified risk to session losing access | Token TTL is a major constraint |
| **PAM high-risk JIT compliance** | Privileged activations passing mandatory steps | SoD and TTL |
| **NHA credential risk coverage** | Bots/workloads checking issuer/trust/scope | Never apply human MFA to bots |
| **Decision appeal resolution time** | Handling mis-challenges/denies | Fairness and UX |

### 41.1. Sample formulas

```text
enforcement_coverage =
    verified_enforced_decisions / eligible_decisions

leaver_residual_access_rate =
    leaver_identities_with_confirmed_residual_access
    / verified_leaver_identity_population
```

State denominator definitions, target scopes, measurement windows, and `UNVERIFIED` cases; never hide missing data by dropping it from reports.

## 42. Test matrix for evaluating risk decisions

| Scenario | Expected outcome |
|---|---|
| Login risk LOW, user lacks permission | DENY action via authorization |
| Login risk HIGH, user holds sensitive role | STEP_UP/DENY per policy; never auto-ALLOW |
| Leaver with LOW score | Hard deny and offboarding |
| Mover keeps ungrounded old role | Reconciliation/remediation |
| Multiple valid assignments | Revoke only unjustified permissions |
| Tenant A token calls Tenant B resource | DENY |
| Token wrong issuer or audience | DENY before risk-based ALLOW |
| Resource metadata HIGH while risk LOW | Apply controls per sensitivity |
| Device signal UNKNOWN | Never default trusted |
| Signal past freshness window | Recheck/limit/deny per policy |
| Client sends `risk=LOW` in JSON | Reject self-asserted data |
| Risk score out-of-bounds or NaN | Validate and safe fallback |
| Sign-in from new VPN | Never conclude compromise from GeoIP alone |
| Joiner lacks behavioral baseline | Valid onboarding flow; no blind lockouts |
| Device flagged compromised mid-session | Re-evaluate/contain per policy |
| MFA step-up succeeds yet role missing | DENY |
| MFA step-up succeeds yet Leaver just updated | DENY |
| API bypasses gateway | Test FAILs; fix PEP coverage |
| PDP DENYs yet resource still ALLOWs | Enforcement failure |
| PDP DENYs, SCIM account disabled yet local session lives | PARTIAL; remediate residual |
| Expired role still inside access token | Assess API behavior/TTL |
| OAuth refresh grant revoked, old JWT stays | Never report instant global revocation |
| Admin user accesses from trusted device | Still enforce JIT/transaction controls |
| PAM JIT session exceeds TTL | Session cleanup/alert |
| Break-glass used on valid incident | Audit, TTL, and post-review |
| Bot uses OAuth client credential lacking interactive MFA | Workload trust verified properly |
| CI staging job requests production role | DENY per environment binding |
| Workload token wrong audience | DENY |
| Retired machine identity requests new credential | DENY |
| SCIM connector timeout | Readback/UNKNOWN; never report VERIFIED |
| Late Leaver event arrives post-token issuance | Current-policy evaluation, remediation |
| Stale grant job retries post-decommission | SUPERSEDED |
| Uncalibrated model score 85 | Never interpret as 85% |
| Incident dataset holds only flagged sessions | Never claim exact recall/FNR |
| Rare base rate and rising FPR | Measure precision/alert burden |
| Candidate shadow policy returns DENY | Never log as actual enforcement |
| Canary causes challenge storm | Controlled stop conditions/rollback |
| Risk source timeout on admin action | Never fail-open |
| Risk source timeout on low-risk action | Follow approved fallback policy only |
| Permission needs approval while reviewer absent | Escalation/pending; no auto-grant |
| Override by unentitled helpdesk | DENY and audit |
| Unexpired manual override yet subject Leaver | Recheck hard constraints |
| Risk decision missing reason code/policy version | Audit completeness FAILs |
| Logs contain access token or session cookie | Security FAIL |
| PEP caches decisions too long | Policy freshness/invalidation test |
| Risk model drifts after EDR vendor swap | Data drift alert + review |
| Remote users over-flagged by signals | Fairness/UX evaluation |
| MFA inaccessible to legitimate user | Safe alternative verification available |
| Tenant B data leaks via debug risk context | Privacy/isolation failure |
| Role definition widens post-approval | Risk/authorization re-evaluation |
| Privileged permission edits policy | Version/SoD and impact audit |
| Negative API test causes real transaction | Prohibited; non-destructive tests only |
| Target disallows readbacks | Mark UNVERIFIED with owner |
| Slow SIEM ingest raises alert lag | Ingestion/coverage monitoring |
| Valid JWT signature yet cross-project action | Resource-level DENY |
| Good decision yet lingering direct SaaS grant | Drift detected, remediation |

## 43. Common mistakes when evaluating risk decisions

| Mistake | Consequence | Fix |
|---|---|---|
| Low risk score = permitted | Skips RBAC/ABAC | Check entitlements separately |
| Risk score 80 = 80% probability | Misinterprets scores | Document semantics/calibration |
| Looking only at IP/geo signals | False positives | Context + confidence |
| UNKNOWN treated as LOW | Accidental fail-open | Risk-tier safe fallbacks |
| Evaluating only at login | Misses risky actions afterward | Transaction/session re-evaluation |
| Passing MFA = all actions allowed | Privilege escalation | Resource authorization |
| Using scores to bypass Leaver hard deny | Post-departure access | JML authority takes precedence |
| Skipping role-source checks post-Mover | Residual access | Grant provenance/reconciliation |
| Risk engine DENYs yet API fails to block | False security | PEP coverage tests |
| Checking only IdP, ignoring local SaaS roles | Residual access | Effective target readback |
| Measuring accuracy alone | Ignores base rate and FNs | Precision/recall/FPR/FNR |
| Labeling safety from login success | Evaluation bias | Validated incident labels |
| Confusing detection vs enforcement errors | Fixing the wrong layer | Layered evidence |
| Routing all HIGH risks to manual review | Bottlenecks | Risk-tier controls and capacity |
| Denying all MEDIUM scores | Heavy UX impact | STEP_UP/LIMIT when fitting |
| Overrides lacking TTL/owners | Permanent policy bypass | Controlled exceptions |
| Loosening thresholds when alerts spike | Opens security holes | Investigate drift/quality |
| Unversioned policies | Unreconstructable decisions | Versioned policies/evidence |
| Sharing raw risk signals across tenants | Privacy/security breach | Isolation/minimization |
| Interactive OTP for machine workloads | Bots cannot operate | Workload identity/attestation |
| Assuming revoking refresh kills JWTs instantly | False verified state | TTL/target session controls |
| Ignoring stale events post-Leaver | Permissions re-granted | Source versions + denies |
| Equating step-up completion = security effectiveness | Misses attack bypasses | Incident/outcome reviews |
| Counting shadow DENY as enforced DENY | Skewed dashboards | Mark counterfactual |
| Auto-updating models unapproved | Policy drift | Governance/change control |

## 44. Checklist for implementing risk decision evaluation

Before moving risk-based access to production:

- **Purpose:** define threat scenarios, risk appetite, and resource sensitivity.
- **Subject:** authoritative stable identity/service IDs, tenants, and lifecycle relationships.
- **Context:** trustworthy action, resource, scope, environment, session, and device context.
- **Signals:** provenance, freshness, confidence, and missing-value handling.
- **Score:** clear semantics; if probabilistic, calibrated and monitored.
- **Hard rules:** Leaver, cross-tenant, invalid tokens, missing entitlements, SoD un-overridable by scores.
- **Policy:** ALLOW/STEP_UP/LIMIT/REVIEW/DENY with explicit obligations and precedence.
- **AuthN:** IdP/SSO/MFA/step-up integrated by risk tier.
- **AuthZ:** RBAC/ABAC/PBAC checked per resource/action at PEPs.
- **PAM:** JIT/privileged flows have approvals, TTLs, and auditing.
- **NHA:** workload identity/credential trust replaces human MFA.
- **JML:** Joiners bootstrap validly, Movers drop old rights, Leavers block new grants.
- **Tokens:** inspect access/refresh grants, JWT TTLs, and session handling.
- **Targets:** SCIM/Directory/SaaS/local grants have readbacks and reconciliation.
- **Quality:** TP/FP/FN/TN, precision/recall, error costs by accurate labels and scope.
- **Drift:** monitor signal sources, models/policies, and enforcement changes.
- **Fairness:** evaluate cohort impacts and safe accessible alternatives.
- **Privacy:** minimize PII, never log tokens/secrets.
- **Resilience:** explicit fallbacks when risk sources/PDP/MFA are unavailable.
- **Change control:** shadow/canary, stop conditions, rollbacks, and independent approvals.
- **Audit:** decision IDs, reason codes, policy/signal versions, PEP outcomes, and correlation.
- **Overrides:** authority, rationale, scope, TTL, post-review, never bypassing hard constraints.
- **Verification:** never mark VERIFIED while unverified access paths remain.
- **Testing:** negative, cross-tenant, stale events, timeouts, session revocation, and bypass routes.

## 45. Principles to remember

**Evaluating risk decisions means evaluating the quality of the entire chain—signals → policies → actions → enforcement → outcomes—not merely checking one risk score value.**

Core principles:

1. **Risk and permission are two distinct axes:** a LOW score never grants missing permissions.
2. **Fit for action purpose:** sensitive resources/admin actions may need step-up/JIT despite low login risk.
3. **Separate signals from truth:** provenance, freshness, confidence, and UNKNOWN matter.
4. **Hard constraints take priority:** Leaver, invalid tokens, tenant mismatches, and SoD never relax for low scores.
5. **Evaluate across sessions and transactions:** not at sign-in alone.
6. **Re-check post-step-up:** passing a challenge never bypasses authorization.
7. **Measure false positives and false negatives with reliable labels:** distrust pure accuracy or raw numbers.
8. **Understand base rates/calibration:** avoid reading 0–100 as probability unless verified.
9. **Distinguish model, policy, and enforcement failures:** fix the right layer.
10. **Track effective permissions:** IdP/SSO, SCIM/SaaS, PAM, tokens/sessions, and local grants may not converge simultaneously.
11. **Connect Joiner–Mover–Leaver:** activate on time, strip on role changes, revoke on departure.
12. **Evaluate services/workloads separately:** workload attestation, issuers, audiences, keys/secrets, and tenants replace interactive MFA.
13. **Controlled transparency:** reason codes, policy versions, audits, and protected data.
14. **Govern drift and exceptions:** shadow/canary, drift monitoring, TTL-bounded overrides, and post-reviews.
15. **Verify real outcomes:** mark VERIFIED only once PEPs/targets enforce across proven scope.

**Conclusion:** a strong risk-based access program knows not only **which requests look suspicious**, but delivers **proportionate, verifiable responses without bypassing business permissions**. Integrating **IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, workload identities, auditing, and the Joiner–Mover–Leaver lifecycle** cuts attack risks while curbing skew, disruptions, and **residual access**.
