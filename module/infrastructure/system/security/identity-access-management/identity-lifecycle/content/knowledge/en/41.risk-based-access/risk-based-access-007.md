# Adaptive Authentication in Risk-based Access and the IAM Identity Lifecycle

**Adaptive authentication** is the practice of adjusting **authentication requirements according to the risk level and context of each access attempt** rather than applying an identical challenge to every person, device, and moment. A system may let a low-risk login session continue using an already satisfied mechanism, require **step-up authentication** when risk rises, or **deny/quarantine** a session exhibiting dangerous indicators.

For example, an employee who signed in using a phishing-resistant method on a managed device and is reading internal documentation does not need constant re-prompting. Yet when that same person tries to alter **Identity Provider (IdP)** configuration from a new device, the system can require re-authentication with a strong method and allow proceeding only if all other controls also permit it. If the account is already a **Leaver**, the right answer is not "prompt MFA one more time," but **deny access** because the relationship and permissions are no longer valid.

This lesson belongs to the **Risk-based access** chapter within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Its content ties into **Joiner–Mover–Leaver (JML)** identity lifecycle management, from proofing and onboarding through entitlement granting, duty changes, review, and revocation; coordinating **IdP, SSO, SCIM, RBAC/ABAC, service identities, session/token management, auditing, and reconciliation**. **Adaptive authentication is a risk-based authentication control; it does not replace authorization or deprovisioning.**

## 1. Why is adaptive authentication needed?

A policy demanding only passwords everywhere easily misses compromised devices, stolen tokens, or privileged operations. Conversely, forcing strong authentication repeatedly on every request disrupts work and trains users into mindlessly approving MFA prompts.

Adaptive authentication seeks a balance across:
- **Protection:** recognizing context shifts and raising assurance for risky operations.
- **Usability:** reducing unnecessary challenges on sessions carrying trustworthy signals.
- **Continuity:** helping legitimate users complete work on time.
- **Explainability:** knowing which factors led the system to step-up, deny, or investigate.
- **Permission lifecycle:** enforcing policies per current Joiner/Mover/Leaver status.

| Access | Illustrative context | Policy action options |
|---|---|---|
| Read normal content | Managed device, session has sufficient assurance | Continue within scope |
| View sensitive data | High-impact operation | Step-up prior to access |
| Edit IAM policy | Privileged action | Strong auth, approval, and separate authorization |
| Login from new device | Insufficient device signals | Require MFA or controlled enrollment |
| Suspected hijacked session | Token reuse or anomalous behavior | Revoke/deny session and investigate |
| Leaver account | Relationship no longer valid | Deny; never use MFA to legitimize |
| Expired partner contract | Trust/authorization no longer justified | Deny and deprovision at applications |

The table above shows **illustrative handling directions**. Actual risk levels and actions must be determined by policy, signal reliability, and each application's protection needs.

## 2. Authentication, authorization, and risk-based access

**Authentication (AuthN)** verifies how and with what assurance a subject proves identity. **Authorization (AuthZ)** decides whether that subject has permission to execute **an action on a specific resource**. **Risk assessment** uses contextual signals to tune the decision process.

| Layer | Question | Example |
|---|---|---|
| Identity proofing | Has this identity been reliably verified? | Verifying a new employee |
| Authentication | Who is logging in and via which factor? | Passkey/FIDO2 or MFA |
| Adaptive authentication | Is additional proof needed right now? | Step-up due to new device |
| Authorization | Allowed to approve this payment? | RBAC + tenant + SoD |
| Provisioning | Are account/entitlements created at target? | SCIM group update |
| Session management | Is the session alive and still policy-compliant? | Idle timeout, reauth, revoke |
| Audit | Why was this decision made? | Policy version, reason code |

**Successful MFA does not create admin permissions.** A user lacking the `payment-approver` role is still denied `approvePayment` even after completing step-up. Likewise, a disabled account never regains permissions merely by entering a valid OTP.

## 3. Common risk signals

Adaptive authentication typically evaluates a set of signals of varying quality:

| Group | Illustrative signals | Notes |
|---|---|---|
| **Identity** | Active status, relationship type, proofing level | Prefer trusted HR/IAM sources |
| **Device** | Managed/compliant, posture, key binding | Endpoint telemetry can lag |
| **Network** | Network zone, proxy, reputation, unusual IP | IP/geolocation can be inaccurate or shared |
| **Behavior** | Login cadence shift, anomalous actions | Needs baselines and false-positive guards |
| **Authentication** | Method used, auth timestamp, failed MFA attempts | Do not treat all MFA factors as equal strength |
| **Session** | Session age, token reuse, device/context shift | May require revocation instead of step-up |
| **Resource** | Data classification, privilege level, operation | Must factor request context |
| **Threat intelligence** | Credential compromise or risk indicators | Reliability and freshness matter |
| **Workload** | Issuer, audience, workload subject, runtime trust | Never force human MFA on machines |
| **Lifecycle** | Joiner pre-effective, Mover in transit, Leaver | Can be hard denies rather than risk scores |

**Never rely solely on IP location or geolocation to confirm fraud**. VPNs, mobile networks, NAT, and international routing skew signals. Combine indicators under control, with explainability and handling when data is missing.

## 4. Risk scores, policies, and decisions

A system may translate signals into risk tiers like **Low, Medium, High**, or evaluate scoreless policy rules. A risk score is not "absolute truth"; it is an **estimate derived from signals and models at evaluation time**.

| Illustrative risk tier | Possible decision | Additional controls |
|---|---|---|
| Low | Proceed under current assurance | Log, normal session lifetime |
| Medium | Step-up MFA or re-authenticate | Shorten session, check posture |
| High | Deny, quarantine, or challenge per policy | Alert and investigate |
| Unknown/missing signals | Handle per policy and sensitivity | Never implicitly treat as Low |

**No single score threshold fits every system.** Define risk appetite, resource impact, and user support capacity. A sound policy places **hard guardrails** such as `subject.active == true` ahead of risk tiering.

Pseudo-policy example:

```text
IF subject.lifecycle_status != "ACTIVE":
    DENY

IF NOT current_entitlements_allow(subject, action, resource):
    DENY

risk = evaluate_risk(trusted_signals, action, resource)

IF risk == "HIGH":
    DENY_AND_ALERT
ELSE IF risk == "MEDIUM" OR action.requires_step_up:
    REQUIRE_PHISHING_RESISTANT_STEP_UP
ELSE:
    ALLOW_WITH_EXISTING_AUTH_CONTEXT
```

This is **explanatory pseudocode**, not syntax for a specific product. Real architectures may evaluate AuthN before AuthZ or across multiple checkpoints, yet the final outcome must guarantee **unauthorized actions are never allowed**.

## 5. Types of adaptive responses

1. **Silent allow:** require no extra user action when current assurance suffices.
2. **Reauthentication:** demand fresh verification because the session aged or context shifted.
3. **Step-up MFA:** require a stronger factor/method for sensitive operations.
4. **Device verification:** require the device to pass posture or device checks.
5. **Session restriction:** shorten sessions, limit features, or mandate rechecks.
6. **Conditional denial:** block access when conditions are dangerous or untrusted.
7. **Alert/manual review:** route to Security or service owners.
8. **Token/session revocation:** cut access paths upon suspected takeover.
9. **Access reduction:** enforce narrower resource/action authorization per policy.
10. **Recovery path:** provide verified support workflows when legitimate users are locked out.

**Do not turn "adaptive" into nonstop MFA prompts**. MFA fatigue rises if the system pushes challenges too often. For high-risk operations, prefer **phishing-resistant methods** where feasible and inspect concrete context.

## 6. Architecture coordinating IdP, applications, and policy engine

```mermaid
flowchart TD
    U[User / client] --> IDP[IdP: authentication]
    IDP --> RE[Risk engine: device, behavior, threat signals]
    RE --> D{Risk + lifecycle + auth assurance}
    D -->|Low| T[Issue appropriate session / token]
    D -->|Needs step-up| M[Step-up authentication]
    D -->|Unacceptable| X[Deny + alert]
    M --> T
    T --> RP[Application / relying party]
    RP --> PEP[API PEP]
    PEP --> PDP[RBAC / ABAC / SoD policy]
    PDP -->|Permit| R[Protected resource]
    PDP -->|Deny| X2[Authorization deny]
    HR[HRIS / JML] --> IAM[IAM / IGA]
    IAM --> IDP
    IAM --> PDP
    RE --> AUD[Audit / SIEM]
    PEP --> AUD
    IAM --> AUD
```

**The risk engine need not sit inside the IdP**: it may live in an identity protection service, application gateway, or policy service. What matters is the **trust chain linking signals, decisions, and enforcement**. Evaluating risk only at login without checking sensitive transactions lets an initially low-risk session become dangerous later.

## 7. Step-up authentication

**Step-up** requires additional or stronger authentication at a specific moment. For instance, a user views a dashboard with an existing session, yet must re-authenticate when changing a payment approver.

Specify:

- **Trigger:** sensitive operation, device shift, session age, or risk tier.
- **Required assurance:** method meeting anti-phishing/session-hijack goals.
- **Freshness:** how recent the authentication must be to count.
- **Binding:** proof belongs to the exact subject, session, and active request.
- **Scope:** whether step-up covers one operation or a group of operations.
- **Timeout:** how long a challenge stays valid.
- **Fallback:** protected recovery workflows, never lowering controls unconditionally.
- **Audit:** challenge issued/completed/failed, policy, and API outcome.

**MFA completed at sign-in is not always sufficient for a privileged action hours later**. Inspect `auth_time`, context, and app policy requirements—not merely an `mfa=true` flag.

## 8. Authentication methods and phishing resistance

| Method | Value in adaptive flows | Known risks |
|---|---|---|
| **Passkey/FIDO2/WebAuthn** | Provides origin-bound phishing-resistant auth | Needs enrollment, recovery, and device management |
| **Hardware-backed authenticator** | Strengthens key possession proof | Depends on devices and backup procedures |
| **Authenticator OTP** | Common second factor | Vulnerable to phishing/real-time relay |
| **Push approval** | Convenient in many environments | Push fatigue and social engineering |
| **SMS OTP** | Fallback channel in some cases | SIM swapping, interception, phishing, carrier dependency |
| **Password** | Knowledge factor | Insufficient for many high-risk scenarios |
| **Certificate / mTLS** | Client or device auth in fitting architectures | Requires PKI, rotation, and revocation |

Choices must fit the **threat model, assurance level, and platform support**. Never treat all MFA factors as equally strong. For privileged accounts, phishing-resistant methods and protected recovery carry major weight.

## 9. Risk signals can be manipulated or stale

A risk engine is only as good as its inputs:

- Device posture can be spoofed if read from client self-assertions.
- IP location may reflect proxies rather than user whereabouts.
- Behavioral baselines skew during job changes or on-call shifts.
- Threat intelligence can produce false positives.
- `lastKnownGoodDevice` grows stale once a machine is lost.
- Role/department claims in access tokens may reflect pre-Mover state.
- Signal aggregators can drop connections or lag updates.
- Attackers may try "blending in" with small, steady activity.

Require **authenticated signal sources, timestamp checks, cache bounds, and data-quality monitoring**. Hard-guardrail attributes like lifecycle status, entitlements, and tenants must come from trusted sources, never client request bodies.

## 10. Adaptive authentication for Joiners

During **Joiner**, newcomers lack device/behavior history. Do not treat all new behavior as an attack, yet never grant access before conditions are met.

Scenario:

1. HRIS emits Joiner event; identity is proofed per process.
2. IdP creates the account and configures MFA/passkey enrollment.
3. Early on, behavior signals are sparse: policy leans more on credential assurance, device trust, and role.
4. Birthright roles take effect strictly per start date and policy.
5. Sensitive permission requests require approvals and step-up if mandated.
6. Post-login, resource servers still verify RBAC/ABAC/tenant.
7. Log false positives for tuning without deleting hard guardrails.

**An account provisioned before start date does not mean usable access immediately**. Adaptive authentication must never turn ineligible states into Allow simply because the device or IP looks "safe."

## 11. Adaptive authentication for Movers

Movers change duties and permission scopes. An employee shifting from Support to Security gains new operations, environments, and devices; the old baseline no longer fits.

Enforce two-way controls:

- **Reduce old rights:** deprovision unneeded Support roles.
- **Evaluate new roles:** approvals, SoD, and assurance for Security actions.
- **Update risk context:** new functions shift normal behavior.
- **Never trust stale claims:** access tokens or sessions may hold old groups.
- **Risk-based step-up:** admin actions may require stronger authentication.
- **Negative tests:** using old sessions to call lost-role actions must Deny.
- **Audit:** separate legitimate Mover alerts from unauthorized attempts.

**Step-up does not replace removing old entitlements**. If a Mover keeps `production-admin` via a direct app grant, a low risk score cannot legitimize out-of-duty access.

## 12. Adaptive authentication for Leavers

Leavers require **hard deny and deprovisioning**, not just nudging risk scores higher:

```text
IF identity.lifecycle_status == "LEAVER"
   OR contract.access_end_time <= now:
    DENY_NEW_AUTHENTICATION
    REVOKE_REFRESH_AND_SESSIONS_AS_SUPPORTED
    REMOVE_ENTITLEMENTS
    VERIFY_TARGET_AUTHORIZATION_DENY
```

This is a logical model. With self-contained tokens, resource servers may keep accepting old tokens until expiration lacking state checks or revocation mechanisms. Measure **time-to-deny** and document technical limits.

| Access path | Post-Leaver verification needed |
|---|---|
| New IdP login | Must not issue new sessions |
| Refresh token | Must not mint new tokens against policy |
| Existing RP session | Must not run no-longer-entitled actions |
| Unexpired access token | Resource server Denies per mechanism/SLA |
| Local SaaS account | No lingering direct privileges at target |
| Secondary privileged account | Rights and eligibility revoked |
| Independent partner/session | Handled per contract and authority source |
| Audit | Evidence of final state, not connector success alone |

**SCIM `active=false` does not guarantee revoking every cookie, refresh/access token, and local role**. Verify directly at applications/APIs.

## 13. Continuous and transaction-time evaluation

Many systems check risk only at login. Yet sensitive actions happen **hours later**, after device compliance fails or credentials are suspected exposed.

Re-evaluation checkpoints:

- Switching applications or opening highly classified resources.
- Activating privileged roles via PAM/JIT.
- Before altering IAM policies, credentials, or MFA methods.
- Before approving high-value transactions.
- When fresh risk signals flag anomalous devices.
- When sessions are revoked or identities undergo Mover/Leaver.
- When entitlements or SoD policies change.
- When access tokens renew, if required by architecture.

Re-authentication is unnecessary before **every API call**. Combine bounded-lifetime session assurance, signal streaming, and resource-server policies. The goal is **catching risk shifts early enough without creating single points of failure or needless overhead**.

## 14. Relationship with sessions and tokens

Adaptive authentication influences creating or upgrading session assurance. Still distinguish:

| Component | What to check |
|---|---|
| **IdP SSO session** | Sufficient assurance for the new application? |
| **RP/local session** | Stale authentication context or roles? |
| **Access token** | Issuer, audience, scope, expiry, and current permissions |
| **Refresh token** | Can new tokens be issued after risk/JML shifts? |
| **Authentication context** | `acr`, `amr`, `auth_time` where appropriate |
| **Session cookie** | Secure, HttpOnly, SameSite, timeout, revocation |
| **Step-up result** | Right identity, challenge, and policy? |

In OIDC, claims like `acr`, `amr`, and `auth_time` help RPs interpret auth context if supported by the provider; **never assume every IdP uses identical `acr` values or semantics**.

**OIDC ID tokens are not API bearer access tokens.** When an RP needs step-up, use provider-supported flows and verify trustworthy outcomes; APIs must still validate tokens and authorization separately.

## 15. How IdP, SSO, SCIM, and RBAC/ABAC coordinate

| Component | Contribution | Limitation |
|---|---|---|
| **IdP/SSO** | Authentication, MFA, conditional access, sessions | Does not manage every local app role |
| **Risk engine** | Signal analysis and step-up policies | Scores never replace entitlements |
| **IAM/IGA** | Lifecycle states, approvals, desired permissions | Requires target readbacks |
| **SCIM/connectors** | Account and group provisioning/deprovisioning | Not a protocol for revoking all tokens |
| **RBAC** | Role-based permissions | Must inspect inherited roles/direct grants |
| **ABAC/PBAC** | Context/resource/subject policies | Requires trusted attribute sources |
| **PAM/JIT** | Just-in-time privilege activation | May need strong MFA and session monitoring |
| **Resource server/PEP** | Enforces action-resource authorization | Never rely solely on UI hiding |
| **Audit/SIEM** | Tracks risk decisions and denied accesses | Logs do not block actions by themselves |

**A low-risk request can still be Denied for lacking permission**. Conversely, an entitled user can be stepped-up or blocked if their session is risky.

## 16. Service identities and non-human accounts

Workloads cannot tap MFA push prompts like humans. For **service/machine identities**, adaptive controls rely on technical signals:

- Do workload issuer/subject/audience match trust policies?
- Do certificates/mTLS or tokens carry valid client bindings?
- Is the managed identity tied to a legitimately running resource?
- Did CI/CD deployment come from an allowed repo, branch, and environment?
- Did token issuance spike abnormally in frequency or audience?
- Have secrets or service principals been rotated/revoked?
- Does the workload still have an owner and scope need?
- Have partner contracts or machine lifecycles ended?
- Do resource APIs block permissions outside RBAC/ABAC?

Appropriate responses include **denying token exchange, narrowing scopes, revoking secrets, isolating workloads, or requiring deployment approvals**—not sending OTPs to a bot's email. **Never attach personal phones as manual MFA for 24/7 service accounts** when proper machine identity mechanisms exist.

## 17. Partners and federation

A B2B identity authenticated via a partner IdP satisfies authentication yet may fall short of the enterprise's **risk, assurance, and authorization** standards.

Check:

1. Does the partner still have an active contract and internal sponsor?
2. Are federation metadata, issuers, certificates, and trust valid?
3. Do assertions/claims meet contractually required assurance?
4. Do device or session risks require app-level step-up?
5. Which tenant resources are accessed?
6. Which actions are permitted under RBAC/ABAC?
7. Are sessions and permissions revoked upon contract termination?
8. Are MFA/login recovery channels adequately protected?

Never trust a client-sent `trusted=true` claim. Assurance values must be verified via **trusted issuers and federation configs**, with target permissions tightly scoped.

## 18. Privileged access and mandatory step-up

Actions like altering IAM policies, granting admin roles, reading secrets, changing MFA recovery, or deleting audit logs demand strict controls:

| Action | Authentication requirement | Independent control |
|---|---|---|
| View routine logs | Appropriate baseline assurance | RBAC scope |
| Read sensitive data | Step-up when policy demands | Data owner + ABAC |
| Activate production admin | Strong method, proper freshness | PAM/JIT + approval |
| Change authentication policy | Re-authentication/step-up | SoD, change approval |
| Manage secrets | Identity and device assurance | Vault ACLs, auditing |
| Break-glass | Tested separate recovery auth | Incident ID, custodian, post-review |

**Step-up is not business approval.** An admin who passes MFA yet is barred from self-approving sensitive changes must still be blocked by SoD/change policy.

## 19. Missing signals and system failures

Production environments experience signal collector or risk engine outages. Maintain explicit **failure policies**:

- Never treat all risk as Low just because device posture is unreachable.
- Never flip on "allow all" mode just to maintain availability.
- Restrict certain operations, demand stronger proof, or deny high-risk actions.
- For essential tasks, define controlled, monitored fallback procedures.
- Configure timeouts, circuit breakers, and cache freshness by risk tier.
- Log missing-data decisions and raise alerts.
- Separate **unknown** risk from **high** risk; never fabricate signals.

**Fail-open/fail-closed** must be designed per resource and impact level. Reading public info and modifying admin permissions demand different handling.

## 20. Privacy, fairness, and false positives

Adaptive authentication processes estimated locations, IP addresses, devices, access hours, and behaviors. These signals can be sensitive, skewed, or unfairly burdensome.

Governance principles:

- **Data minimization:** collect only signals needed for controls.
- **Clear retention:** never keep behavioral traces indefinitely.
- **Restricted access:** risk telemetry is not an open report for all staff.
- **Encrypt and protect integrity** of risk and audit data.
- **Explainable reason codes** during investigations, without publishing full risk formulas.
- **Test false positives/false negatives** across scenario groups, devices, and regions.
- **Protected recovery:** legitimate users have alternate verification paths if devices are lost.
- **Avoid personal inferences** from devices or network addresses lacking evidence.
- **Prevent automation abuse:** rate-limit challenge spam, MFA fatigue, and brute force.
- **Periodic policy reviews** as environments and baselines evolve.

**Adaptive authentication must never become unbounded behavioral surveillance**. Its goal is protecting access; use data strictly within purpose and applicable legal/organizational rules.

## 21. Audit events for adaptive authentication

An event record can capture:

| Field | Illustrative value | Purpose |
|---|---|---|
| `eventId` | `auth-risk-102` | Event identifier |
| `subjectId` | `identity-52` | Correlation with IAM |
| `clientId` | `erp-app` | Application/device |
| `resourceRef` | `invoice-approval` | Request scope |
| `action` | `invoice.approve` | Action |
| `riskTier` | `MEDIUM` | Evaluated risk tier |
| `riskReasonCodes` | `NEW_DEVICE` | Coded reasons |
| `policyId/version` | `adaptive-auth/v7` | Rule at decision time |
| `requiredAssurance` | `phishing-resistant` | Authentication requirement |
| `challengeOutcome` | `SUCCESS` | Step-up outcome |
| `authorizationDecision` | `DENY` or `PERMIT` | Separate permission decision |
| `sessionReference` | Redacted/masked ID | Session linkage |
| `lifecycleEventId` | `mover-883` | JML source if applicable |
| `timestamp` | UTC time | Timestamp |

This is an **illustrative schema**. Never log plaintext passwords, OTPs, access/refresh tokens, session cookies, biometric templates, or private keys. Keep non-sensitive references and bound detailed logging to audit purposes.

## 22. Measuring adaptive authentication effectiveness

| Metric | Explanation |
|---|---|
| **Step-up completion rate** | Share of challenges validly completed |
| **Unnecessary challenge rate** | Share of challenges confirmed unneeded |
| **Risk detection coverage** | Coverage of scenarios requiring inspection |
| **False-positive rate** | Rate of mistakenly high risk assessments |
| **False-negative rate** | Rate of missed risks across evaluation sets |
| **MFA fatigue indicators** | Abnormal challenge bursts causing fatigue |
| **Compromised-session time-to-deny** | Time to block sessions after risk detection |
| **Privileged step-up coverage** | Privileged actions properly protected |
| **Recovery success rate** | Legitimate users safely recovering access |
| **Risk signal freshness** | Age of device/identity/threat context |
| **JML stale-access incidents** | Residual access after Mover/Leaver |
| **Policy override/exception age** | Unclosed risk policy exceptions |
| **Adaptive decision latency** | Decision overhead in login flows |
| **API authorization test coverage** | Backend permissions verified |

Never optimize **to prompt MFA as often as possible**. A sound system reduces real risk, avoids needless annoyance, and proves effectiveness via incident/negative tests.

## 23. Testing adaptive policies

| Test case | Expected result |
|---|---|
| Active user, trusted device, routine action | Continues under existing assurance |
| Active user, sensitive action | Step-up with right method and freshness |
| New device, legitimate user | Challenge/verification per policy |
| Token with wrong issuer/audience | API Denies even with Low risk score |
| User missing role | API Denies despite successful step-up |
| Tenant A tries Tenant B resource | API Denies per authorization |
| Joiner before effective date | No usable access granted against policy |
| Mover loses Finance role | Old session cannot keep approving Finance |
| Leaver with old session/token | Cannot call protected API beyond SLA |
| Retired service identity | Trust/token issuance and old API rights blocked |
| Signal collector unavailable | Failure policy applied; never defaults Low |
| Risk engine responds late | Timeout and fallback per policy |
| JIT role swap to privileged | Step-up and independent approval |
| MFA challenge declined/expired | Sensitive action halted |
| Repeated MFA prompts | Detected and fatigue risk mitigated |
| Replayed step-up result | Unusable outside permitted session/action |
| False-positive login | Controlled recovery and auditing |
| Out-of-order Mover/Leaver events | Old grants never resurrect access |

**Tests must hit APIs directly**, not merely verify hidden UI buttons or OTP screens.

## 24. Pseudocode for testing step-up and authorization

```text
test "sensitive action requires fresh assurance and current permission":
    user = create_test_identity(status="ACTIVE", role="payment-approver")
    session = login(user, method="allowed-baseline")
    payment = create_test_payment(tenant=user.tenant)

    response = api.approve(payment, session)
    assert response == STEP_UP_REQUIRED

    result = complete_test_step_up(
        session=session,
        method="phishing-resistant",
        request_context=payment
    )
    assert result == SUCCESS

    assert api.approve(payment, upgraded_session(session)) == PERMIT

    iam.revoke_role(user, "payment-approver")
    wait_until_policy_updates(timeout=policy.sla)

    assert api.approve(new_test_payment(user.tenant), session) == DENY
```

This is **pseudocode**, not executable API code. Depending on the system, the first `approve` call must not process anything lacking assurance. Tests must confirm **no business side effects** occur before step-up and no double approval happens on retry.

Another test must prove **successful step-up never bypasses role revocation** after Mover/Leaver.

## 25. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using risk scores instead of RBAC | Unentitled users gain access | Independent AuthZ at PEP |
| Trusting IP location as absolute truth | False positives and missed abuse | Multi-signal with reliability |
| Evaluating only at login | Misses changes at sensitive actions | Continuous/transaction-time checks |
| Endless OTP prompts | MFA fatigue, counterproductive | Risk-tiered and phishing-resistant |
| Treating MFA success = approved | Skips resource owner/SoD | Separate approvals and authorization |
| Trusting stale role claims post-Mover | Residual access | Runtime policy/cache invalidation |
| Offering step-up to Leavers | Legitimizes terminated accounts | Hard deny and deprovision |
| Treating SCIM disable = all tokens dead | Sessions/APIs keep Permitting | Negative tests and time-to-deny |
| Lacking policy for missing signals | Broken risk engine widens access | Sensitivity-tiered failure modes |
| Unprotected event/risk telemetry | Leaks PII and security structure | Minimization + audit controls |
| Using human MFA for cron jobs | Service outages | Workload credentials/trust |
| Untested fallbacks/recovery | Legitimate users locked out long-term | Recovery with proofing/monitoring |
| Unversioned policies | Hard to explain decisions | Versioned policy evidence |
| Accepting wrong-audience tokens | Conflates AuthN, AuthZ, validation | RS checks issuer/audience |

## 26. Adaptive authentication design checklist

- [ ] Define in-scope systems, actors, resources, and actions.
- [ ] Separate authentication, risk assessment, and authorization.
- [ ] Enforce hard guardrails for JML status, entitlements, and tenants.
- [ ] Require trusted sources, timestamps, and freshness for signals.
- [ ] Avoid relying solely on IP location or behavioral signals.
- [ ] Maintain governed/versioned risk tiers or policy logic.
- [ ] Map low/medium/high risk actions to fitting responses.
- [ ] Prioritize phishing-resistant step-up at high-risk points.
- [ ] Define assurance, freshness, scope, and session binding.
- [ ] Define policies for device/risk engine unavailability.
- [ ] Prevent step-up from escalating rights or waiving business approvals.
- [ ] Strip old Mover rights within SLA, including stale tokens.
- [ ] Deny Leavers and revoke sessions/tokens per platform capability.
- [ ] Govern service/machine identities with dedicated trust/credential controls.
- [ ] Enforce assurance, sponsor, and tenant scopes on partner federation.
- [ ] Apply privacy, data minimization, and suitable retention.
- [ ] Log risk decisions, challenge results, policy versions, and authz outcomes.
- [ ] Test positive, negative, false-positive, and fail-safe cases.
- [ ] Measure time-to-deny, prompt fatigue, and intrusion prevention effectiveness.
- [ ] Maintain incident, recovery, and exception review processes.

## 27. Self-check questions

**Scenario A:** An employee lacks the Finance role yet completes passkey step-up. Can they approve invoices? **No.** Strong authentication creates no business permissions.

**Scenario B:** A Leaver user logs in from a managed device with a Low risk score. Should they be Allowed? **No.** Ineligible lifecycle states require denial/deprovisioning.

**Scenario C:** A new device raises risk, yet the user is legitimate. Should they be permanently locked? **Not by default.** Require verification/step-up and recovery per policy.

**Scenario D:** The system evaluates risk at login, and later the user acts as production admin. What is missing? **Re-evaluating assurance and authorization when executing privileged operations**.

**Scenario E:** SCIM removes the Finance group, yet the ERP accepts a token carrying old claims to approve. Is adaptive authentication enough? **Not yet.** Block runtime authorization and verify time-to-deny.

**Scenario F:** A CI/CD job cannot respond to MFA push prompts. How should it be handled? **Use service/machine identities, workload federation, or fitting credential controls**, never issuing fake human accounts for automation.

**Scenario G:** The risk engine errors and returns Unknown; the app treats it as Low. What is the risk? **Unintended fail-open**, needing sensitivity-tiered failure policies.

**Scenario H:** A user passes step-up, creates a transaction, and self-approves it. Which control must stop this? **Transaction-level Separation of Duties**, not MFA.

## Key takeaway

**Adaptive authentication** tunes authentication requirements based on **risk, access context, and action sensitivity**. Effective controls need trustworthy signals, **appropriately strong step-up**, missing-signal policies, session/token protection, auditing, and false-positive reviews. Within **Joiner–Mover–Leaver**, coordinate **IdP/SSO, SCIM, RBAC/ABAC, service identities, PAM, SoD, auditing, and reconciliation**—especially **never letting low risk scores or successful MFA replace current permission checks and Mover/Leaver revocation**.
