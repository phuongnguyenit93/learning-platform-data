# Detecting Anomalous Enrollment, Flooding Requests, and Suspicious Factor Changes

Multi-Factor Authentication (**MFA**) can stop someone who only knows a password, yet remains vulnerable when attackers **enroll their own authenticator on a victim's account**, send dozens of approval prompts until the user taps by mistake, or abuse recovery workflows to **remove existing protective factors**.

These actions leave signals in multiple places: sign-in services, authenticator registries, code/push delivery systems, support tools, and session logs. Early detection requires **correlating the right events**, understanding normal user behavior, and turning alerts into controlled responses.

This lesson belongs to the **Operations and Incident Response** chapter of the general MFA security module. It focuses on **detecting and handling three behavior groups**: anomalous factor enrollment, flooding authentication/delivery requests, and suspicious factor changes. This knowledge is independent of programming language, IdP product, or specific monitoring platform.

**Learning Objectives**

After this lesson, you will be able to:

1. Identify data sources and required event fields to track the MFA lifecycle.
2. Distinguish an **enrollment request** from an **activated credential**, and a **sent push request** from a **user approval**.
3. Build detection rules based on **frequency, action sequences, and context changes** rather than blocking a single IP.
4. Distinguish unusual but legitimate activity from account takeover, push fatigue, or recovery abuse.
5. Establish workflows for triage, risk containment, credential revocation, and rightful owner account recovery.
6. Test alert effectiveness, measure detection quality, and protect privacy during operations.

## 1. Scope: Three Distinct Anomaly Patterns

| Group | Examples | Core Risk |
| --- | --- | --- |
| **Suspicious enrollment** | A new passkey added after an unfamiliar login; multiple factors enrolled in a short window | Adversary establishes persistent login access |
| **Request flooding** | Repeated push approvals, SMS OTPs, voice calls, or code attempts | Push fatigue, harassment, code guessing, resource exhaustion |
| **Suspicious factor change** | Deleting the last security key, changing recovery phone, replacing TOTP after MFA reset | Downgrading protection or shifting control to an adversary |

All three groups can appear **together**. For example: multiple denied pushes -> one anomalous approval -> new factor enrolled -> old factor revoked. A single alert alone may have low confidence, but a **sequence of events sharing the same account and timeframe** warrants priority investigation.

**An anomaly does not prove an attack.** Users replacing phones, receiving delayed SMS, enrolling two backup keys, or IT running an organization-wide MFA rollout can generate similar signals. Operational goals are to **route events to the right level of scrutiny**, not lock out all unusual activity indiscriminately.

## 2. Assets and Questions a Detection System Must Answer

A useful detection system must determine:

- **Which account?** Including account identifier and tenant/issuer in multi-tenant setups.
- **What action?** Starting enrollment, verifying a factor, activating, renaming, suspending, revoking, changing channels, or recovering?
- **When?** When the event actually occurred at the service; do not confuse with when the log reached monitoring.
- **From what context?** Session, device, network source, authenticator type, target application, assurance level, and initiating actor.
- **What evidence was checked?** Was there reauthentication/step-up, proof of control over the new factor, and recovery approval?
- **What was the outcome?** Denied, pending, completed, or active at the verifier?
- **What deviates compared to this account or its peer group?**
- **What immediate action is needed?** Simply log, notify the user, restrict sensitive changes, or trigger incident response?

Do not design detection merely to answer "Did someone click Add MFA?" **Clicking a button does not mean an authenticator was bound and can sign in.**

## 3. Telemetry Sources and Data Trustworthiness

| Source | Useful Events or Attributes | Caveats to Remember |
| --- | --- | --- |
| **IdP / verifier** | MFA challenges, verification outcomes, login successes/failures, accepted credentials | Does not always know the exact physical device generating TOTP codes |
| **Factor enrollment service** | Enrollment started, proof verified, activated, suspended, revoked | A "started" event does not create an active credential |
| **Session service** | New sessions, reauthentication, session changes, revocation, device/access context | User-Agent or device name can be spoofed |
| **SMS / voice / email gateway** | Send requests, gateway acceptance, delivery errors, cost | "Sent" does not prove the user received or read it |
| **Push service** | Push requested, delivered (if known), approved, denied, expired | Duplicate or late callbacks must be handled per challenge |
| **Helpdesk / recovery** | Case created, evidence checked, approved, reset executed | A "closed" ticket does not prove the verifier revoked the credential |
| **Privilege management** | Role changes, account locks, MFA policy changes, privileged actions | May be legitimate operational changes |
| **Device / risk detection** | Managed device status, threat signals, network attributes | Accuracy and privacy impact vary by source |

Classify attributes by **provenance**:

1. **Service-verified:** credential ID, committed state, valid signature/OTP result, evaluated policy level.
2. **User / client-declared:** device name, "personal phone" label, User-Agent string, self-reported location.
3. **Inferred:** IP geolocation, "new device," impossible travel, bot indicators.

Only attributes in the first group are suitable as **hard assertions** about authentication state. The other two groups help with **risk scoring**, provided accuracy and error margins are respected.

## 4. Normalizing Events for Correlation

Suggested event set:

| `event_type` | Meaning | Investigation Focus |
| --- | --- | --- |
| `factor_enrollment_started` | Enrollment initiated | Who started it, from which session, was step-up performed? |
| `factor_proof_verified` | New factor proof validated | Is it bound to the right account/session? |
| `factor_activated` | New credential is active | Was the factor authorized by the account owner? |
| `factor_activation_rejected` | Rejected during activation | Are there repeated failed enrollment attempts? |
| `factor_suspended` | Credential paused | Due to investigation, policy, or user action? |
| `factor_revoked` | Credential no longer accepted | Who acted, which credential, right scope? |
| `factor_replaced` | Replaced with another factor | Were old and new linked and verified? |
| `recovery_requested` | Recovery workflow started | Loss of all factors or unusual request? |
| `recovery_approved` | Recovery scope approved | Who approved, what evidence, still valid? |
| `recovery_executed` | Recovery change applied | Subsequent verifier and session state? |
| `mfa_challenge_created` | Authentication challenge created | Purpose, account, session |
| `mfa_delivery_requested` | Request to send code/notification | Destination, channel, attempt number |
| `mfa_challenge_approved` | Challenge approved | Does proof match request and remain within expiry? |
| `mfa_challenge_denied` | User rejected | Preceded by unfamiliar pushes? |
| `mfa_verification_failed` | Invalid/rejected verification | Attempt count, reason, context |
| `mfa_rate_limited` | Blocked due to threshold | Threshold by account, destination, or source |
| `recovery_channel_changed` | Recovery email/phone/factor changed | Before/after values and reauthentication step |

Event names are a **reference model**. Products may use different names; what matters is mapping that separates **intent, proof, decision, and effective state**.

### Sample Event Record

```yaml
# Illustrative data, not a mandatory schema.
event_ref: "evt-0138"
event_type: "factor_activated"
occurred_at: "2026-01-01T09:24:10Z"
received_at: "2026-01-01T09:24:12Z"
tenant_ref: "tenant-demo"
account_ref: "acct-042"
credential_ref: "cred-new-7"
factor_type: "webauthn"
session_ref: "session-88"
enrollment_ref: "enr-13"
actor_type: "account_owner"
result: "success"
reauthentication_policy: "satisfied"
source_system: "identity-service"
```

All values are fictional. Never store raw OTPs, TOTP seeds, recovery codes, private keys, session cookies, or authentication tokens in monitoring events.

## 5. Designing a Reliable Event Processing Pipeline

```mermaid
flowchart LR
    A["IdP / verifier"] --> N["Collect and normalize"]
    B["Enrollment / recovery"] --> N
    C["SMS / push / helpdesk"] --> N
    N --> D["Verify source, deduplicate, and reconcile"]
    D --> E["Correlate by account / session / time"]
    E --> F["Rules + context + risk level"]
    F --> G["Alerts and cases"]
    G --> H["Triage / response / post-review"]
```

Distinguish **event occurrence time (`occurred_at`)** from **monitoring ingestion time (`received_at`)**. When transport lags or retries occur, arrival order can differ from actual order.

Minimum requirements:

- **Event IDs and deduplication:** do not count retried callbacks or redelivered messages as multiple occurrences.
- **Time synchronization:** clear timezones, trusted clocks, and a policy for late-arriving logs.
- **Accurate account and tenant correlation:** avoid merging two users who happen to share a display email.
- **State milestones:** "factor activated" must reflect verifier state, not just a button click.
- **Completeness:** monitor log loss or silent source outages; missing events are not evidence of no attacks.
- **Decouple alerting from authentication enforcement:** monitoring may lag while the verifier must still enforce anti-replay, attempt limits, and authorization.

**A SIEM does not replace verifier controls.** For example, a delayed OTP-flood alert cannot compensate for a service allowing unlimited guesses.

## 6. Detecting Anomalous Factor Enrollment

Enrollment can involve three milestones:

```text
enrollment_started
    -> new_authenticator_proof_verified
    -> credential_activated_at_verifier
```

Do not confuse started requests with active credentials.

### High-Value Signals

1. **Adding a new authenticator right after an anomalous login**: a new session with hard-to-explain context, an unseen device, or an account with a recent alert.
2. **Enrollment shortly after password change/recovery**, especially if the recovery channel also just changed.
3. **Multiple consecutive enrollment or activation requests** on an account that normally holds only one or two factors.
4. **Step-up bypassed or failed** yet the credential still became active.
5. **New factor downgrades assurance**: replacing a phishing-resistant key with a phishable method when policy forbids it.
6. **Enrollment on a privileged account**, especially outside known approvals or change windows.
7. **Action performed by support/automation** outside privilege scope or without an approved case.
8. **Suspicious enrollments of the same credential type across many accounts** in a burst not matching any rollout schedule.

### Do Not Over-Infer from Weak Metadata

- "New IP" does not prove an attack; users switch networks, use VPNs, or travel.
- "Different phone name" may be user-edited or client-reported.
- A **synced passkey** does not necessarily map to a single physical device; do not infer device counts from credential counts.
- A TOTP secret can be copied; valid code use alone does not prove which device generated it.
- Two keys registered back-to-back may be a user fulfilling a requirement for a **primary and backup key**.

**Prioritize sequence-based detection:** "weak auth or recovery -> `factor_activated` -> `factor_revoked` of old strong factor" is far more significant than an alert for "account registered a second key."

## 7. Detecting Request Flooding: Separating Four Types

The term "flooding requests" can mask four distinct phenomena:

| Type | Signal | Investigation Priority |
| --- | --- | --- |
| **OTP resend flood** | Many SMS/email/voice send requests in a short time | Harassment, transport failure, toll/cost fraud |
| **OTP guessing** | Many invalid code attempts from one or more sources | Code guessing, evading per-challenge attempt limits |
| **Push fatigue / bombing** | Repeated consecutive push approval prompts | Adversary with primary credentials hoping user taps approve |
| **Enrollment / recovery request flood** | Many MFA enrollment/reset requests or tickets | Probing recovery paths, API abuse, DoS |

An account receiving eight SMS messages in a few minutes may be a user **not receiving the first message**, or someone hammering the API. Inspect **challenges created, resend counts, delivery outcomes, failed verifications, and session context**.

### 7.1. Push Fatigue: Don't Wait for a Bad Approval

Signals worth watching:

- Multiple pushes generated when the user has no matching interactive login.
- Multiple `denied` or expired pushes followed by one `approved`.
- Shift from repeated prompts to a successful session in an unusual context.
- Adversary calling while posing as IT staff, pressuring the user to approve to "stop notifications"—a social engineering scenario, not expected user behavior.

Mitigations must include **send rate limits, rich login context, number matching where appropriate, and phishing-resistant methods** per policy. Number matching reduces blind approvals but **does not turn push into WebAuthn or phishing-resistant assurance**.

### 7.2. OTP Guessing Differs from OTP Resending

An adversary can guess many codes without triggering many SMS deliveries. Conversely, an SMS flood can occur with zero failed verifications. Monitor **both send volume and verification attempts**, not just one API.

### 7.3. Time Windows and Multi-Dimensional Limits

Observe across:

- Single challenge.
- Account and tenant.
- Receiving destination (phone/email or data-minimized reference).
- Session, device, or network source.
- Multiple accounts showing identical request patterns.
- Provider and system-wide cost.

Do not use **a single IP** as the sole detection key: NATs, campus networks, VPNs, or shared user networks exist; attackers also distribute traffic across sources.

## 8. Detecting Suspicious Factor Changes

Classify changes by **security impact**:

| Action | Attention Level | Explanation |
| --- | --- | --- |
| Rename display label | Usually low, though can conceal | Does not change credential, but can make rogue factors harder for users to spot |
| Add authenticator | Medium to high by context | Creates another persistent login path |
| Suspend authenticator | Depends on state and actor | Could block legitimate access or be an incident response |
| Revoke authenticator | Depends on remaining count and assurance | Could remove a strong factor |
| Remove last factor | High if it leaves account below policy | Can open downgrade paths or cause lockout |
| Change recovery email/phone | High when affecting login capability | Redirects code/recovery delivery to someone else |
| MFA reset via helpdesk | High, especially for privileged accounts | Recovery workflow may be manipulated |
| Change MFA policy / exception | Very high in broad-privilege systems | Can affect many accounts simultaneously |

For SMS channels, number-change data or **SIM swap** signals (transferring a number to another SIM/eSIM) raise priority, especially near recovery events. However, services do not always receive accurate carrier signals; never treat the absence of a SIM swap signal as proof a phone number is safe.

**Do not rely solely on event names.** Check:

- Whether the credential **has actually been disabled at the verifier**.
- Whether the change was requested from a sufficiently fresh, strong session.
- Whether the actor is the account owner, an authorized admin, or automation.
- Whether an explicit approval, ticket, and valid scope exist.
- How many active factors remain and whether they still meet policy.
- Whether there is a before/after sequence aimed at taking over control.

For example, revoking a lost security key is legitimate. **Revoking the last strong key immediately after recovery via a weak channel** carries much higher risk and warrants dedicated review.

## 9. Correlating Events into Behavioral Sequences

An isolated low-confidence alert becomes significant when ordered properly.

### Sequence A — Suspected Takeover via Recovery

```text
09:00  recovery_requested
09:08  recovery_channel_changed
09:10  recovery_executed
09:12  factor_activated (new credential)
09:14  factor_revoked (old credential)
09:16  new_authenticated_session
```

Investigation questions:

- Was recovery approved from an independent source?
- Did the recovery channel change **before or after** owner verification?
- Was the new credential activated within the proper challenge/session?
- Who performed each step? Same session or same support agent?
- Did the real account owner confirm doing this via a trusted channel?

This sequence **does not prove fraud on its own**: it could also be a user legitimately replacing a phone. Yet it is specific enough to prioritize review, especially on privileged accounts.

### Sequence B — Suspected Push Fatigue Leading to Unauthorized Sign-In

```text
10:00–10:03  Multiple mfa_challenge_created for same account
10:01–10:03  Multiple mfa_challenge_denied / expired
10:04        One mfa_challenge_approved
10:04        New authenticated session
10:06        New authenticator added
```

This **requires urgent review** because an approval after repeated denials may reflect fatigue or deception. Do not assume every eventual approval after denials is fraud; inspect request origin, device, and post-login actions.

### Sequence C — Multi-Account Probing Indicators

```text
One source or group of sources:
  -> creates challenges across multiple accounts
  -> repeatedly submits wrong codes
  -> rotates network sources
  -> continues the same timing pattern
```

Check **per-account and global attempt budgets**, avoiding IP-only rate limiting. Analysis should use data-minimized references and avoid mechanical conclusions from shared IPs.

## 10. Designing Risk-Based Detection Rules

A practical rule should comprise four parts:

1. **Event or sequence to monitor.**
2. **Context raising or lowering priority:** account privilege, method, step-up, scheduled change, evidence provenance.
3. **Thresholds/windows and scope:** single challenge, account, tenant, destination, or cross-account.
4. **Post-detection action:** alert, inspect, block deliveries, temporarily restrict changes, or open investigation.

### Illustrative Rule Matrix

| Rule | Observed Signal | Priority Boosters | Suggested Action |
| --- | --- | --- | --- |
| **R1: Enrollment after recovery** | `factor_activated` closely follows `recovery_executed` | Privileged account, recently changed channel | Open case to verify recovery legitimacy |
| **R2: Enrollment lacking step-up** | Credential `ACTIVE` despite policy event indicating failed reauth | Any account | Control failure incident requiring urgent action |
| **R3: Push flood** | Many pushes in a short window | Multiple denies followed by one approve | Throttle sends, alert, and investigate sign-in |
| **R4: OTP brute force** | Many failed verifications | Spans multiple challenges or sources | Rate limit and check code-guessing exposure |
| **R5: Last strong factor revoked** | `factor_revoked` leaves no policy-compliant credential | Paired with channel change or helpdesk reset | Check authorization, policy downgrade, and sessions |
| **R6: Cross-account spraying** | Similar failure pattern across many accounts | Coordinated sources, rising cost | Broad investigation, protect gateway |
| **R7: Anomalous admin reset** | Many `recovery_executed` by one operator | Off-shift / out of privilege scope | Audit privileges, approvals, insider review |
| **R8: Policy change lowering assurance** | MFA exception enabled or profile downgraded | Affects multiple accounts | Alert privileged control owners |

**Prioritize:** cases showing **bypassed controls** (like `ACTIVE` without valid proof/step-up) differ from cases merely "unusual compared to habit." The former may demand immediate response; the latter requires context verification.

## 11. Illustrative Detection Pseudocode

Thresholds below are **examples for discussion only, not standards or default recommendations**. Measure real data, segment user groups, and tune sensitivity.

```yaml
# Illustrative rules, not a production SIEM/IdP configuration.
detections:
  - id: push-burst
    scope: "account + tenant"
    event: "mfa_challenge_created"
    filter:
      channel: "push"
    window_seconds: 180
    threshold_greater_than: 5
    correlate:
      - "mfa_challenge_denied"
      - "mfa_challenge_approved"
    response: "alert_and_apply_existing_rate_limits"

  - id: enrollment-after-recovery
    scope: "account + tenant"
    sequence:
      - event: "recovery_executed"
      - event: "factor_activated"
    max_gap_seconds: 900
    increase_priority_when:
      - "privileged_account"
      - "recovery_channel_recently_changed"
    response: "security_triage"

  - id: unexpected-mfa-downgrade
    scope: "account + tenant"
    event: "factor_revoked"
    condition: "remaining_active_factors_violate_policy"
    response: "block_unapproved_downgrade_and_alert"
```

For `push-burst`, a single user might generate multiple legitimate requests due to network errors. **Deduplicate events**, distinguish newly created pushes from retries, and factor in subsequent approvals/denials and logins.

### Correlation Pseudocode

```text
ON_EVENT(event):
    REQUIRE event came from an authenticated internal source
    NORMALIZE timestamps, tenant, account, event type and result
    DEDUPLICATE by stable event identifier

    context = LOOKUP_RELEVANT_EVENTS(
        same tenant + account,
        defined bounded time window
    )

    findings = EVALUATE_DETECTION_RULES(event, context)
    findings = ENRICH_WITH:
        account risk class,
        known change windows,
        recent recovery and factor changes,
        verified session / credential state,
        applicable rate limit decisions

    FOR each finding:
        ASSIGN severity based on impact + evidence confidence
        CORRELATE into existing case when appropriate
        EMIT alert with non-secret evidence references
        NEVER assume anomaly alone proves compromise
```

This illustration does not replace checks for late arrivals, incomplete data, retention policies, or access control. Blocking rules **at the verifier** must operate independently of whether the alerting pipeline is up.

## 12. From Signals to Priority Levels

Evaluate alerts along two axes:

| Axis | Question |
| --- | --- |
| **Impact** | If fraudulent, could it grant login, compromise a privileged account, or affect many users? |
| **Evidence confidence** | Is the signal grounded in authoritative verifier state and reliable event chains, or only inferred IP/device attributes? |

Examples:

- **High impact, strong evidence:** factor `ACTIVE` despite bypassed reauthentication policy; admin MFA reset with invalid approval. Urgent priority and control investigation.
- **High impact, medium evidence:** strong key removed after recovery while contact channel just changed. High priority; verify with source systems and account owner.
- **Low impact, medium evidence:** standard user clicks resend SMS a few times due to delays. Monitor or assist rather than locking the account.
- **Weak evidence:** IP in a different country inferred via geolocation. Gather more context; do not treat as proof of successful attack.

**No single numeric scoring scale fits every organization.** A scoring formula can help sort cases, but it must be calibrated against real data, false-positive rates, and the cost of misses.

## 13. Triage: Workflow for Inspecting an MFA Alert

Before revoking credentials or locking accounts, the responder must establish **exactly what happened**.

### Step 1 — Verify Input Data

- Did the event come from the IdP/verifier or only a delivery system?
- Are there duplicate events from queue retries?
- Do `occurred_at` and `received_at` diverge significantly?
- Are account, tenant, and session/challenge properly correlated?
- Are there log gaps or silent sources?

### Step 2 — Identify Actual State Changes

- Is the new credential `PENDING` or `ACTIVE`?
- Was the old credential `REVOKED` at the verifier or only hidden in the UI?
- Was the push merely `requested` or actually `approved`?
- Was recovery `requested`, `approved`, or `executed`?
- Were new authenticated sessions or sensitive business actions performed after the change?

### Step 3 — Check Authorization and Evidence

- Who acted: account owner, operator, or automated service?
- Was the session valid, with required step-up?
- Did enrollment verify proof of control over the new factor?
- Does recovery have a valid case, approver, and scope?
- Is there an approved rollout or device-refresh campaign underway?

### Step 4 — Estimate Scope and Choose Response

Determine whether one person, multiple accounts, or an entire tenant is affected. Prioritize measures that **halt ongoing dangerous activity** while preserving legitimate recovery paths.

Triage must not drag on indefinitely when clear evidence shows an unfamiliar credential just became active on a privileged account. Define **escalation criteria for incident response** in advance.

## 14. Situationally Appropriate Response Actions

| Verified or Strongly Suspected Situation | Potential Response Needed | Must Control |
| --- | --- | --- |
| Ongoing push flood | Throttle/pause anomalous request flow, notify user, protect sessions | Do not lock the entire account indefinitely, as adversaries can trigger DoS |
| OTP guessing | Rate-limit per attempt/challenge/account/source, inspect verification flow | Do not block one IP and consider it solved |
| Rogue authenticator `ACTIVE` | Revoke suspicious credential at verifier; review related sessions | Do not accidentally revoke the owner's legitimate factor without evidence |
| Recovery abuse | Suspend suspicious recovery rights, audit operator/approvals, preserve audit trail | Maintain a valid path for legitimately locked-out users |
| Unauthorized recovery channel change | Block further use of suspected compromised channel; re-verify ownership | Never use the newly added channel to "confirm" change authority |
| Suspected privileged account compromise | Restrict sensitive actions, revoke sessions/tokens/credentials per playbook | Ensure a controlled emergency admin path remains |
| False alert from approved rollout | Document rationale, timeframe, and exact exception scope | Do not permanently disable similar alerts |

**An alert does not automatically mandate an MFA reset.** Indiscriminate resets disrupt users and can let attackers re-exploit weak recovery channels.

## 15. Runbook A — Suspected Unauthorized Authenticator Addition

**Trigger:** anomalous `factor_activated`, especially after a suspected hijacked session or unclear recovery.

1. **Reconcile state** at the verifier: credential reference, type, timestamp, account/tenant, activated method.
2. **Verify enrollment:** was there a valid challenge, proper session/account binding, proof, and step-up?
3. **Determine impact:** were new sessions created or sensitive resources accessed after activation?
4. **Contact the account owner via an official channel** if appropriate and safe; never ask them for OTPs or recovery codes.
5. **Contain risk:** revoke the unfamiliar credential / restrict sensitive changes once evidence meets response thresholds.
6. **Assess related assets:** sessions/tokens, email/phone changes, recovery codes, other credentials, privilege changes.
7. **Restore access for the rightful owner** via a trusted factor/recovery path; do not reuse the exploited flow.
8. **Document evidence and root cause:** weak reauthentication factor, session binding flaw, helpdesk abuse, or misconfiguration.

**Do not declare success simply because the UI no longer displays the credential.** Verify that the verifier genuinely rejects the revoked credential.

## 16. Runbook B — Push / OTP Flooding

**Trigger:** count of challenges, resends, or responses within a short window exceeds policy thresholds.

1. Identify the **request type**: push, SMS resend, wrong OTP entries, or one callback redelivered multiple times.
2. Deduplicate events, check sources, and evaluate the time window.
3. Check for **indicators of primary credential compromise**: unfamiliar logins, pushes not initiated by the user.
4. Check **recent success decisions**: was there one approval after a string of denials?
5. Enforce **multi-dimensional** send/attempt limits; do not allow infinite new challenges.
6. If unauthorized authentication is indicated, pivot to the account-takeover runbook: secure sessions and factors.
7. Assist the legitimate user through official channels, advising them **never to approve prompts they did not initiate**.
8. Check providers/delivery channels if delivery failures are causing legitimate resends.

Extending TTLs or loosening rate limits is not a universal fix for undelivered codes. Find the delivery root cause and balance accessibility.

## 17. Runbook C — Suspected Factor or Recovery Changes

**Trigger:** deletion of the last strong key, recovery channel change, helpdesk MFA reset, or bulk factor configuration changes.

1. Gather the **before-and-after event chain**, not just current state.
2. Check **actor/operator, privileges, session, approvals, and case reference**.
3. Distinguish `requested`, `approved`, and `executed` actions.
4. Verify whether old/new channels genuinely belong to the user or are suspected compromised.
5. Assess whether a **policy downgrade** occurred: from phishing-resistant to SMS/voice, or from MFA to weaker sign-in.
6. If takeover is suspected, secure related sessions and credentials, blocking further unauthorized enrollments.
7. Execute safe recovery with independent evidence and record approvers.
8. Preserve support history and verifier state; review the administrative privileges that executed the reset.

**Two-person approval does not prove the requester is the rightful owner** if both approvers rely solely on easily known profile data or forged evidence.

## 18. Preventing False Positives and Bias

If every deviation from habit gets blocked, legitimate users face friction and look for ways around MFA. Detection systems must support **context evaluation**.

### Legitimate Cases That Look Like Attacks

- Mandatory MFA rollout across thousands of employees.
- User registering a primary key and backup key back-to-back.
- Replacing a phone alongside TOTP, passkey, and contact updates in one sitting.
- User tapping resend SMS multiple times due to carrier lag.
- Users with accessibility needs requiring extra verification time or alternative methods.
- Employees traveling, using VPNs, or on public Wi-Fi.
- Push provider sending duplicate webhooks due to timeouts.

### Tuning Detection

- Use **baselines segmented by account type, risk, product, and operational calendar**, rather than one global threshold.
- Maintain a list of **approved changes** with clear scope, schedule, and owners.
- Lower priority weight on **inferred geo/device signals** when source reliability is low.
- Never suppress alerts showing **bypassed step-up, invalid approvals, or rogue `ACTIVE` credentials** just because they fall inside a "rollout window."
- Log false-positive reasons to refine rules; exceptions must expire.
- Evaluate impact on users behind shared IPs, poor connectivity regions, or lacking smartphones.

**Measure detection quality, not just alert volume.** Few alerts while missing serious takeovers is not success; noisy alerts causing false user lockouts are also a security and operational failure.

## 19. Data Reliability and Security in the Monitoring Pipeline

### 19.1. Do Not Trust Client-Supplied Data as Authentication Proof

An HTTP request can carry client-declared `device_name`, `geo`, `amr`, or `mfa_passed=true`. Detection systems must not treat these fields as verified facts unless validated by the backend.

Assertions such as "step-up performed," "credential activated," or "revoked" must come from the trusted component that **enforces and persists that state**.

### 19.2. Guarding Against Log Loss and Stale State

Track:

- How many events arrive late or never arrive.
- Whether events are double-counted due to retries.
- Whether specific regions/nodes fail to emit complete logs.
- Whether factor changes bypass logging when the IdP is degraded.
- Whether you can reconcile the **current credential inventory** against **lifecycle event streams**.

The absence of a `factor_revoked` event in the SIEM **does not prove** a credential was not revoked. Conversely, a log saying "revocation requested" does not prove the verifier completed it.

### 19.3. Minimizing Personal Information

Sign-in and MFA logs can reveal user behavior, devices, working hours, and security posture. Therefore:

- Use account/device references sufficient for correlation; avoid spreading plaintext phone numbers/emails unnecessarily.
- Separate permissions for security investigation, support, and aggregate analytics.
- Set retention periods, export permissions, and evidence-preservation rules per applicable regulations.
- Never store **OTPs, TOTP seeds, recovery codes, private keys, session cookies, or access tokens** in logs.
- For location/IP/device data, note its inference source and limitations.

Data minimization does not prevent investigation when **consistent references and authorized lookup paths** back to source records exist.

## 20. Measuring Operational Effectiveness

| Metric | Helps Answer | Caveats |
| --- | --- | --- |
| `factor_activated` count by account group | Is there an anomalous enrollment spike? | Separate approved rollouts |
| MFA recoveries/changes by actor | Is an agent or reset flow behaving anomalously? | Depends on support volume |
| Pushes/challenges per account over time | Are there fatigue indicators? | Deduplicate events and check retries |
| Deny/approve/expired ratios in push sequences | Is there an unusual approval pattern? | Do not conclude from a single ratio alone |
| Wrong OTP entries and rate-limit hits | Are attempt budgets being probed/evaded? | Separate user error from automation |
| Confirmed true-positive alerts | Which rules provide real value? | Requires an outcome-triage workflow |
| Time from event to detection | Is the pipeline detecting fast enough? | Separate occurrence time from ingestion time |
| Time from alert to containment | Are playbooks executing effectively? | Break down by priority tier |
| False lockouts and recovery time | Are legitimate users being harmed? | Must monitor accessibility |
| Missing/delayed source event rate | Is the data trustworthy? | Log loss degrades accuracy |
| Rogue credentials revoked | Did response eliminate persistent access? | Reconcile with the verifier |

You can track **precision** (share of alerts confirmed true) and **recall** (share of bad cases detected) when a sufficiently reliable evaluation dataset exists. In practice, missed incidents are hard to quantify completely; **do not report exact recall without a solid measurement basis**.

## 21. Detection and Response Rule Test Matrix

Test only with **authorized accounts, authenticators, simulated gateways, and approved systems**. Never spam real SMS/push or trigger real helpdesk workflows for others' accounts.

| Case | Test Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | User self-enrolls a valid credential with step-up | Accurate events; not auto-classified as an attack |
| T02 | New enrollment is still `PENDING` | Not reported as an `ACTIVE` credential |
| T03 | Credential `ACTIVE` despite bypassed step-up policy | High-severity control-violation alert |
| T04 | Credential added right after recovery | Correlated into a sequence and checked for approval |
| T05 | Primary and backup keys enrolled during rollout | False alerts reduced via approved context |
| T06 | New factor added then last strong factor quickly revoked | Sequence alert for downgrade risk |
| T07 | User only renames display label | Not confused with rotating secret or certifying factor |
| T08 | Multiple consecutive pushes for one account | Burst detected and delivery controls enforced |
| T09 | Multiple denied/expired pushes followed by one approved | Investigation priority elevated |
| T10 | Same push callback delivered three times | Deduplicated; not counted as three decisions |
| T11 | Multiple SMS resends due to slow gateway | Delivery/retry context preserved; no false lockout |
| T12 | Many failed OTP verifications with few deliveries | Code-guessing still detected |
| T13 | Adversary opens multiple challenges to evade attempt budget | Account-level aggregate limit still enforces |
| T14 | Multiple accounts probed from distributed sources | Cross-account behavioral/tenant correlation works |
| T15 | Many legitimate users behind one NAT IP | Whole network not blocked solely due to shared IP |
| T16 | Phone/email changed before MFA reset | Sequence alert for channel change + recovery |
| T17 | Helpdesk resets many accounts out of scope | Alert fires and backend permissions checked |
| T18 | Reset approved but not yet executed | Not recorded as a completed verifier change |
| T19 | Credential revoked in UI but still accepted by verifier | Consistency error flagged for remediation |
| T20 | Account A and B share display email in two tenants | Events never cross-correlated |
| T21 | Source data arrives late or out of order | Correlation uses proper timestamps and handles late events |
| T22 | Duplicate `event_ref` from queue retry | Not double-counted |
| T23 | IdP log source temporarily silent | Monitoring coverage gap alert fires |
| T24 | User without smartphone uses alternative method | Valid path exists; not treated as an attacker |
| T25 | Privileged account gets rogue `ACTIVE` credential | Escalated to high-priority incident response |
| T26 | Alert closed as false positive | Reason logged; rule not permanently disabled |
| T27 | Request-flood block causes false lockout | Review/restoration path exists for legitimate user |
| T28 | Post-response, rogue credential `REVOKED` but old session active | Runbook detects and addresses related sessions |

Each test should verify **source events, correlation results, priority, response actions, verifier state, and audit logs**. Seeing an alert email sent does not prove the system detected or handled the scenario properly.

## 22. Three Comprehensive Practice Scenarios

### Scenario A — User Legitimately Replaces Phone

A user loses their old phone, follows proper recovery procedures, adds a new passkey, and removes the old TOTP. Detection flags the sequence of changes within 20 minutes.

**Analysis:** the sequence carries risk characteristics yet may be legitimate. Check **owner verification evidence, agent authorization, step-up requirements, old/new credential states, and notifications**. If all criteria pass, close the case as legitimate without deleting the detection rule.

**Lesson:** sequence detection exists to verify properly—never treat "an alert fired" as proof of guilt.

### Scenario B — Push Fatigue and Rogue Factor Enrollment

An account sees multiple denied pushes followed by one approval. Immediately afterward, a new passkey becomes `ACTIVE`, followed by another login session.

**Analysis:** likelihood of account takeover is higher than an isolated push event. Rapidly inspect **login origin, approval legitimacy, enrollment, control verification of the new passkey, and issued sessions**, and contact the rightful owner via a trusted channel. When warranted, revoke the rogue credential and contain related sessions.

**Lesson:** response must cover **persistent access paths and sessions**, not just stopping push notifications.

### Scenario C — Bulk Resets by a Support Tool

During one shift, many accounts record `recovery_executed` under the same operator, far exceeding normal volume. The accounts span multiple groups, including privileged ones.

**Analysis:** could be an approved support campaign, a compromised operator account, or privilege abuse. Inspect **change schedules, approved scope, execution privileges, individual cases, and post-reset factor states**. If abuse is suspected, restrict support-tool privileges and preserve audit logs; do not reflexively revoke all legitimate users' authenticators.

**Lesson:** governing support privileges and separation of duties are part of MFA detection.

## 23. Implementation and Operations Checklist

- [ ] Events exist for **starting, verifying, activating, and revoking** authenticators; not collapsed into "MFA changed."
- [ ] Challenges distinguish **created/sent/approved/denied/expired** and failed OTP verifications.
- [ ] Recovery, channel change, helpdesk approval, and related policy change events are collected.
- [ ] Account/tenant/credential/challenge/session/case references support correlation without exposing secrets.
- [ ] Events are deduplicated; clock skew, late delivery, source loss, and out-of-order arrivals are handled.
- [ ] Device labels, IP geolocation, or client-declared fields are never used as sole authentication proof.
- [ ] Rules exist for enrollment after recovery, push fatigue, OTP floods, channel changes, and removing the last strong factor.
- [ ] Rate limiting against code guessing and challenge floods **is enforced at the verifier**, not just alerted on.
- [ ] Rules use appropriate scopes: challenge, account, tenant, destination, session, and source.
- [ ] Priority reflects **impact and evidence confidence**, especially for privileged accounts.
- [ ] Criteria distinguish approved rollouts, device replacements, gateway errors, and accessibility needs.
- [ ] Runbooks define who investigates, who restricts accounts, who revokes credentials, and safe recovery steps.
- [ ] Revocation is verified at the **verifier**, not merely in the UI directory.
- [ ] Post-incident review checks sessions/tokens, recovery channels, and new persistent-access factors.
- [ ] Audit logs support investigation without storing OTPs, seeds, recovery codes, private keys, or session tokens.
- [ ] Detection/response latency, true/false alerts, false lockouts, and telemetry coverage are measured.
- [ ] Alerts and rules are tested with simulated data and reviewed periodically against evolving threats.

## 24. Applied Exercises

**Exercise 1 — Map Telemetry.** Diagram the IdP, enrollment service, SMS/push gateways, helpdesk, and SIEM. For each component, list two reliable events and one piece of data that must not be treated as hard proof.

**Exercise 2 — Design an Event.** Write a sample `factor_activated` record with account, tenant, credential, session, timestamp, and step-up result. List secrets that must never be logged.

**Exercise 3 — Distinguish Floods.** One account has 12 SMS resends with only one code entry; another has 12 failed OTP entries with zero resends. Identify the two alert types and their different responses.

**Exercise 4 — Sequence Detection.** Order these events: recovery, phone change, passkey activation, TOTP revocation, and new session. State conditions making the sequence high-priority yet insufficient on its own to prove fraud.

**Exercise 5 — Push Fatigue.** A series of `denied` pushes ends with one `approved`. List what data to inspect to determine which session and action were accepted, then propose a matching runbook.

**Exercise 6 — Suppressing False Positives.** An approved rollout creates hundreds of enrollments in two hours. Design a scoped, time-bound exception that still alerts if step-up is bypassed.

**Exercise 7 — Multi-Tenant.** Two accounts share a display email across two tenants. Propose correlation keys to prevent cross-tenant mixing and protect user data.

**Exercise 8 — True Revocation.** An alert says a rogue key was removed from the UI. List the verification steps required to conclude the verifier no longer accepts that key.

**Exercise 9 — Measuring Rule Quality.** Out of 100 alerts, 20 are confirmed true suspicious cases. Calculate illustrative precision and explain why recall cannot be inferred without knowing missed cases.

**Exercise 10 — Operational Test Table.** Pick ten cases from Section 21 and write simulated inputs, expected rules, priority, responders, and verifier evidence.

### Self-Assessment Questions

1. How does a started enrollment differ from an activated credential?
2. Why does an SMS burst not automatically mean OTP brute force?
3. What result sequence typically signals notable push fatigue?
4. Why are device names and IP-inferred locations insufficient to prove fraud?
5. Why bind events to account and tenant rather than email alone?
6. How can recovery and factor changes combine into an account-takeover sequence?
7. Why monitor both failed code entries and code deliveries?
8. When does deleting the last factor become a policy-downgrade risk?
9. How does `occurred_at` differ from `received_at`?
10. Why must detection pipelines deduplicate repeated callbacks?
11. Does a SIEM replace verifier-side rate limiting and state controls?
12. What constitutes strong evidence that a credential is `ACTIVE`?
13. Why can permanently locking an account after a push flood enable DoS?
14. What must be checked after revoking an unauthorized authenticator?
15. Which data must be excluded from audit logs to prevent secret leakage?
16. Why measure both response latency and false user lockouts?

## 25. Key Takeaways

- **MFA detection must track the real lifecycle of credentials and challenges**, not just button clicks or gateway "sent" statuses.
- **Suspicious enrollment, push/OTP flooding, and suspicious factor changes** are three distinct signal groups that can combine into takeover sequences.
- **Data provenance, account/tenant binding, and verifier state** matter more than device labels or inferred locations.
- **Priority depends on impact and evidence confidence.** Anomalies require inspection; they do not automatically equal attacks.
- **Rate limiting, anti-replay, and factor-change authorization must be enforced at the service**, not left to alerts.
- **Good runbooks cover new credentials, old credentials, sessions, tokens, and recovery channels**, while preserving rightful-owner recovery.
- **Responsible monitoring minimizes sensitive data, tests false positives, and measures harm from false lockouts**, rather than merely maximizing alert counts.
