# Login Anomaly in IAM: Detecting Anomalous Logins in Identity Context

> **Chapter:** Identity monitoring  
> **Lesson:** Login anomaly  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** Monitoring **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification and account/permission provisioning to review and revocation. Connects signals from **IdP, SSO, MFA, SCIM, RBAC/ABAC, service accounts, sessions/tokens, and audits** to reduce residual access.

## 1. What Is a Login Anomaly?

An employee typically logs into the internal portal from a managed machine during business hours. Today, the system records a successful login from a never-before-seen client after multiple rejected MFA challenges. This may be **a login anomaly**. However, it could also be the employee traveling on business, changing devices, or using a corporate VPN.

A **login anomaly** is **a login event or pattern that deviates significantly from the expected norms of an identity, user group, application, or environment**, determined using defined signals, baselines, and risk context.

Critically: **anomalous does not mean compromised**. A good system detects in order to **verify and respond appropriately**, rather than labeling a user an attacker merely because an IP differs or active hours shifted.

In IAM, login anomaly detection helps answer:

- Who or which account is attempting to access the system?
- Did the event occur via the IdP, application SSO, local login, or another token/client authentication flow?
- Was it a success, failure, or blocked due to risk/policy?
- Which signals differ from history or expected policy?
- Is the account in Joiner, Mover, Leaver, or retired status?
- Which sessions/tokens/roles could be used following successful authentication?
- Which resources are sensitive, who is accountable for triage, and what evidence must be stored?
- When is step-up MFA, blocking, session revocation, or incident response warranted?

### 1.1. Illustrative Example

~~~text
09:00  User U logs in successfully on usual managed laptop
09:02  Multiple MFA challenges denied for user U
09:03  Successful login from new device/browser
09:05  User U requests financial report export

Assessment:
  MFA denial burst + new device + sensitive action
  May warrant step-up/triage; do not jump to account takeover conclusion
~~~

The timestamps and identity U above are **simulated data**, not representing real events.

### 1.2. Lesson Objectives

After this lesson, the reader will be able to:

1. Distinguish login anomalies from failed logins, policy violations, attack indicators, and confirmed account compromise.
2. Identify log fields, data sources, and trust boundaries for detection.
3. Build baselines for users, groups, applications, devices, geography, and lifecycle stages.
4. Evaluate impossible travel, unfamiliar device, MFA fatigue, password spray, credential stuffing, and session/token misuse signals within their exact limitations.
5. Design risk scoring, correlation, suppression, tuning, and false-positive handling.
6. Link IdP/SSO/OIDC/SAML, PAM, and RBAC/ABAC with JML and sensitive permissions.
7. Build playbooks for investigation, containment, recovery, and evidence/audit.
8. Test detectors using safe datasets, evaluate false positives/negatives, and iterate continuously.

## 2. Distinguishing Anomaly, Indicator, Incident, and Risk

| Concept | Meaning | Example |
|---|---|---|
| **Authentication event** | An authentication attempt recorded by the system | Login failed due to wrong password |
| **Login anomaly** | Event/pattern deviating from baseline | Login at an unseen hour |
| **Threat indicator** | Signal potentially associated with attack behavior | Many accounts probed from one IP |
| **Policy violation** | Behavior violating enacted rules | Login to admin console while account is disabled |
| **Detection alert** | Rule/model output requiring action | High-risk sign-in |
| **Investigation case** | Evidence bundle triaged by an analyst | Case with IP, MFA, device, and resource access |
| **Security incident** | Event affecting/likely affecting security requiring response | Confirmed account compromise |
| **False positive** | Detection flagged suspicious yet behavior is legitimate | User switched phones with approval |
| **False negative** | Bad behavior goes undetected | Valid token abused without a new login |

A login anomaly is usually an **input signal**, not the final verdict. Confirming account takeover requires examining sessions, token issuance, entitlement changes, privileged actions, owner verification, and evidence.

### 2.1. One Failed Login Is Not an Anomaly

A user mistyping a password once can be normal. Thousands of failures across many users within a short window may be notable. Baselines, thresholds, account sensitivity, and source context decide.

### 2.2. Successes Also Require Monitoring

An attacker holding valid credentials can generate a **successful** login without prior failures. Watching only password failure rates misses unknown devices, unusual protocols, stolen sessions, or post-Leaver access.

### 2.3. Not Every Anomaly Involves a Login

An old OAuth access token is used to call an API even though no new sign-in event appears. That may be a **token/session anomaly** or **authorization anomaly**—relevant to identity monitoring, yet should not be mislabeled "new login from IP."

## 3. Login Anomaly Monitoring Architecture

~~~mermaid
flowchart TD
    HR[HRIS / JML / Identity Registry] --> CTX[Trusted Identity Context]
    IDP[IdP Authentication + MFA Logs] --> BUS[Event Ingestion]
    RP[SSO RP / Application Login] --> BUS
    PAM[PAM / Privileged Login] --> BUS
    TOK[OAuth Token / Session Logs] --> BUS
    BUS --> NORM[Normalize + Validate + Deduplicate]
    NORM --> DET[Rules / Baselines / Risk Scoring]
    CTX --> DET
    DEVICE[Device / Network / Threat Context] --> DET
    DET --> DEC{Risk / Confidence / Policy}
    DEC -- Low --> AUDIT[Audit + Feedback]
    DEC -- Medium --> STEP[Step-up / Reverify]
    DEC -- High --> SOC[Analyst Triage / Containment]
    STEP --> AUDIT
    SOC --> AUDIT
    AUDIT --> TUNE[Review False Positives and Drift]
    TUNE --> DET
~~~

Components serve distinct functions:

- **Login sources:** IdP, local auth, SAML/OIDC relying parties, PAM.
- **Identity sources:** HRIS, identity governance, account status, manager/team, lifecycleVersion, service registry.
- **Device/network sources:** endpoint management, known-device bindings, VPN, proxy, network risk.
- **Detection:** logical rules, correlation, statistics, or anomaly models.
- **Response:** re-verification, MFA step-up, session revocation, account blocking, investigation.
- **Audit:** evidence, decisions, and post-handling effectiveness.

### 3.1. Control Plane and Data Plane

The IdP may deny new logins, yet an app still accepts local sessions or unexpired access tokens. Monitoring must distinguish:

1. **Identity control plane:** account active/disabled, roles, policies.
2. **Authentication plane:** sign-in outcome, MFA, token issuance.
3. **Application/data plane:** API access, resource actions, session usage.

A "login after Leaver" rule may miss residual access exercised via **sessions created before Leaver**. Monitor data-plane access where risk requires.

### 3.2. Near-Real-Time and Batch

- **Near-real-time detection:** suited for MFA bombing, credential stuffing, anomalous privileged logins.
- **Batch analytics:** suited for dormant accounts, long-term baselines, low-frequency abuse, recertification.
- **Periodic reconciliation:** comparing inventory/role/account states against JML sources.

No single mode replaces all others. Near-real-time rules may lack full initial context; support enrichment and case updates when evidence arrives late.

## 4. Minimum Data for a Sign-In Event

A record must suffice to link a request with **principal, authentication result, context, and evidence** without exposing credentials.

| Group | Typical Fields |
|---|---|
| Event | eventId, eventType, emittedAt, ingestedAt, schemaVersion |
| Identity | principalId, principalType, tenantId, identitySource |
| Application | appId, relyingPartyId, targetResource, authenticationProtocol |
| Result | outcome, failureReason, policyDecision, errorCategory |
| Source | sourceIp, networkType, trustedProxyContext |
| Device | trustedDeviceId, deviceManaged, deviceCompliant, clientType |
| Geographic | derivedCountry/region, confidence, geoDbVersion |
| Authentication | authMethod, amr/acr when available, MFA outcome, authenticationTime |
| Session | sessionReference, tokenType, tokenIssuer, audience, tokenGrantType |
| Risk | detectorId, detectorVersion, features, score, confidence |
| Lifecycle | identityStatus, lifecycleVersion, effectiveAt, riskTier |
| Correlation | requestId, correlationId, relatedEventIds, alertId |
| Audit | evidenceRef, responseAction, reviewer, policyVersion |

Not every provider supplies all fields. Missing trusted device, issuer, or user mapping must be recorded as **UNKNOWN**, never defaulted to SAFE.

### 4.1. Do Not Log Secrets

Never store passwords, one-time passcodes, private keys, raw OAuth bearer tokens, refresh tokens, session cookies, authorization headers, or full ID tokens containing PII in detection systems. Use opaque references or verified token metadata from appropriate sources.

### 4.2. Stable Identity Instead of Username

Emails and displayNames can change or be reused. Join login events using **immutable principal ID + tenant + issuer/source**. For SSO, issuer+subject usually helps disambiguate external accounts across multiple IdPs.

### 4.3. Client IP May Not Be the Real IP

Applications behind proxies/CDNs must select client addresses using a **trusted proxy chain**. Never trust arbitrary client-sent X-Forwarded-For headers; otherwise attackers can manipulate geo/risk scores.

### 4.4. Timestamps Must Be Compared Properly

Use offset-aware/UTC timestamps for processing; distinguish:

- eventTime: when the sign-in occurred.
- ingestedAt: when the pipeline received it.
- authTime: when the user was authenticated per the IdP.
- receivedAt: when the RP received the response.
- effectiveAt: when the JML policy took effect.

Clock drift, delayed ingestion, and retries can cause events to arrive out of order.

### 4.5. Event Completeness Is a Control Property

A dashboard with zero suspicious logins might just indicate a source stopped emitting events. Track ingest lag, heartbeats, missing event rates, schema failures, and source-to-sink reconciliation.

## 5. Types of Login Anomalies by Signal

| Type | What Is Anomalous | How It Can Be Wrong |
|---|---|---|
| **Unfamiliar location** | IP location differs from habits | VPN, CGNAT, inaccurate IP geo |
| **Impossible travel** | Two sign-ins too close in time yet geographically distant | Cloud proxy, mobile switching, inaccurate location |
| **New device/browser** | Device/client lacks history | New device, cleared cookies, privacy browser |
| **Unusual time** | Sign-in outside work baseline | Night shift, on-call, travel |
| **Password spray** | Multiple accounts with password failures from one source | Shared corporate proxy |
| **Credential stuffing** | High rate of automated credential trials | Authorized security test traffic |
| **MFA fatigue / push bombing** | Multiple challenges/denials followed by approval | User misclick/notification issue |
| **Protocol anomaly** | Legacy auth or uncommon flow | Migration/tool compatibility |
| **New app/resource** | Client accesses sensitive app never used before | New job, valid new permission |
| **Privileged sign-in anomaly** | Admin logs in outside allowed conditions | Approved emergency/JIT window |
| **Dormant identity reactivated** | Long-unused account suddenly logs in | Approved project return |
| **Post-Leaver sign-in** | Login attempt after cutoff | Sync delay, stale credential, local login |
| **Session/token anomaly** | Token used without matching auth context | Token refresh, legitimate SSO, log coverage |
| **Service credential anomaly** | Workload identity used from different runtime | Approved deployment migration |

### 5.1. Single Signal vs Combined Signals

An unfamiliar IP may be low confidence. An unfamiliar IP **paired with** MFA denials, a new device, unusual OAuth consent, and a first-ever data export can elevate investigation priority. Correlation requires time, principal IDs, and trustworthy user/asset context.

### 5.2. Separate Anomaly Score from Risk Impact

An extremely rare action on an account holding only public-doc read rights has different impact from a moderately rare action on a cloud organization-admin. Risk-based decisions must evaluate **likelihood/confidence** and **business impact** separately.

### 5.3. Unknown Defaults Neither to Malicious nor Safe

If device telemetry is blank, do not assume the device is unmanaged or compliant. You may assign lower assurance and require step-up depending on policy, yet you must explicitly note the missing data.

## 6. Impossible Travel: Interpretation and Limitations

**Impossible travel** is typically calculated when two sign-ins for the same principal geolocate from IPs in distant places where the elapsed time is insufficient for physical travel under given assumptions.

### 6.1. Simple Evaluation Model

~~~text
User U:
  Sign-in A: 09:00, IP geo near Tokyo
  Sign-in B: 09:20, IP geo near Singapore

Signal:
  Large distance relative to time interval
  Yet both locations are IP-derived, with error margins

Must check:
  Cloud proxy / VPN / corporate egress?
  Location confidence and IP classification?
  Are both sign-ins interactive or token refreshes?
  Were timestamps recorded on the same time basis?
  Is there device/session continuity or MFA anomaly?
~~~

Locations are illustrative only; **IP geolocation does not prove the user's exact physical location**.

### 6.2. Intuitive Formula

Given estimated geographic distance d between two IP locations and time interval Δt:

\[
v_{\mathrm{estimated}} = \frac{d}{\Delta t}
\]

An excessively large v can be a detection signal. However, d/Δt is meaningful only when both points reliably represent human locations; with cloud egress, VPNs, or global proxies, the formula can generate many false positives.

### 6.3. Sources of Noise

- VPN tunnels terminating through hubs in other countries.
- Corporate ZTNA/SASE egress shifting locations.
- Carrier NAT and mobile networks.
- Outdated IP block geolocation databases.
- Cloud-hosted login agents or automation.
- Non-interactive sign-ins, token refreshes, or federated redirects logged as new logins.
- Shared IPs, time skew, or duplicated events.

### 6.4. Do Not Handle by Mechanical "Immediate Account Lockout"

A risk policy is required. For regular users, step-up and triage may apply. For privileged accounts paired with strong signals, temporarily revoking sessions/tokens per incident process may apply. Always maintain paths for legitimate travel/on-call to prevent outages or blocking emergency access.

### 6.5. From Geographic Alert to Investigation

Combine device continuity, non-sensitive passkey/credential details, MFA events, sign-in source, privileged grants, sensitive resource access, and user verification via a trusted channel. Never ask users to send passwords or OTP codes to prove identity.

## 7. Detecting Password Spray and Credential Stuffing

Both attack patterns can generate authentication failures yet exhibit different behavioral patterns.

### 7.1. Password Spray

Password spray typically tries **one or a few common passwords across many accounts** to stay below per-user lockout thresholds.

A conceptual detection:

~~~text
Within window T:
  multiple distinct principals have password failures
  from a source or set of related sources
  with a low success rate
  and behavior inconsistent with expected automation

Increase risk if:
  targets include admin or dormant accounts
  occurs right after a password reset wave
  one account succeeds after multiple failures in the same campaign
~~~

### 7.2. Credential Stuffing

Credential stuffing typically automates trying many leaked username/password pairs. A single campaign can distribute across many IPs and user-agents; rate-limiting per single IP is insufficient.

Supporting signals: distributed attempts, low success ratio, many accounts, unusual client fingerprints, recent credential compromise evidence if from lawful trusted sources.

### 7.3. Account Lockout Can Become a DoS

If every user is locked after a few Internet failures, attackers can intentionally lock out mass accounts. Instead of hard lockouts alone, consider adaptive rate limits, risk-based challenges, bot controls, passwordless/passkeys, and policy-based escalation.

### 7.4. Do Not Call Every Burst an Attack

A misconfigured application retrying an old password can create many failures. Detection must classify service accounts vs humans, client apps, failure reasons, and approved security tests to avoid outages.

### 7.5. Password Spray After Leaver

A disabled Leaver account still receiving login attempts may show attackers scanning old credentials, yet does not prove the identity can access systems. Check further whether local SaaS logins still exist or old access tokens continue being accepted.

## 8. MFA Anomalies, Fatigue, and Step-Up Abuse

MFA increases assurance yet also produces useful security signals when abnormal challenge patterns occur.

### 8.1. Patterns to Watch

| Signal | Possible Interpretation | Additional Checks |
|---|---|---|
| Many MFA prompts in short span | Push bombing or retry bug | User context, client/request IDs |
| Many denials then one approval | Possible fatigue/social engineering | Device/session and actor verification |
| MFA method changed right before privileged sign-in | Possible enrollment takeover | Approval, recovery process |
| MFA bypassed via exception | Potential misconfiguration | Policy, reason, expiry |
| No MFA seen on admin login | Auth path skipped expected step-up | amr/acr/policy decision |
| Login with new authentication method | Possible valid user migration | Device enrollment, owner |
| Many failed recovery attempts | Risk of recovery abuse | Recovery policy/actor |

### 8.2. MFA Prompt Count Alone Is Insufficient

A user refreshing multiple browser tabs or facing spotty connectivity can also trigger multiple prompts. Correlate by challenge ID, authentication request, RP, and successful/denied outcomes.

### 8.3. Never Ask Users to Read OTPs During Triage

SOC/helpdesk must never ask users to send OTPs, backup codes, passwords, or approve a new push merely to "confirm an anomaly." Use out-of-band identity verification channels without coaching behaviors that weaken MFA.

### 8.4. Step-Up Does Not Elevate Permissions

MFA step-up verifies assurance; it does not create RBAC roles. After a suspicious login, the resource server must still check action, resource, tenant, session freshness, and entitlement validity.

## 9. New Devices, Browsers, and Client Protocols

### 9.1. Device ID Is Not an Absolute Immutable Identity

Cleared cookies, switched browser profiles, reset devices, or remote desktop sessions can make detectors see a "new device." Distinguish registered/managed/compliant devices from heuristic browser fingerprints.

### 9.2. More Trustworthy Signals

- Organization-managed device bindings, attestation where available.
- Confirmed MDM/EDR compliance.
- Certificate/passkey registration events.
- Device posture and ZTNA access decisions.
- Approved device enrollment status in the identity lifecycle.

Not every browser provides these signals. Lack of a managed device does not automatically prove an attacker.

### 9.3. Legacy Authentication and Protocol Downgrade

An account normally using OIDC with MFA that suddenly logs in via a legacy protocol lacking expected controls can be an anomaly. Check vendor/app protocols, migration exceptions, and block policies. Do not label "legacy" an error if the system supports nothing else under a valid exception, yet still assess risk.

### 9.4. Passwordless and Passkeys

Logging in with a passkey matching origin/device binding per contract reduces certain phishing risks; however, session theft, token replay, recovery abuse, and broken authorization still require detection. Never treat passwordless as a reason to drop session/token monitoring.

## 10. Establishing Meaningful Behavioral Baselines

A baseline models what is considered normal or expected for a principal, group, or application. Without reliable baselines, detectors simply emit "first time seen" alerts without knowing if the behavior carries risk.

### 10.1. Baseline Levels

| Baseline | When to Use | Limitations |
|---|---|---|
| **Per-principal** | Users with stable history | Joiner cold start |
| **Per-peer group** | Employees sharing roles, shifts, apps | Can normalize over-privileged behavior |
| **Per-application** | Apps with distinct login flows | One app may serve varied user groups |
| **Per-tenant** | Multi-tenant SaaS with per-tenant policies | A single tenant can be heterogeneous |
| **Per-device** | Managed devices with stable identities | Device rotation and resets |
| **Per-workload** | Automated CI/job/service principals | Deployment migrations/rollouts |
| **Per-season/time** | Shifts, payroll closing, campaigns | Can learn repeated attack behavior by mistake |

### 10.2. Joiner Cold Start

New Joiners have no device or IP history. If detectors default every first login to high risk, ops teams face alert floods. Use peer-group baselines, enrollment/approved device data, startDate, department, and authentication method; explicitly mark confidence low due to limited history.

### 10.3. Baselines After Mover

An employee transferring to night shifts may start logging in at 22:00. Valid Mover events should serve as context to adjust expected schedules. Nonetheless, **never allow anomalous behavior to turn into "normal"** simply by repeating a few times; require policies and trusted business events.

### 10.4. A Baseline Is Not a Permanent Allowlist

A trusted network or managed device can still be compromised. An account's history of logging in from IP A does not mean every request from A is always safe. Allowlists/suppressions must have scope, owner, expiry, and review.

### 10.5. History Window and Data Quality

Too short a window misses seasonal behavior; too long a window lets old roles/jobs distort current expectations. Define retention and drift strategies; do not arbitrarily declare "30 days is enough" for every enterprise. Evaluate missing logs, timezones, unusual shifts, and retention policies.

### 10.6. Do Not Build Baselines from Compromised Data

If an attacker uses an account for days and all that activity is learned as normal, the model degrades. Incident response feedback should label/suppress malicious intervals during retraining under audited workflows.

## 11. Risk Scoring: From Signals to Decisions

An anomaly score only measures deviation under a model. Whether to block/step-up also depends on **evidence confidence, account status, entitlements, data sensitivity, and policy**.

### 11.1. Illustrative Scoring Example

~~~text
Feature                              Illustrative Points
Known corporate VPN egress          -10
Unfamiliar device                   +15
Rare country IP                     +15
MFA denial burst                    +25
New privileged app                  +20
Leaver identity after cutoff        +50
Verified managed/compliant device   -10

RiskScore = clamp(0, 100, sum(feature points))
~~~

**Weights are purely instructional**, not production thresholds or validated formulas. A Leaver rule can apply hard policy deny regardless of score; negative points from a valid VPN must never "erase" a disabled account violation.

### 11.2. Separate Three Dimensions

1. **Anomaly magnitude:** how rare is the behavior versus baseline?
2. **Evidence confidence:** how trustworthy are the data and mapping?
3. **Business risk/impact:** if the identity is compromised, what is the consequence?

A model might yield a score of 90 due to faulty IP geolocation yet low confidence. A cloud-admin account with a lower score yet a verified privileged policy violation still requires priority.

### 11.3. Risk-Based Response Policy

| Scenario | Possible Response Direction |
|---|---|
| Few signals, low confidence | Log + enrich telemetry, do not disrupt |
| Unfamiliar device, regular user | Step-up or device check per policy |
| Many MFA denials + success + sensitive action | High-priority triage, inspect sessions/tokens |
| Disabled Leaver account with successful local login | Block/revoke and investigate residual access |
| Privileged login from unapproved runtime | Block or JIT/re-auth per policy |
| Suspected account takeover with strong evidence | Incident response, containment per runbook |

Responses must account for self-service recovery and operational impact. Do not lock thousands of users when a new detection rule is untested.

### 11.4. Deterministic Rules vs Statistical Anomalies

- **Policy rule:** "Retired account with login success" can be a clear violation if identity mapping, cutoff, and event outcome are trustworthy.
- **Statistical rule:** "User normally logs in at 09:00, now 02:00" is merely baseline deviation; requires enrichment.
- **Correlated rule:** "MFA denials + new device + privileged role action" carries stronger signal.

Do not let an abstract risk score replace evaluating which deterministic rules apply.

### 11.5. Explainability Is an Operational Requirement

An alert should clearly state reasons such as "new device + MFA denial burst + production-admin scope," detector version, eventRefs, and baseline reference. If analysts cannot explain why a score rose, verifying false positives and risk levels becomes very difficult.

### 11.6. Avoid Double-Counting Overlapping Signals

Unfamiliar country and impossible travel may both derive from the same wrong IP geo. Treating two features as independent and summing full points inflates risk. Enforce correlation, feature dependencies, and confidence handling.

## 12. Correlation Across Principal, Time, and Post-Login Behavior

An attack can span multiple event sources:

~~~mermaid
sequenceDiagram
    participant Auth as IdP / MFA
    participant Risk as Detection Engine
    participant RP as Business Application
    participant IAM as IAM / JML Registry
    participant SOC as SOC / Response
    Auth->>Risk: Sign-in failed bursts + MFA denials
    IAM->>Risk: Principal status, role, current entitlements
    Auth->>Risk: Successful login, new device
    RP->>Risk: Sensitive action requested
    Risk->>Risk: Correlate events and confidence
    Risk->>SOC: Risk case with evidence references
    SOC->>RP: Verify resource action and session
    SOC->>Auth: Revoke/step-up via approved playbook
    SOC->>Risk: Case disposition and feedback
~~~

### 12.1. Join Events Using Proper Keys

At minimum, use **tenant + issuer/identitySource + immutable principalId**. Supplement with authentication request ID, app/client ID, device reference, and reliable correlation IDs to link events. Email should only be a lookup attribute.

### 12.2. Correlation Windows

A detector may observe an MFA burst within minutes and a resource action in a subsequent window. Choose windows based on app SLA/behavior, handle event lateness, and avoid linking unrelated sessions merely because user IDs match.

### 12.3. Late-Arriving Events

If token issuance logs ingest after resource access logs, do not falsely infer the token was issued after the request. Use trusted eventTimes, source sequences, and ingestionLag; allow case updates/reassessment when evidence is incomplete.

### 12.4. Session Binding

Two requests by the same principal may not share the same session. Where tooling permits, attach protected session references, token issuance references, or auth correlation; **never store raw bearer tokens** just for matching.

### 12.5. Monitor Behavior After Successful Login

A normal-looking sign-in immediately followed by unusual OAuth app consent, bulk downloads, or MFA method changes elevates risk. Investigate by **activity chain**, not just a login history screen.

## 13. IdP, SSO, OIDC/SAML, and Login Anomalies

### 13.1. One Person, Multiple Sources Emitting Sign-In Logs

- **IdP:** user authentication, MFA, risk-based policy, token issuance.
- **Relying Party (RP):** receives OIDC/SAML responses, creates local sessions, maps roles.
- **Application local login:** can exist outside the IdP.
- **PAM/JIT:** privileged activation/authentication.
- **Cloud console/API:** federated sign-ins, role assumptions, token exchanges.

Never assume an IdP sign-in event means the RP app issued a session successfully, nor assume the RP shares the same issuer, tenant, or user ID.

### 13.2. OIDC ID Tokens Differ from Access Tokens

- **ID token:** asserts authentication to an OIDC client/RP in the proper flow.
- **Access token:** used by resource servers for authorization per audience/scope/profile.
- **Refresh token:** can request new tokens while valid.
- **Session cookie:** apps may maintain local sessions.

A token refresh or API call does not necessarily generate a **new interactive login**. Detectors should classify eventTypes and token flows to avoid false "login from new country" alerts when backends or proxies exchange tokens.

### 13.3. SAML/OIDC Account Mapping

If an RP uses unverified emails to link accounts instead of trusted issuer+subject, detectors can merge two identities or miss an account takeover path. Identity matching must obey federation contracts and namespaces.

### 13.4. MFA and Step-Up Policies

IdP MFA events should correlate with the right RP request/assurance. A user logging in with MFA does not mean every MFA-requiring action is permitted: resource-side RBAC/ABAC still applies. If an RP lacks the expected assurance signal, flag a context gap or policy violation per logging capabilities.

### 13.5. Session Fixation and Session Reuse

An RP retaining an anonymous session ID across authentication risks session fixation. This is often caught through session lifecycle audits or regression tests rather than IP-based login anomalies alone. Verify old IDs cannot access the authenticated principal.

### 13.6. SSO Logout and RP Sessions

A user disabled at the IdP after Leaver whose RP session remains unexpired may keep accessing apps depending on implementation. Monitoring needs both sign-in attempts **and** data-plane authorization/session activity post-cutoff.

## 14. Joiner–Mover–Leaver: Anomalies Must Understand Lifecycle State

### 14.1. Joiner: First Login May Be Entirely Valid

A new hire lacks device and IP history. Do not mark every first login dangerous. Use HRIS startDate, onboarding status, approved enrollment events, device registration, and expected app lists as trusted context.

A more useful detection is **successful login to a production app before active policy date**, rather than "new login."

### 14.2. Mover: New Behavior Must Be Checked Against New Rights

An employee transferring from Finance to Operations may begin using new apps and shifting schedules. Update baselines reasonably while checking:

- Were Finance permissions revoked by effectiveAt?
- Was there successful access to Finance resources post-Mover?
- Are group/role mappings stale?
- Are there new privileged roles lacking approval?
- Do old sessions/tokens still grant old rights?

A rare login to Finance post-Mover may matter more than a rare login to an approved Ops app.

### 14.3. Leaver: Classify Before and After Cutoff

~~~text
HRIS Leaver effectiveAt: 2026-11-23T10:00:00Z

09:59 successful login:
  Potentially valid regarding cutoff; check other policies

10:01 failed login at IdP:
  May prove effective IdP blocking

10:02 successful local SaaS login:
  Likely residual access if matching user/app and policy

10:03 API call with old token:
  Does not necessarily create a new interactive login,
  yet requires checking effective authorization
~~~

This is a simulated timeline distinguishing evidence types. **Do not automatically label a failed login a compromise**; the real concern may be successful access via another path.

### 14.4. Guests and Contractors

Guest identities may have effectiveAt per contract/sponsor rather than employee HRIS. Use corresponding authoritative sources, review sponsors, contract end dates, resource scopes, and guest local sessions.

### 14.5. Leaver Owner of a Service Identity

An engineer managing a workload departing does not mean the workload should stop. Monitoring should flag **human owners retaining vault/admin access** or orphan service principals, while avoiding auto-blocking legitimate production jobs solely because the owner became a Leaver.

### 14.6. Roles/Entitlements Increase Impact

A user in cloud-admin or finance-approver has a larger blast radius than a viewer. Correlate login anomalies with current effective RBAC/ABAC grants and policy versions, avoiding stale cached group lists that skew assessments.

## 15. Privileged Logins, PAM, and Break-Glass

### 15.1. Key Events

- Admin sign-in outside approved JIT activation windows.
- First-time privileged role assumption from an unapproved device/runtime.
- Unexpected break-glass/emergency account usage.
- Admin login failing expected MFA/assurance.
- Privileged session remaining active after role expiration.
- Service account performing anomalous human interactive login.
- Permission elevation immediately following a high-risk sign-in.

### 15.2. Break-Glass Has a Different Baseline from Normal Accounts

Emergency accounts are rarely used. That does not mean every use is an attack: it may be an operational incident. Yet it requires high-priority alerts, approval/incident references, dual control when required by policy, time-bounded sessions, and post-reviews.

### 15.3. JIT/PAM Does Not Replace Event Monitoring

A valid privilege activation can still be misused afterward. Monitor role assumptions, privileged actions, session recordings/metadata where appropriate, and resource authorization decisions. Never store raw credentials in audits just for investigative convenience.

### 15.4. False Positive Rates Must Match Impact

A false positive blocking break-glass during an outage can have severe consequences. Design escalation paths, controlled audited human overrides, without exempting emergency accounts completely from monitoring.

## 16. Non-Human Accounts and Service/Workload Login Anomalies

**Non-human identities** like service principals, integration accounts, CI/CD bots, and managed identities authenticate differently from humans. Detectors must classify principalType.

### 16.1. Notable NHI Signals

| Signal | Possible Risk | Check |
|---|---|---|
| Client credentials from odd runtime | Secret used outside intended app | Allowed workload/host/network |
| STS token issuance outside deployment window | Job/trust abused | Issuer/subject/audience |
| Service principal calls unusual app | Lateral movement/role creep | Resource audience and grants |
| Old service key still used after rotation | Residual credential | Key ID/status and timeline |
| Token issuance after service retirement | Trust unrevoked | Registry, policy, STS logs |
| CI identity from unapproved repo/branch | Overly broad federation trust | Trusted subject claims |
| Interactive login using technical user | Misused identity or credential abuse | Vendor capability, exception |
| API key used cross-tenant | Tenant isolation failure | Principal/tenant/resource check |

### 16.2. Do Not Apply Impossible Travel to Every Service

M2M tokens issued in different cloud regions or egress IPs can be normal operation. NHI baselines should rest on **workload identity, deployment region, namespace, trusted issuer/subject, client grants, expected audience/resource, and schedules** rather than human physical travel.

### 16.3. Credential Rotation and Owners

When an old key is still used outside the overlap window, raise an alert yet verify whether an app still depends on it or if compromise occurred. Rotating credentials does not revoke roles; principal grants must still be reviewed.

### 16.4. Privileged SCIM Connectors

A SCIM provisioning connector can disable users or add groups, so connector login/token anomalies warrant severity aligned with privileged actions. Distinguish legitimate migrations from secrets used in odd locations.

### 16.5. Service Leaver

When a service retires, monitoring can flag any new token issuance, active credential use, or resource access post-effectiveAt. This may evidence residual non-human access; run target readback and verify dependencies before termination.

## 17. Sessions, Tokens, and Post-Login Authorization

A successful login is not the finish line. Attackers can:

- Use a stolen session cookie instead of logging in anew.
- Use an access token issued before the account was disabled.
- Add an OAuth consent or refresh token.
- Mint API keys/long-lived credentials from existing rights.
- Exploit direct resource ACLs outside IdP groups.
- Send data-plane requests from a trusted workload.

### 17.1. Separate Three Questions

1. **Authentication:** which principal authenticated, and when?
2. **Session/token:** which artifacts remain usable, and what are their lifetimes?
3. **Authorization:** which actions/resources remain accepted under current policy?

A detection counting only sign-ins cannot fully answer the last two.

### 17.2. Token Audience and Issuer

Resource APIs must validate tokens against their profiles, including issuer, audience, signature/introspection, lifetime, and authorization context. Validly issued tokens do not automatically authorize every resource/tenant.

### 17.3. Post-Revoke Monitoring

After Leaver or grant REVOKE, track target access outcomes. A denied request can show a control working, while a permitted sensitive action post-cutoff requires investigation. Yet never conclude the whole system is safe from a single endpoint returning 403.

### 17.4. Session Revocation Is Not Necessarily Instantaneous

IdP sessions, RP sessions, OAuth refresh/access tokens, PAM activations, and local API keys have different lifecycles. If a provider cannot immediately revoke issued tokens, document the risk window and compensating measures per policy.

## 18. Tuning Alerts and Handling False Positives

Generating too many low-value alerts causes analysts to miss critical signals or automate disruptive responses.

### 18.1. Common Noise Sources

- Approved travel and changing time zones.
- New laptop/enrollment.
- VPN/SASE cloud egress.
- Shift workers, on-call, emergency response.
- Scheduled batch logins and machine clients.
- Password rotations causing client retries.
- Synthetic probes, authorized penetration tests.
- Duplicated/out-of-order sign-in events.
- IdP vs RP log duplication.
- Missing trusted identity mappings.

### 18.2. Tuning Should Not Mean Simply Deleting Rules

Options:

1. Enrich context with approved travel, registered devices, JML, and work schedules.
2. Normalize sign-in types (interactive vs non-interactive).
3. Deduplicate by request ID.
4. Vary thresholds by risk tier and peer group.
5. Combine multiple independent signals instead of single-IP anomalies.
6. Apply approved suppressions with scope and expiry.
7. Separate report-only vs enforce modes for testing rules.
8. Record analyst dispositions/feedback and track model quality.

### 18.3. False Positive vs False Negative Is a Trade-Off

Increasing sensitivity catches more cases yet raises false positives. Lowering alert volume via overly high thresholds risks missing compromises. Measure per use case/risk tier rather than optimizing one global metric.

### 18.4. Fairness and Privacy

Night-shift, remote, international employees, or users of assistive tech may trigger more anomaly flags. Avoid turning behavioral signals into judgments of character, performance, or sensitive traits; limit use cases to security, access, and disclosed policies.

### 18.5. Audited Feedback Loops

When analysts mark BENIGN_TRAVEL or CONFIRMED_COMPROMISE, store reason/evidence, decision-maker, detector version, and suppression validity. Never let unauthorized feedback modify policies or place accounts on permanent allowlists.

## 19. Structured Login Log and Alert Examples

Monitoring systems should separate **raw events**, **normalized events**, and **detector outputs**. Below are simulated illustrative schemas; each IdP/vendor has different APIs and fields.

### 19.1. Normalized Sign-In Event

~~~json
{
  "eventId": "signin-evt-2841",
  "schemaVersion": "1.0",
  "eventType": "INTERACTIVE_SIGN_IN",
  "eventTime": "2026-11-23T02:15:10Z",
  "ingestedAt": "2026-11-23T02:15:12Z",
  "identity": {
    "principalId": "employee-1042",
    "principalType": "HUMAN",
    "identitySource": "corporate-idp",
    "tenantId": "tenant-a",
    "lifecycleStatus": "ACTIVE",
    "lifecycleVersion": 107
  },
  "application": {
    "appId": "finance-portal",
    "protocol": "OIDC",
    "authRequestRef": "auth-request-472"
  },
  "authentication": {
    "outcome": "SUCCESS",
    "method": "PASSWORD_PLUS_MFA",
    "mfaResult": "APPROVED",
    "assurance": "provider-defined"
  },
  "network": {
    "clientIp": "203.0.113.42",
    "networkClassification": "UNCLASSIFIED",
    "geoRegion": "illustrative-region",
    "geoConfidence": "LOW"
  },
  "device": {
    "trustedDeviceRef": "device-new-8",
    "managed": "UNKNOWN",
    "knownForPrincipal": false
  },
  "correlationId": "auth-flow-2841"
}
~~~

IP **203.0.113.42** belongs to a documentation example range; it does not represent a real user. One such event cannot confirm account takeover.

### 19.2. Corresponding Alert

~~~json
{
  "alertId": "alert-login-2841",
  "detectorId": "correlated-login-risk-v3",
  "detectorVersion": "3.4.0",
  "principalRef": "employee-1042",
  "tenantId": "tenant-a",
  "riskTier": "HIGH",
  "riskScore": 72,
  "confidence": "MEDIUM",
  "status": "PENDING_TRIAGE",
  "signals": [
    {"code": "UNFAMILIAR_DEVICE", "eventRef": "signin-evt-2841"},
    {"code": "MFA_DENIAL_BURST", "eventRef": "mfa-window-010"},
    {"code": "SENSITIVE_APP", "eventRef": "app-catalog-finance"}
  ],
  "policy": {
    "id": "signin-risk-policy",
    "version": "7"
  },
  "recommendedAction": "STEP_UP_AND_ANALYST_REVIEW",
  "evidenceRefs": ["evidence/login-case-2841"],
  "createdAt": "2026-11-23T02:15:13Z",
  "correlationId": "auth-flow-2841"
}
~~~

Score 72 and the recommended action are **illustrative values**. Production requires policy owners, calibration, threshold tests, and handling of legitimate device or authentication disruptions.

### 19.3. Triage Outcome Recorded Separately

~~~json
{
  "caseId": "login-case-2841",
  "alertId": "alert-login-2841",
  "triageOutcome": "BENIGN_APPROVED_DEVICE_MIGRATION",
  "reviewerRole": "SOC_ANALYST",
  "decisionTime": "2026-11-23T02:25:00Z",
  "verificationMethod": "TRUSTED_OUT_OF_BAND",
  "incidentRequired": false,
  "controlChanges": [],
  "notesRef": "case-notes/2841"
}
~~~

Do not include passwords, MFA OTPs, raw session cookies, or full personal documents in notes. Triage outcomes must not automatically add permanent allowlists.

### 19.4. Audit Provenance

A JSON event matching a schema is not automatically trustworthy. Pipelines must authenticate producers, prevent source-level duplicates/replays, verify principal/tenant mappings, and preserve source/ingestion metadata. Client-supplied fields must be marked untrusted.

## 20. Illustrative Detection and Response Policy

### 20.1. Simulated Policy YAML

~~~yaml
loginAnomalyPolicy:
  policyId: signin-risk-policy
  version: "7"
  scope:
    principalTypes: [HUMAN, PRIVILEGED_HUMAN]
    targetApplications: [finance-portal, admin-console]
  dataQuality:
    requireTrustedPrincipalMapping: true
    missingDeviceState: UNKNOWN
    rejectUntrustedForwardedIp: true
  detectors:
    - id: mfa-denial-burst
      signal: MANY_MFA_DENIALS_SAME_PRINCIPAL
      correlateWithinSeconds: 300
    - id: unfamiliar-device-with-sensitive-app
      signals: [UNFAMILIAR_DEVICE, SENSITIVE_APP]
      correlateWithinSeconds: 600
    - id: post-leaver-interactive-success
      signal: LOGIN_SUCCESS_AFTER_LIFECYCLE_CUTOFF
      deterministicPolicyCheck: true
  response:
    low: AUDIT
    medium: STEP_UP_MFA
    high: ANALYST_TRIAGE_AND_CONTAINMENT
  controls:
    suppressionRequiresOwnerAndExpiry: true
    evidenceWithoutRawTokens: true
    doNotAutomaticallyBlockEmergencyAccounts: true
~~~

This is an **instructional policy**, not a schema supported by a specific IdP or SIEM. Seconds and risk-band mappings must be calibrated to actual use cases and data; never copy/paste straight into production.

### 20.2. Separate Rules by Principal Type

HUMAN uses device familiarity, MFA, and work patterns. NHI requires workload proof, issuer, subject, audience, runtime, and key issuance. A YAML rule like "unfamiliar country IP" should not apply identically to browser users and CI/CD service principals.

### 20.3. Enforce vs Report-Only

When adding a new rule, run it in report-only mode to measure false positives, baselines, and user experience. Move to enforce once detection quality, exception paths, and owners are verified; for clear compromise signs/severe policy violations, rely on active controls rather than waiting on a model.

### 20.4. Policy Versions and Audits

Every alert should indicate ruleVersion, policyVersion, feature data quality, and response. When rules change, keep history to explain why the same event produced different outcomes at two points in time.

## 21. Pseudocode: Correlating and Evaluating Login Anomalies

### 21.1. Design-Level Detection Flow

~~~text
function evaluateLoginEvent(rawEvent):
    event = trustedIngestion.validateAndNormalize(rawEvent)

    if event is INVALID:
        quarantineWithReason(rawEvent.reference)
        return NO_DECISION

    principal = trustedIdentityCatalog.find(
        event.issuer,
        event.tenant,
        event.immutablePrincipalId
    )

    if principal is UNKNOWN:
        emitIdentityMappingGap(event)
        return NEEDS_ENRICHMENT

    if event.eventId already processed:
        recordDeduplication(event.reference)
        return ALREADY_PROCESSED

    if event.type is NON_INTERACTIVE_WORKLOAD:
        return evaluateWorkloadSignals(event, principal)

    baseline = getVersionedBaseline(principal, event.appId)
    device = getTrustedDeviceContext(event.deviceRef)
    recentMfa = correlateMfaByAuthenticatedRequest(event)
    sensitiveActions = correlateAppEventsByTrustedSession(event)

    signals = detectIndependentSignals(
        event, baseline, device, recentMfa, sensitiveActions
    )

    lifecycleViolation = evaluateLifecyclePolicy(
        principal.status,
        principal.effectiveAt,
        principal.sourceVersion,
        event.eventTime,
        event.outcome
    )

    if lifecycleViolation is VERIFIED:
        emitHighPriorityCaseWithEvidence(event, signals)
        return POLICY_ESCALATION

    score = calibratedRiskScore(signals, principal.riskTier)
    confidence = assessSignalQuality(signals, event.dataQuality)

    action = policy.chooseResponse(score, confidence, principal)

    recordDecisionWithoutSecrets(
        event.reference, signals, score, confidence, action
    )
    return action
~~~

Pseudocode cannot guarantee exactly-once processing, identity mapping quality, or IdP orchestration. Production systems need concurrency guards, retry handling, durable outboxes, versioning, and approvals for sensitive remediation.

### 21.2. When Events Lack Data

If IP is missing or device state is UNKNOWN, the detector can emit a DATA_GAP signal and lower confidence. Never equate unknown country = foreign attacker or unknown device = untrusted device in absolute terms.

### 21.3. Denied Sign-In Events

A denied login after Leaver evidences an access attempt yet may show controls working. Do not mark it as successful residual access; store both policyDecision and observedOutcome.

### 21.4. Out-of-Order Processing Risks

If a Leaver event with version=109 processes before a late Mover event with version=108, do not allow login context to "revert" to ACTIVE. Use authoritative current lifecycle state and version guards.

### 21.5. Correlation Must Respect Tenants

Never merge identities with matching emails across two tenants into one principal, nor treat a shared NAT IP as a single attacker. Honor namespaces and verified evidence relationships.

## 22. Java: A Minimal Signal Evaluator

This snippet illustrates separating **risk features** from **triage conclusions**. It is not a complete compromise detection system and does not enforce network blocks.

~~~java
import java.time.Instant;
import java.util.Objects;

record SignInObservation(
        String principalId,
        String tenantId,
        Instant occurredAt,
        boolean loginSucceeded,
        boolean unfamiliarDevice,
        boolean mfaDenialBurst,
        boolean sensitiveApp,
        boolean lifecycleInactiveAtEvent
) {}

record LoginRiskResult(
        int score,
        String tier,
        boolean deterministicLifecycleViolation
) {}

final class LoginRiskEvaluator {

    static LoginRiskResult evaluate(SignInObservation event) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.principalId(), "principalId");
        Objects.requireNonNull(event.tenantId(), "tenantId");
        Objects.requireNonNull(event.occurredAt(), "occurredAt");

        if (!event.loginSucceeded()) {
            return new LoginRiskResult(0, "EVALUATE_FAILURE_PATTERN", false);
        }

        // Weights are illustrative, not production-calibrated.
        int score = 0;

        if (event.unfamiliarDevice()) score += 15;
        if (event.mfaDenialBurst()) score += 25;
        if (event.sensitiveApp()) score += 20;

        if (event.lifecycleInactiveAtEvent()) {
            // A policy violation must not be erased by a low score.
            return new LoginRiskResult(100, "POLICY_ESCALATION", true);
        }

        score = Math.min(100, score);
        String tier = score >= 60 ? "HIGH"
                : score >= 30 ? "MEDIUM" : "LOW";

        return new LoginRiskResult(score, tier, false);
    }
}
~~~

Booleans **must come from verified detectors and authoritative context**; never accept arbitrary flags from frontends. A HIGH value does not prove an attacker: the event must flow through policy/analyst response. Production must handle UNKNOWN, confidence, duplicate features, rule versions, device trust, token types, action risk, and privacy.

### 22.1. Why Is IP Not Stored in This Java Snippet?

The code aims to illustrate signal aggregation. IP, issuer, and device metadata belong in ingestion normalization and dedicated detectors; never let an unverified IP string make the final decision.

### 22.2. Why Does a Failed Login Yield Score 0?

The code intentionally **does not score an isolated failed login**; it returns EVALUATE_FAILURE_PATTERN so password spray/MFA denial systems evaluate across windows. In real systems, failed events must be stored, correlated, and detected appropriately—not ignored.

### 22.3. Never Use a Client-Supplied lifecycleInactiveAtEvent Boolean

This value must be computed from authoritative status and effectiveAt, policy version, and verified eventTime. Accepting a field sent by an external request lets attackers alter it to lower risk.

## 23. SQL: Detecting Anomalous Login Patterns

PostgreSQL read-model examples using table `normalized_signins` with one row per event, containing `event_time`, `principal_id`, `tenant_id`, `client_ip`, `outcome`, `app_id`, `is_interactive`, and `is_privileged`. Illustrative syntax must be adapted to real schemas/retention.

### 23.1. Multiple Accounts Failing from One IP in a Window

~~~sql
SELECT
    tenant_id,
    client_ip,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT principal_id) AS distinct_principals
FROM normalized_signins
WHERE event_time >= :windowStart
  AND event_time < :windowEnd
  AND outcome = 'FAILURE'
  AND is_interactive = TRUE
  AND tenant_id = :authorizedTenantId
GROUP BY tenant_id, client_ip
HAVING COUNT(DISTINCT principal_id) >= :minDistinctUsers
ORDER BY distinct_principals DESC;
~~~

This is a **candidate password spray signal**, not proof of successful brute force or a single actor since the IP could be NAT/proxy. Distributed attacks require multi-source correlation.

### 23.2. Successful Privileged Sign-Ins from New Clients

Assuming the table holds feature `known_device` computed from trusted data sources:

~~~sql
SELECT
    principal_id,
    app_id,
    event_time,
    correlation_id,
    detector_version
FROM normalized_signins
WHERE outcome = 'SUCCESS'
  AND is_privileged = TRUE
  AND known_device = FALSE
  AND event_time >= :windowStart
  AND event_time < :windowEnd
  AND tenant_id = :authorizedTenantId
ORDER BY event_time DESC;
~~~

Do not infer `known_device = FALSE` from NULL/UNKNOWN; missing telemetry requires separate logic.

### 23.3. Sign-In After Leaver Cutoff

Assuming table `authoritative_identity_lifecycle` holds complete current event-sourced projections per principal and tenant:

~~~sql
SELECT
    s.principal_id,
    s.app_id,
    s.event_time,
    s.outcome,
    l.effective_at,
    l.status,
    s.correlation_id
FROM normalized_signins s
JOIN authoritative_identity_lifecycle l
  ON s.principal_id = l.principal_id
 AND s.tenant_id = l.tenant_id
WHERE l.status = 'LEAVER'
  AND s.event_time >= l.effective_at
  AND s.event_time >= :windowStart
  AND s.event_time < :windowEnd
  AND s.tenant_id = :authorizedTenantId;
~~~

This query produces **review candidates**: a current-status projection may not reconstruct lifecycle **as-of** historical events; production should join on temporal validity intervals, sourceVersion, and trusted mappings. Distinguish SUCCESS from FAILURE before concluding residual access.

### 23.4. Avoid Confusing Attempt Counts with User Counts

`COUNT(*)` counts events; `COUNT(DISTINCT principal_id)` counts principals in scope. One user making 100 attempts from a shared proxy differs from 100 users making one attempt each; dashboards should display both.

### 23.5. Not Every Event Is an Interactive Login

Token refreshes/STS issuances may originate from different cloud IPs. Never reuse human browser impossible-travel queries without accurately filtering eventType and authentication context.

## 24. Triage Playbook: From Alert to Evidence

### 24.1. Alert Intake

The analyst gathers alert ID, principal ID, app, risk tier, eventTime, detector version, signals, source confidence, and case history. Verify events come from trusted sources to avoid investigating spoofed fields.

### 24.2. Check Identity and JML

- Is the identity an employee, contractor, guest, or workload?
- What are status/effectiveAt/current roles in HRIS/IAM?
- Are there approvals for travel, Mover, JIT, or emergency access?
- Are owner and contacts up to date?
- Was there a recent access request/role grant prior to the anomaly?
- Does the account have a history of compromise or related alerts?

### 24.3. Inspect Authentication Details

- Succeeded, failed, or blocked?
- Interactive, legacy, token refresh, or service client auth?
- MFA challenges/denials/approvals and assurance?
- Registered/managed/unknown device?
- IP classification, proxy/VPN, geo confidence?
- RP/IdP correlation and token issuance?

### 24.4. Check Post-Authentication Activity

- Were there admin role activations or permission changes?
- Were there exports/downloads, logins to new apps, or unusual API accesses?
- Which sessions/tokens remain active, and can they be revoked?
- Were consent grants, new credentials, or secondary accesses created?
- Does similar behavior appear on other identities from the same source?

### 24.5. Verify the User via a Trusted Channel

If contacting the user, use a verified internal channel; never reply to suspicious emails/chats in the event, and never ask for passwords/OTPs/push approvals as proof. Limit shared information and protect privacy.

### 24.6. Classify Outcomes

| Disposition | Meaning | Action |
|---|---|---|
| BENIGN_EXPECTED | Valid behavior with context | Close case with evidence, scoped tuning |
| BENIGN_ENVIRONMENT_CHANGE | Valid VPN/device/migration | Adjust baseline after approval |
| SUSPICIOUS_UNCONFIRMED | Strong signal yet insufficient proof to conclude | Risk-based step-up/containment, continue investigating |
| CONFIRMED_POLICY_VIOLATION | Violates authoritative control | Remediate, open audit finding if appropriate |
| CONFIRMED_COMPROMISE | Evidence of takeover | Incident response |
| DATA_INSUFFICIENT | Missing logs/mappings | Fix telemetry, retain trace |
| FALSE_ALERT_RULE_ERROR | Faulty detector or schema | Fix rule and add regression tests |

### 24.7. Ensure Analysts Cannot Delete Evidence

Case disposition must include actor, timestamp, evidenceRef, policy version, reason, and triage result. A false positive does not justify deleting historical raw events or disabling all future alerts for a user.

## 25. Risk-Based Incident Response and Containment

When anomalies accompany compromise evidence or critical usable permissions, immediate action may be necessary without waiting for the next access review cycle.

### 25.1. Possible Steps

1. Verify scope of events, principals/tenants, and resources.
2. Identify related user sessions, OAuth clients, API keys, and privileged roles.
3. Apply appropriate containment policy: block logins, revoke sessions/refresh tokens, disable grants/credentials.
4. Handle issued access tokens per resource server capabilities and SLA.
5. Reset/rotate compromised credentials via approved processes.
6. Monitor secondary identities, OAuth consents, service principals, and sharing.
7. Collect/preserve audit logs, request correlations, and owner decisions.
8. Restore identity and legitimate permissions with verification.
9. Monitor for repeated anomalies and verify effective closure.
10. Feed back to detectors, document root cause, and address findings if control deficiencies exist.

### 25.2. Not Every Alert Requires Disabling the User

Blocking a critical account or SCIM connector can cause outages. Base decisions on severity, confidence, compromise evidence, held privileges, and escalation paths. Medium risk may use step-up/re-auth; verified high-risk compromise may require immediate containment per policy.

### 25.3. Token Revocation Does Not Mean All Data-Plane Requests Are Blocked

Self-contained access tokens may still be accepted by resource servers until expiration if online revocation/entitlement checks are absent. Record residual windows and apply compensating controls when needed; never report "all access revoked" from IdP disable alone.

### 25.4. Recovery with SoD and Audit

When reopening an account after a false positive/incident, never restore all old roles without verifying business need, JML effective status, and entitlement validity. Record owner approval, restore timestamp, allowed sessions, and target readback.

### 25.5. Link to Identity Audit Findings

If root cause reveals RP sessions were not terminated after Leaver or SCIM group mappings were incomplete, an audit finding may arise with criteria–condition–cause–risk–corrective action. Incident response handles immediate urgency; audit CAPA addresses long-term root causes.

## 26. Case Study: Finance Portal Login Anomaly After MFA Denials

### 26.1. Context

An organization uses HRIS, IdP, Finance Portal via OIDC, MFA, EDR/MDM, and SIEM. Employee U belongs to `finance.viewer` and handles certain reports; exporting sensitive documents requires additional policy controls.

One morning, the system records multiple rejected MFA challenges followed by a successful login on a new browser. The analyst must distinguish **a user switching devices** from **compromised credentials or social engineering**.

### 26.2. Simulated Timeline

| Time (UTC+07:00) | Source | Event | Observation |
|---|---|---|---|
| 09:00 | IdP | Login success on familiar managed laptop | Normal baseline |
| 09:02 | MFA | 4 push challenges denied | MFA fatigue signal |
| 09:03 | IdP | Login success on unseen client | Must inspect device/source |
| 09:03 | Identity registry | User U is ACTIVE | No Leaver violation |
| 09:04 | RP | New local session created | Verify auth/session binding |
| 09:05 | Finance Portal | Request to export sensitive report | Resource impact rises |
| 09:06 | SIEM | Correlated login alert HIGH | Case, not confirmed compromise yet |
| 09:07 | SOC | Step-up/temporary containment per policy | Reduce risk |
| 09:12 | User verification | User denies new session via trusted internal channel | Notable evidence |
| 09:15 | Incident workflow | Suspected compromise, revoke sessions/credentials | Per runbook |
| 09:25 | Resource API | Export permission via suspect session denied | Concrete containment evidence |

All timestamps serve instructional purposes, not real events or endorsement of any single mandatory method.

### 26.3. Why Must Signals Be Combined?

- A new browser: could be legitimate.
- A few MFA denials: could be user error.
- Successful sign-in right after burst: increases suspicion.
- Sensitive export request: increases impact.
- User denies activity via trusted channel: increases confidence.
- Target deny after revoke: helps verify containment at the tested endpoint.

Never ignore potential missing logs or sessions created via other flows; cross-check authentication request IDs and sessions.

### 26.4. Alternate Scenario: False Positive Due to New Device

If the user enrolled a new device via MDM with an approved support ticket, the new browser and MFA retries may be a valid migration. The analyst may close as BENIGN_ENVIRONMENT_CHANGE after verification, **without creating a permanent allowlist** for all future sign-ins.

### 26.5. Connection to Mover and Current Rights

If the user recently changed teams, the detector must check whether `finance.export` is still valid. A successful login on a familiar device can still lead to **residual authorization** if old roles were not removed; that is distinct from a pure login anomaly.

### 26.6. Connection to Leaver

If the same user became a Leaver before 09:00, a new successful login is a far more severe signal, requiring checks of identity ID, target app, login type, and effectiveAt. An API request using an old token may generate no new sign-in event, so never rely solely on the IdP dashboard.

### 26.7. How Should the Case Close?

- Clear disposition and evidence, not just "alert closed."
- If confirmed compromise, incident response, affected sessions/tokens, and action history.
- Verified blocking of targeted permissions at in-scope targets.
- Telemetry gaps documented; do not assume 100% coverage.
- Root-cause-based tuning, without loosening rules merely to avoid alerts.

## 27. Measuring Detector Quality and Operations

Monitoring teams must know not only how many alerts are generated, but whether detectors **catch accurately, prioritize properly, and genuinely reduce risk**.

### 27.1. Key Metrics

| Metric | Meaning | Limitation |
|---|---|---|
| Alerts per 1,000 sign-ins | Alert load relative to volume | Does not prove quality |
| True positive rate / recall | Share of labeled bad scenarios detected | Ground truth labels are often incomplete |
| Precision | Share of alerts truly valuable/accurate per labels | Depends on triage consistency |
| False positive rate | Share of benign events flagged | Needs labeled benign samples |
| False negative analysis | Missed incidents | Needs incident retrospectives |
| Mean time to detect (MTTD) | Time from event to detection | Clocks/source coverage must be accurate |
| Mean time to triage | Time until analyst determines disposition | Not equivalent to resolution |
| Mean time to contain | Time to evidenced containment | Not synonymous with root cause resolved |
| Alert fatigue | Backlog and noisy case volume | Not raw alert count alone |
| Source coverage | How many apps/protocols emit logs | Missing sources create blind spots |
| Pipeline lag | Event ingestion and enrichment latency | Events can arrive late |
| Suppression aging | Overdue rule exceptions | Silent blind spots |
| Post-Leaver success count | Successful auths violating cutoff | Requires identity mapping/effectiveAt |
| Critical principal anomaly rate | High-risk tiers showing signals | Missing denominator misleads |
| Model/data drift | Baseline shifts over time | Do not treat all drift as attack |

### 27.2. Precision and Recall

With **reliably labeled** events/cases, common formulas are:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
~~~

TP, FP, FN, and TN require clear definitions and populations. Without labels for missed scenarios, accurate recall cannot be reported from triaged alerts alone.

### 27.3. Caution with Baseline Labels

A BENIGN case verified by a user is a better label than defaulting every non-incident alert to false positive. An incident discovered via another source helps find false negatives. Audit documentation must retain the labeling methodology.

### 27.4. Time-to-Detect Differs from Time-to-Ingest

An event occurs at 09:00, pipeline ingests at 09:04, alert fires at 09:06, analyst triages at 09:15:

~~~text
Ingestion lag: 4 minutes
Detection latency from event: 6 minutes
Triage latency from alert: 9 minutes
~~~

This example highlights the distinction. Target durations must be set by policy/SLO per risk tier; never invent a universal threshold.

### 27.5. Backtesting and Policy Tuning

When changing thresholds or adding detectors, replay against sanitized historical datasets to observe precision/recall, impact across user groups, and incidents. Never leak future data into baselines when evaluating chronologically.

### 27.6. Do Not Optimize for Decreasing Alert Counts

Fewer alerts may stem from an improved detector **or** a lost IdP log source. Track ingestion coverage and safe synthetic test events before claiming improved quality.

## 28. Login Anomaly Test Matrix

| Test Case | Expected Outcome |
|---|---|
| Familiar user logs in from managed device | Low risk if no other signals present |
| New Joiner logs in on issued device | Cold-start context, no auto high risk |
| Unfamiliar browser with approved enrollment | Explainable via triage/context |
| VPN changes geo in short interval | Do not conclude impossible physical travel |
| Two distant geo IPs, differing confidence | Risk depends on quality/correlation |
| Shared corporate NAT with multiple failures | Do not assume single attacker |
| One IP probes multiple accounts | Password spray candidate alert |
| Distributed credential stuffing | Correlate beyond single-IP rules |
| Single mistyped password by user | Not automatically an incident |
| MFA denial burst without success | Investigate fatigue/DoS per policy |
| MFA denial burst followed by success | Elevate risk, correlate exact request |
| MDM compliant device yet user denies activity | Do not auto-dismiss for being managed |
| Admin login outside JIT window | Alert/policy response per privileged risk |
| Break-glass used in valid incident | Alert + approval check, avoid outage |
| Retired identity interactive sign-in success | Escalate, inspect cutoff and target mapping |
| Leaver login failed due to block | Do not record as successful residual access |
| Old access token used post-Leaver | Token/access monitoring, do not mistake for new login |
| Local SaaS session active after IdP disable | Data-plane residual access alert |
| Mover uses newly granted app | Baseline/context updated |
| Mover still uses old Finance role | Authorization residual finding |
| Service token from approved new deployment | Verify migration before blocking |
| Service token issuance after retirement | High-priority NHI anomaly |
| CI workload changes to unapproved repo/branch | Trust subject violation |
| Technical user performs interactive login | Review vendor exception/principal type |
| Token refresh logged as sign-in | Must not trigger false human impossible-travel alert |
| Duplicated OIDC callback logs | Deduplicate by request ID/issuer |
| SAML external subject matches internal email | Namespace mapping prevents wrong merge |
| Client sends fake X-Forwarded-For | Use trusted proxy chain only |
| Late/out-of-order events | Correlate by eventTime/version, update case |
| Geo field UNKNOWN | Low confidence, not automatically malicious |
| Missing device ID | UNKNOWN, do not force managed=false |
| New rule runs report-only | Do not block, still log outcomes |
| Suppression expires | Re-emit signal and alert if conditions met |
| Feedback CONFIRMED_COMPROMISE | Never use as benign baseline |
| Analyst closes BENIGN_TRAVEL | Record evidence and expiry scope if suppressed |
| Cross-tenant correlation | Do not join two identities erroneously |
| IdP log pipeline down | Source health alert fires |
| Alert payload contains raw token | Test fails, remediate data protection |
| API resource denies after revoke | Evidence matches exact scope |
| Another API still allows old permissions | Do not report full verified closure |
| SOC triage uses untrusted channel | Block flow/flag verification risk |
| Detector score inflated by overlapping features | Requires dependency/correlation adjustment |
| Dashboard lacks ground truth | Do not publish false precision/recall |
| Synthetic test account | Must not impact production improperly |

### 28.1. Rule Testing and Pipeline Testing

A detector may have sound logic yet receive zero logs from an app. Testing needs two layers: **detection semantics** and **end-to-end producer→ingestion→alert→response→audit**.

### 28.2. Test False Positives Alongside Negative Cases

Use legitimate scenarios: approved travel, on-call, new device, password reset, SSO migration, multi-region workloads. Concurrently test simulated real-risk cases: post-Leaver login success, MFA denial burst + new session, unapproved privileged access.

### 28.3. Test Using Safe Principals

Use only test identities, reserved test IP ranges, authorized environments, and scheduled tests with owners. Never attempt thousands of password guesses against production to "test password spray" without authorization.

## 29. Common Misconceptions

**"Login in a foreign country is definitely an attacker."** IP-based geo may reflect VPNs/proxies.

**"Impossible travel is always physical proof."** IP egress and geolocation do not measure exact human location.

**"One login failure is a brute-force attack."** Patterns and context are needed.

**"Only failed logins are dangerous."** Stolen credentials can log in successfully.

**"With MFA enabled, account takeover is impossible."** MFA fatigue, recovery abuse, and token/session misuse still require management.

**"Trusted device means every session is safe."** Devices can be compromised; policies also depend on actor/action.

**"Client ID is a secret; seeing a different client ID is an attack."** Client IDs are usually identifiers; understand flows and trust.

**"SSO success proves the SaaS role is right."** Authentication does not replace authorization.

**"Blocking the IdP ends every RP session immediately."** Not by default; separate session/token controls are needed.

**"No login after Leaver means no access remains."** Old tokens or local sessions may persist.

**"A service account appearing in two cloud regions is impossible travel."** Machines lack human physical travel constraints.

**"Admin role means every alert must auto-block."** Requires policy, confidence, and emergency access paths.

**"Alert score 90 proves compromise."** A score is a model output, not identity proof of an attacker.

**"Raising thresholds to reduce alerts is optimal."** It risks missing incidents.

**"One IP equals one person."** NAT, proxies, and shared egress services invalidate that assumption.

**"Seeing no anomalies means safe."** Logs or detector coverage may be missing.

**"Anomalies are the user's fault."** Detection protects access, not personal judgment.

**"Just ask the user to read the OTP to verify."** That weakens MFA and must never be used.

**"One HTTP 403 after revoke means all permissions are gone."** It only proves the outcome for one endpoint/scope.

**"Once an alert is closed, evidence no longer needs keeping."** Audits/incident reviews require history and retention per policy.

## 30. Self-Assessment Exercises

### A. Impossible Travel Caused by Corporate VPN

Two sign-ins from IP geolocations thousands of kilometers apart within 15 minutes, yet the user is on the same managed laptop and VPN egress just switched.

**Analysis:** Likely a false positive. Check trusted device continuity, VPN/network classification, IP geo confidence, and other actions before asserting compromise.

### B. MFA Fatigue Followed by Successful Login

A user receives many push notifications, mostly denied, followed by an approval from a new client.

**Analysis:** Correlate by auth request, MFA details, and resource activity; triage via a trusted channel. Containment may be needed if evidence is strong; do not label an attack by count alone.

### C. Leaver Still Accessing SaaS

HRIS Leaver effectiveAt 17:00, IdP blocks new sign-ins, yet a Finance SaaS session still allows exports at 17:20.

**Analysis:** This is a residual application session/authorization path. Investigate the target, revoke sessions per policy, and review deprovisioning control deficiencies; IdP login anomaly detection alone misses this.

### D. Mover Begins Using a New Application

An employee transfers teams and logs into the Ops dashboard for the first time with a familiar device and approved entitlements.

**Analysis:** The new app is an expected, valid anomaly; use the trusted Mover event. Concurrently verify old Finance roles were removed.

### E. CI Token from a New Cloud Region

A managed build runner shifts regions per a planned migration; token issuance logs show an unfamiliar IP.

**Analysis:** Use workload principal baselines, issuer/subject/audience, CI repository/branch/environment, and deployment approvals; never apply human impossible travel.

### F. Production-Admin Logs In from New Browser

A high-risk alert fires, yet a production incident is underway and privileged activation is PAM-approved.

**Analysis:** Verify JIT/incident reference, strong authentication, and session scope. Audit thoroughly while avoiding auto-blocks that break emergency response if policy forbids.

### G. Dashboard Suddenly Shows 0 Alerts

That same day, the OIDC sign-in log pipeline disconnected.

**Analysis:** Do not conclude security posture improved. Monitor source heartbeats, ingestion lag, dropped events, and recovery/backfill.

### H. Token Refresh Simulates a New Login

An OAuth client refreshes tokens via a backend in another region; analytics treats it as an interactive login and flags geolocation.

**Analysis:** Separate grantType/token flows from interactive sign-ins; add RP/AS correlation prior to running impossible-travel detection.

### I. False-Positive Alert Suppressed Forever

An admin travels once, and an analyst permanently allowlists all logins for that account.

**Analysis:** Overly broad. Suppress only the specific signal within the approved timeframe, track expiry, and keep detecting other signals.

## 31. Login Anomaly Monitoring Implementation Checklist

1. **Identity scope:** are employees, contractors, guests, and workloads classified?
2. **Sources:** are IdP, local login, RP, PAM, token, and application audits complete?
3. **Producer trust:** are event sources authenticated, preventing client spoofing?
4. **Schema:** are eventType, outcome, eventTime, principal, and tenant clear?
5. **Mapping:** immutable ID + issuer/source rather than merging by email?
6. **Time:** are event vs ingest vs lifecycle effectiveAt distinguished?
7. **Data quality:** do missing logs and unknown geo/device have dedicated states?
8. **Proxy:** are client IPs extracted from trusted chains?
9. **Geo:** are IP geolocation confidence and VPN/SASE enrichment available?
10. **Impossible travel:** are interactive human sign-ins and duplicates filtered?
11. **Password spray:** is multi-account correlation present beyond per-user lockouts?
12. **Credential stuffing:** are distributed patterns evaluated beyond single IPs?
13. **MFA:** are denial/approval/enrollment/recovery events correlated?
14. **Device:** are registered/compliant devices separated from heuristic fingerprints?
15. **Protocols:** are legacy logins, OIDC/SAML, and token refreshes distinguished?
16. **Baseline:** are per-user/peer/app/tenant baselines and cold starts planned?
17. **Seasonality:** are shifts, migrations, and approved travel accounted for?
18. **Baseline poisoning:** is compromised history prevented from being learned as normal?
19. **Signals:** are confidence and feature dependencies evaluated at minimum?
20. **Impact:** are app/resource sensitivity and effective privileges factored in?
21. **Role:** are current RBAC/ABAC, SoD, PAM/JIT, and access approvals included?
22. **Joiner:** is first login prevented from auto-high risk while pre-start access is checked?
23. **Mover:** are old roles/role caches/residual sessions monitored?
24. **Leaver:** does post-cutoff sign-in success separate denials from token reuse?
25. **Guest:** are sponsor/contract expiry and local sessions covered?
26. **NHI:** do client credentials, STS, trust, key rotation, and runtime have baselines?
27. **Service Leaver:** does post-retirement issuance/usage trigger alerts?
28. **Sessions:** are IdP/RP/OAuth tokens/data-plane accesses tracked?
29. **Privileged:** do break-glass and admin access have dedicated rules?
30. **Scoring:** calibrated thresholds, deterministic policy checks, and confidence?
31. **Response:** do low/medium/high tiers have policy, owners, and recovery paths?
32. **Triage:** are case dispositions, evidenceRefs, and safe user verification in place?
33. **No secrets:** are logs free of passwords, OTPs, raw cookies, or tokens?
34. **Privacy:** are retention, access control, and purpose limitation per policy?
35. **SIEM health:** are heartbeats, latency, missing data, and schema failures tracked?
36. **Correlation:** do request/session refs avoid exposing bearer secrets?
37. **Feedback:** are analyst labels audited and suppressions time-bound?
38. **False positives:** measured by use case and peer group?
39. **False negatives:** are incidents missed by detectors reviewed?
40. **Tests:** are benign travel and suspicious patterns tested together?
41. **Drift:** are baseline shifts, rule/versions, and model performance monitored?
42. **JML coverage:** does source-to-target reconciliation match risk tiers?
43. **Containment:** do revocations and target readbacks have evidence?
44. **Incident:** is immediate escalation triggered on verified compromise?
45. **Reporting:** do metrics specify cohorts, time bases, denominators, and confidence?
46. **Governance:** are owners and review cadences set for all rules, exceptions, and policies?

## 32. Summary

A **login anomaly** is a login event or sequence **deviating from baseline/expectations**, detected via IP/geo, device, time, protocol, MFA, auth failures, and business context. An anomaly can reflect a legitimate login, misconfiguration, missing telemetry, or sign of compromise; **anomalies must not be equated with confirmed attacks**.

A strong Identity monitoring program must:

- **Normalize collection:** IdP, SSO/RP, local auth, PAM, OAuth tokens, and resource logs.
- **Correlate identities accurately:** immutable principal, issuer, tenant, session/auth context.
- **Understand JML:** Joiner first logins, Mover role changes, Leaver cutoffs, and residual access.
- **Separate humans from workloads:** do not apply behavioral geo/MFA mechanically to service principals.
- **Evaluate multiple signals:** baselines, device/network trust, MFA, sensitivity, confidence.
- **Triage transparently:** explain risk, verify via trusted channels, store dispositions/evidence.
- **Respond proportionally:** step-up, deny, session/token revocation, risk-based incident response.
- **Measure quality:** coverage, labeled precision/recall, false positives, detection latency, and pipeline health.
- **Verify effectiveness:** never treat IdP disable as proof that all tokens, app sessions, and local grants have ended.

In IAM under **Joiner–Mover–Leaver**, the ultimate aim of login-anomaly monitoring is not merely spotting strange events, but **protecting the right identity, permissions, resources, and timing**, preventing subjects who no longer have basis for access from continuing to use **residual access**.

**Takeaway:** **An unusual login is a reason to ask questions; a trustworthy security decision requires clear-provenance signals, current permission context, verification capability, and audited responses.**
