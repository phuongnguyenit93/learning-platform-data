# Testing Enrollment, Factor Changes, and Access Recovery

> **Module:** SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION  
> **Chapter:** Testing and Rollout

A multi-factor authentication (MFA) system cannot be evaluated merely by verifying that a user can enter a valid code or complete a single login. MFA also includes other sensitive flows: enrolling new factors, replacing devices, removing old factors, losing a device, using backup codes, recovering accounts, and helpdesk support. Testing only the successful login path can miss bypasses that let an attacker take over an account by enrolling their own factor, abusing recovery procedures, or disabling MFA through customer support.

This lesson focuses on testing the full authentication factor lifecycle and rolling out MFA safely. Its scope covers general security principles applicable across many platforms and environments; it does not assume a specific programming language, country, or local regulation. In practice, organizations must align with their active security policies, legal requirements, and internal standards.

The core principle is: **every change that increases, reduces, or replaces authentication capability must prove the identity and authority of the actor; recovery procedures must be equivalent in security to login procedures; and rollouts must have telemetry, blast-radius limits, and a rollback plan**.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Plan MFA testing across the lifecycle: enrollment, verification, usage, modification, revocation, and recovery.
2. Build test cases for factor types such as TOTP, push, security keys, and passkeys.
3. Test risks when adding or replacing factors, particularly hijacking through an already-logged-in session.
4. Design tests for recovery codes, lost devices, phone number changes, and helpdesk support.
5. Verify that sessions, tokens, and old factors are handled properly after changes or recovery.
6. Test rate limits, replay protection, phishing resistance, and error conditions.
7. Define acceptance criteria, telemetry, and rollout stop conditions.
8. Deploy across user cohorts with prepared support and rollback procedures.
9. Evaluate rollout effectiveness using security, reliability, and user experience metrics.

## 2. MFA Factor Lifecycle Model to Test

MFA is part of the authentication and account management system. A factor can be created, bound to an account, used in a login session, replaced, revoked, or used in a recovery workflow.

| Stage | Key testing question | Risk if poorly designed |
|---|---|---|
| **Enrollment** | Is the user truly the account owner and is the new factor verified? | Attackers enroll their own factor |
| **Activation** | Is the factor activated only after proof of possession? | Uncontrolled factor becomes trusted |
| **Authentication** | Is the factor required per policy and verified correctly? | MFA bypassed or forged proof accepted |
| **Change / replacement** | Does replacing a factor require sufficiently strong authentication? | Account takeover via device swap |
| **Removal / revocation** | Does a removed factor lose validity immediately per policy? | Old device continues gaining access |
| **Recovery** | Can users recover safely when losing factors? | Recovery becomes a weaker bypass than MFA |
| **Re-enrollment** | Can users configure new factors after recovery? | Account left in a weak state or permanently locked |
| **Audit / notification** | Are changes recorded and notified properly? | User unaware account was altered |

A test plan must cover both normal flows and interrupted flows. For example, a user starts enrollment and closes the browser mid-way; a TOTP code expires; a push is denied; a security key goes unrecognized; or recovery is interrupted after a factor has already been revoked.

## 3. Defining Scope and Threat Model Before Testing

Before writing test cases, establish what the system protects and which flows an attacker can exploit.

### Assets to Protect

- User accounts and access privileges.
- Registered MFA factors and associated secret keys.
- Sessions, refresh tokens, and trusted devices.
- Recovery codes and recovery evidence.
- Admin/helpdesk privileges and factor-modification capabilities.
- Audit logs and forensic investigation data.

### Threat Scenarios to Consider

- Attacker has the password but lacks the second factor.
- Attacker hijacks a partially authenticated session or an old session.
- User is tricked into approving push fatigue prompts.
- TOTP codes or recovery codes are leaked, reused, or brute-forced.
- Attacker alters recovery phone numbers/emails.
- Helpdesk is socially engineered into resetting MFA.
- User loses a device and recovery identity proofing is too weak.
- Old devices or revoked factors still retain valid sessions/tokens.
- System clocks drift or dependent authentication services suffer outages.
- Rollout causes widespread errors, prompting users to seek ways to disable MFA.

### Testing Boundaries

Explicitly define:

- Permitted environments for testing.
- Test accounts and synthetic data.
- Which factors may be used in testing.
- Actions prohibited on real accounts.
- Who approves high-impact tests.
- How to halt and recover if testing locks out accounts.
- How to store evidence without recording secrets or verification codes.

Never use another person's real account, real recovery codes, or personal devices outside the approved scope for testing.

## 4. Testing Factor Enrollment

Enrollment is when an authenticator is bound to an account. This is a high-risk point because if an attacker obtains a session without controlling the factor yet, they may try to enroll their own factor.

### Secure Enrollment Flow to Verify

1. User is authenticated via a method appropriate to the risk level.
2. Policy requires re-authentication or step-up when adding a factor.
3. System generates unique enrollment data bound to the exact account/session.
4. User proves control over the new authenticator.
5. System activates the factor only after verification succeeds.
6. Factor is stored with state, type, timestamp, and minimal required metadata.
7. User receives notification about adding the factor.
8. Audit log records who, when, via which channel, and the outcome.

### Baseline Test Cases

| ID | Scenario | Expected result |
|---|---|---|
| ENR-01 | Valid user enrolls new factor | Enrollment succeeds after proof of possession |
| ENR-02 | Invalid verification code | Factor is not activated |
| ENR-03 | Expired verification code | Rejected and new challenge required |
| ENR-04 | Already-used challenge resubmitted | Replay rejected |
| ENR-05 | Account A's challenge used for Account B | Rejected due to account/session binding |
| ENR-06 | User cancels mid-flow | Factor is not in active state |
| ENR-07 | Session expires during enrollment | Re-authentication required |
| ENR-08 | Adding factor from a session with risk signals | Step-up or block per policy |
| ENR-09 | Enrolling a duplicate of an already-bound authenticator | Handled per policy without inconsistent records |
| ENR-10 | Post-enrollment notification | Sent via verified channel without secrets |

### Testing TOTP

For TOTP code-generating apps, verify:

- Secret is displayed only during a protected enrollment stage.
- Secret is transmitted and stored securely; does not appear in logs, analytics, or URLs.
- QR code binds only to the right account and challenge.
- Factor becomes active only after the user enters a valid code.
- Wrong codes, expired codes, or codes outside the acceptance window are rejected.
- Already-used codes cannot be replayed within the same window if policy requires reuse prevention.
- Client clock skew within the designed limits is handled consistently.
- Code attempt limits and brute-force defenses exist.
- Regenerating the secret invalidates the old secret per policy.

Never record seeds/secrets or OTP codes in test reports. Use dedicated test data and redact sensitive values in evidence.

### Testing WebAuthn / Security Keys / Passkeys

For public-key authenticators:

- Registration challenges are random, single-use, and expire.
- RP ID and origin are checked accurately.
- Credential public key is bound to the exact account.
- System properly processes authenticator data and signature verification outcomes.
- Credentials from disallowed origins are rejected.
- Old challenges or tampered responses are rejected.
- User verification is enforced per policy.
- Duplicate credential IDs or re-registrations are handled consistently.
- Passkey backup/sync status is handled per policy and risk model.
- Users are notified when a new credential is added.

Do not treat a structurally valid response as valid evidence if challenge, origin, RP ID, or signature was not verified.

## 5. Testing Post-Enrollment Authentication

After enrollment, verify the factor works across login and step-up flows required by policy.

### Cases to Test

- New login on an untrusted device.
- Login from a device with an existing valid session.
- Accessing sensitive resources requiring step-up authentication.
- Login when the factor is unavailable.
- User enters wrong codes multiple times.
- User denies push.
- Push challenge expires or is approved after expiry.
- A single challenge approved twice.
- Challenge generated for one transaction used for another transaction.
- Session revoked while challenge is pending.

### Push MFA

Specifically test these risks:

- Push fatigue: repeated requests causing users to hit approve out of habit.
- Number matching or context matching per policy.
- Application, device, location, or request context details displayed at an appropriate level.
- Rate limits and cooldowns for push requests.
- Denying a request does not cause the system to automatically fall back to a weaker method without policy permission.
- Approvals from another device or challenges not bound to the login session are rejected.

Do not send unlimited repeated pushes during testing. Use test accounts and limit attempt counts per the test plan.

## 6. Testing Factor Modification, Addition, and Removal

Modifying factors typically carries higher risk than regular login because it can alter how an account is protected going forward.

### Adding a Second or Backup Factor

- Require appropriate re-authentication.
- May require verification via an active factor.
- Notify the account owner upon successful addition.
- Limit factor count per policy.
- Clearly record whether a factor is primary, backup, or a recovery method if the system classifies them.
- Verify a factor cannot be added solely by knowing the password if policy requires existing MFA.

### Replacing a Factor

For example, a user upgrades their phone and wants to transfer TOTP:

1. Verify identity via a policy-permitted method.
2. Enroll the new factor and verify proof of possession.
3. Confirm the user still has a backup access method.
4. Revoke the old factor per defined procedure.
5. Check whether old sessions/tokens must be revoked.
6. Send notification about the change.
7. Record audit event and outcome.

The exact sequence must avoid both hazards: revoking the old factor too early and locking out the owner, or leaving the old factor active indefinitely after replacement.

### Removing a Factor

Test:

- User must authenticate sufficiently before removal.
- Is removing the last factor blocked when MFA is mandatory by policy?
- Is there a replacement or recovery workflow prior to removal?
- A removed factor can no longer be used for new authentications.
- Sessions and tokens are handled per policy.
- Notification is sent to the account owner.
- Helpdesk/admins cannot remove factors outside their scope of authority.
- Audit log records actor, target, reason, approval, and timestamp.

### Factor Modification Test Matrix

| ID | Scenario | Expected result |
|---|---|---|
| CHG-01 | Add factor when strongly authenticated | Succeeds after proof of possession |
| CHG-02 | Add factor with weak session only | Requires step-up or rejects |
| CHG-03 | Replace factor while old factor is still active | Follows proper verification and transition flow |
| CHG-04 | Remove last factor when MFA is mandatory | Blocked or requires approved alternative |
| CHG-05 | Remove factor from expired session | Requires re-authentication |
| CHG-06 | Admin removes out-of-scope factor | Rejected and audited |
| CHG-07 | Old factor used after revocation | Rejected |
| CHG-08 | Post-change notification | Account owner receives security alert |

## 7. Testing Account Recovery

Recovery is an alternative authentication path. If it is weaker than regular MFA, attackers can bypass all protections by targeting support workflows or recovery channels.

### Principles

- Recovery must carry assurance commensurate with account value and risk.
- Do not rely solely on easily guessed or public information.
- Do not let a weak channel automatically replace a strong factor without extra controls.
- Separate self-service flows from helpdesk/admin flows.
- Record evidence, decisions, and approvers.
- Notify the account owner via verified channels.
- Apply waiting periods or heightened monitoring for high-risk changes where appropriate.
- After recovery, require the user to enroll new factors and inspect protection status.

### Recovery Scenarios to Test

| ID | Scenario | Expected result |
|---|---|---|
| REC-01 | Lost MFA device but backup factor available | Uses defined recovery path, does not bypass policy |
| REC-02 | Lost all factors | Uses approved identity proofing workflow |
| REC-03 | Valid unused recovery code | Accepted once and marked used |
| REC-04 | Already-used recovery code | Replay rejected |
| REC-05 | Wrong or expired recovery code | Rejected, rate-limited, and audited |
| REC-06 | Attacker asks helpdesk to reset MFA | Helpdesk performs multi-step verification per policy |
| REC-07 | Change recovery email/phone number | Requires verification and notification per policy |
| REC-08 | Abandoned recovery | Account state does not inadvertently weaken |
| REC-09 | Successful recovery | Old factor handled and re-enrollment required if needed |
| REC-10 | Recovery from unusual location/device | Escalates verification, delays, or escalates per risk policy |

### Recovery Codes

Recovery codes are typically secrets capable of replacing a factor in an emergency. Verify:

- Codes are generated with a secure random source.
- Codes have sufficient entropy as designed.
- Displayed only once or under controlled mechanisms.
- Never stored in plaintext when design specifies hashing.
- Each code is single-use.
- Used codes are marked atomically to prevent two concurrent requests from both succeeding.
- Rate limits and alerts exist for repeated wrong attempts.
- Ability to generate a new code set and revoke the old set.
- Users are reminded to store codes safely and not send via insecure email/chat.

### Helpdesk-Assisted Recovery

Helpdesk sits inside the trust boundary. Testing must cover:

- Staff can properly identify the requester per approved procedures.
- Do not accept requests based solely on caller ID, public personal details, or urgency pressure.
- Independent verification steps or dual approval when risk level requires.
- MFA reset permissions are restricted by role and scope.
- Staff cannot view user secrets or recovery codes.
- Every reset has a ticket, rationale, approver, and audit trail.
- Alerts sent to the user after reset.
- Escalation path when requests appear unusual or show signs of social engineering.

Do not use security questions based on public facts as the sole proof to recover high-value accounts.

## 8. Testing Sessions, Tokens, and Trusted Devices After Changes

Changing MFA may be insufficient if old sessions persist. Test the relationship among factors, sessions, and tokens.

### Questions to Verify

- When a factor is revoked, are current sessions retained or revoked per policy?
- Can old refresh tokens still mint new access tokens?
- Do devices marked trusted still bypass MFA after risk changes?
- Can a factor-enrollment session be used to remove another factor?
- Does an MFA reset force re-authentication in critical sessions?
- Does changing recovery email/phone alter trust state?
- Is there consistent propagation latency between factor revocation and dependent systems?

### Session Test Matrix

| Event | Check | Expected outcome per policy |
|---|---|---|
| New factor added | Current session and notification | Does not automatically grant privileges beyond policy |
| Factor removed | New login and current session | Removed factor unusable; session handled per policy |
| MFA reset by helpdesk | Access/refresh tokens | High-risk tokens/sessions revoked or stepped up |
| Recovery channel changed | Sessions on other devices | Additional controls applied if required |
| Lost device reported | Credentials and trusted devices | Lost factor/device disabled within scope |
| Recovery completed | Re-enrollment and sessions | Account returned to required protection state |

Do not assume every change must log out all sessions or preserve all sessions. Decisions must be based on threat model, risk level, factor type, and policy; what matters is that behavior is consistent and tested.

## 9. Testing Security Across the Lifecycle

Alongside functional tests, verify security properties.

### Replay and Freshness

- Challenges are random, time-limited, and single-use.
- Old OTPs or responses cannot be replayed.
- Challenges bind to the right account, session, origin, and purpose.
- Sending two concurrent requests does not allow a single-use code to succeed twice.

### Rate Limiting and Brute-Force Resistance

- Attempt limits across account, factor, IP/device, and policy.
- Wait periods do not enable easy mass account lockouts.
- Error messages do not disclose excessive information about account or factor existence.
- Detection exists for anomalous code-guessing patterns.
- Recovery flows have dedicated limits rather than relying solely on login rate limits.

### Phishing and Push Abuse

- Evaluate phishing resistance of each factor type.
- For WebAuthn/FIDO, verify origin/RP binding.
- For push, verify number matching/context and request limits.
- Do not treat SMS or email OTP as equivalent to phishing-resistant authenticators.
- Fallbacks must be risk-assessed, not automatically lower protection.

### Storage and Transport

- TOTP secrets are protected at rest and in transit.
- Recovery codes are not written into logs or analytics.
- Public keys, credential metadata, and states are properly managed.
- Secrets never appear in URLs, browser history, crash dumps, or error reports.
- Access to databases and admin consoles follows least privilege.

### Error Handling

- Dependent service errors do not automatically bypass MFA.
- Timeouts are never interpreted as successful authentication.
- Retries do not allow single-use challenges to succeed multiple times.
- Error messages are helpful without disclosing sensitive data.
- System behaves safely when clocks, networks, or identity providers are unavailable.

## 10. Testing Accessibility and User Experience

MFA must be secure, yet usable in legitimate scenarios. If enrollment or recovery is too difficult, users and helpdesk staff may try to circumvent controls.

Check:

- Clear enrollment instructions with a completion verification step.
- Users understand how to add backup factors.
- Suitable options for users unable to use a specific authenticator type.
- Support for assistive devices and common input methods.
- Users know what to do when a device is lost.
- Errors do not wipe entered data or leave ambiguous registration states.
- Clear success/failure notices without exposing secrets.
- Instructions do not encourage sharing OTPs or recovery codes with others.

Do not create weak fallbacks merely to solve usability issues. If an alternative is needed, evaluate assurance, threat model, and equivalent verification before adding it to policy.

## 11. Sample Test Plan Template

A test plan should define objective, scope, conditions, data, owner, expected result, and evidence.

| Field | Content |
|---|---|
| Test ID | Unique identifier |
| Objective | Property or risk to verify |
| Preconditions | Account, session, factor, and policy states |
| Test data | Synthetic accounts/credentials |
| Steps | Sequential actions |
| Expected result | Mandatory outcome |
| Evidence | Audit events, response codes, state transitions, redacted screenshots |
| Severity | Impact if test fails |
| Owner | Assignee |
| Status | Pass / Fail / Blocked / Not tested |

### Detailed Test Case Example: Replacing a TOTP Phone

**ID:** CHG-TOTP-REPLACE-01

**Objective:** Verify a user can replace a TOTP device without creating an authentication gap or leaving the old factor active outside policy.

**Preconditions:**

- Test account has MFA enabled.
- Old device is linked.
- Valid session exists and policy requires re-authentication when changing factors.
- Test environment has audit logging.
- Approved recovery option is available.

**Steps:**

1. Sign in to the test account using the current factor.
2. Open the factor management page.
3. Start the TOTP replacement flow.
4. Verify the system requires re-authentication/step-up per policy.
5. Register the new secret on the test authenticator.
6. Submit a valid verification code to prove control.
7. Complete the replacement.
8. Attempt login with the new factor.
9. Attempt to use the old factor.
10. Inspect existing sessions/tokens per policy.
11. Verify notifications and audit events.

**Expected result:**

- New factor activates only after proof of possession.
- Old factor is revoked per defined timing/policy.
- No secrets or OTPs appear in logs.
- Sessions/tokens are handled per policy.
- User receives notification of the change.
- Audit log records actor, account, action, result, and timestamp.

**Evidence:** State transitions, audit references, new/old login outcomes, and notification delivery. Do not attach real secrets or OTPs to the test report.

## 12. Load, Reliability, and Dependency Testing

MFA sits directly on the login path. When MFA services or dependencies slow down, users may lose access to the system.

Test:

- Enrollment and authentication latency under representative load.
- Timeout rates of SMS/push/email providers if used.
- Burst handling when many users sign in at the start of business hours.
- Queuing, retry, and backoff of notification providers.
- Behavior when the identity provider or database is temporarily unavailable.
- Recovery from outages without creating replays or bypasses.
- Time synchronization for TOTP and verification systems.
- Approved fallback mechanisms and their impact on assurance.

Do not generate large-scale load or send real SMS/pushes without an approved test environment and limits. Use sandbox/mock providers as appropriate.

### Failure Modes to Simulate

| Failure mode | Expected behavior |
|---|---|
| Push provider slow | Challenge remains pending with TTL; does not auto-approve |
| SMS/email provider fails | Clear error message; use fallback only per policy |
| MFA database temporarily lost | Fail per defined mode; do not skip MFA |
| Clock drift | TOTP handled within designed window with monitoring |
| Audit pipeline slow | Do not drop events; safe queue/retry |
| Session store error | Do not treat unverifiable sessions as trusted |
| Recovery service unavailable | Do not reset factors via backdoors |

## 13. Pre-Rollout Testing

Before enabling for real users, confirm functionality, security, operations, and support readiness.

### Readiness Checklist

- [ ] Threat model and scope reviewed.
- [ ] Test cases exist for enrollment, authentication, change, removal, and recovery.
- [ ] Supported factors tested individually by type.
- [ ] Replay, brute force, rate limits, and challenge expiry tested.
- [ ] Session/token revocation behavior verified.
- [ ] Helpdesk/admin workflows tested for permissions and auditing.
- [ ] Recovery paths have safe fallback options.
- [ ] Accessibility and usability evaluated.
- [ ] Notifications and audit logs operational.
- [ ] Dashboards and alerts for enrollment/authentication errors ready.
- [ ] Support runbooks and escalation rosters updated.
- [ ] Rollback/kill switch tested.
- [ ] Pilot cohort and stop criteria defined.
- [ ] Designated rollout owner and go/no-go decision maker assigned.

### Pre-Production Gate

Do not roll out broadly while critical defects remain, such as:

- Actors who have not proven control can enroll a factor.
- Recovery can bypass identity verification.
- Revoked factors are still accepted.
- Challenges or recovery codes can be replayed.
- MFA can be disabled via overly broad helpdesk permissions.
- Sessions/tokens are not handled per policy after compromise.
- System fails open when MFA dependencies fail without an approved risk decision.

## 14. Phased Rollout Strategy

MFA rollouts must minimize locking out legitimate users and limit attackers' ability to exploit the transition period.

### Suggested Phases

| Phase | Scope | Objective |
|---|---|---|
| **Lab / test** | Test accounts and test environment | Verify functionality, security, and failure modes |
| **Internal pilot** | Selected employees/groups | Verify guides, support, and telemetry |
| **Opt-in cohort** | Voluntary or high-readiness users | Gather feedback and measure completion rates |
| **Risk-based rollout** | High-risk accounts or actions | Prioritize protecting critical accounts |
| **Progressive enforcement** | Expand by cohort and conditions | Increase coverage under control |
| **Steady state** | Target scope | Monitor, handle exceptions, and improve |

Cohort order and size must rely on risk models, readiness, and support capacity. Do not choose arbitrary rollout percentages without knowing traffic, support capacity, and error impact on users.

### Cohort-Based Rollout

Cohorts can be segmented by:

- Staff or internal user groups.
- Admin/privileged account groups.
- Service or tenant.
- Authenticator type.
- Users with compatible devices.
- Risk tier and support capacity.

Privileged accounts generally require higher protection and separate controlled rollouts. Do not extrapolate from a standard user pilot that admin protection procedures meet requirements.

## 15. Telemetry and Rollout Tracking Metrics

Track adoption, authentication quality, errors, and attack indicators.

| Metric | Meaning | Segment by |
|---|---|---|
| Enrollment start/completion rate | Rate of starting and finishing registration | Cohort, authenticator, platform |
| Enrollment failure rate | Errors during factor binding | Step, error category |
| MFA challenge success rate | Rate of completed challenges | Method, risk group |
| Challenge abandonment | Users abandoning challenges | Method, device, step |
| Recovery request rate | Frequency of recovery requests | Cohort, reason |
| Recovery success/failure | Recovery outcomes | Path, approval type |
| Helpdesk reset rate | Frequency of assisted resets | Team, reason, trend |
| Factor replacement rate | Frequency of factor replacements | Method, device lifecycle |
| Replay/rate-limit events | Indicators of replay or abuse | Account, source, time window |
| Lockout rate | Accounts locked due to MFA | Cohort, reason |
| Notification delivery | Push/SMS/email sent/received | Provider, latency, failure |
| Support contact rate | MFA-related support inquiries | Cohort, issue type |

### Telemetry Principles

- Define denominators and measurement windows for every metric.
- Do not automatically attribute low enrollment to user resistance; it may stem from devices, instructions, or system bugs.
- Distinguish user errors, provider failures, configuration errors, and attack signals.
- Never log OTPs, secrets, recovery codes, or sensitive data into analytics.
- Restrict dashboard access and retention periods per policy.
- Cross-check metrics against support feedback and test evidence.

## 16. Stop Conditions, Rollback, and Exceptions

MFA rollback requires caution: turning off a broad security control can introduce greater risk than the rollout issue itself. Therefore, prepare plans upfront and favor narrowly scoped remediation.

### Stop Conditions

- Rate of legitimate users unable to authenticate exceeds approved thresholds.
- Recovery flows show signs of bypassing identity proofing.
- Revoked factors are still accepted.
- Replay, unauthorized enrollment, or abnormal resets detected.
- Widespread notification provider outage prevents challenges from completing.
- Helpdesk queue exceeds safe handling capacity.
- Audit or telemetry is insufficient to monitor risk shifts.
- Unintended impact on privileged accounts or critical systems.

Thresholds must be defined pre-rollout based on baselines, service criticality, and support capacity; do not apply a single number to every organization.

### Response Plan

1. Pause expansion to new cohorts.
2. Keep safely operating controls active.
3. Identify whether the defect belongs to the cohort, authenticator, provider, or policy.
4. Apply an approved fallback option with appropriate assurance.
5. Disable or relax policy only with risk owner and authorized approval.
6. Communicate to users and support according to audience.
7. Gather evidence and verify account state.
8. Resume rollout only after stop conditions are resolved and gates are re-evaluated.

### Exception Management

Some users may be unable to use standard MFA methods for a period of time. Exceptions require:

- Specific justification and account scope.
- Authorized approver.
- Proportionate compensating controls.
- Expiration date.
- Tracking owner and review date.
- Audit trail and relevant notifications.

Never create permanent exceptions or let helpdesk unilaterally disable MFA without review.

## 17. Sample Test Plan and Rollout Record

### Test Plan YAML

~~~yaml
test_plan:
  id: MFA-LIFECYCLE-TEST-004
  scope: "General MFA lifecycle"
  environment: "approved-test-environment"
  owner: "Identity security team"
  objectives:
    - "Verify enrollment proof of possession"
    - "Verify factor replacement and revocation"
    - "Verify recovery identity proofing"
    - "Verify session and token handling"
  methods:
    - "TOTP"
    - "WebAuthn"
    - "Push"
  test_groups:
    - enrollment
    - authentication
    - factor_change
    - factor_removal
    - recovery
    - session_revocation
    - abuse_resistance
  exit_criteria:
    - "No critical bypass"
    - "All factor changes have audit evidence"
    - "Recovery meets approved assurance policy"
    - "Session behavior matches policy"
  evidence_location: "approved-test-evidence-store"
  secrets_in_evidence: false
~~~

### Rollout Record YAML

~~~yaml
rollout:
  id: MFA-ROLLOUT-004
  owner: "Identity platform owner"
  policy_version: "approved-policy-version"
  cohorts:
    - name: "internal-pilot"
      entry_gate: "Readiness and support coverage approved"
      status: planned
    - name: "privileged-accounts"
      entry_gate: "Strong authenticator and recovery controls verified"
      status: planned
    - name: "general-users"
      entry_gate: "Pilot metrics and stop conditions reviewed"
      status: planned
  monitoring:
    metrics:
      - enrollment_completion
      - authentication_failure
      - recovery_request_rate
      - helpdesk_reset_rate
      - suspicious_factor_change
    review_owner: "Security operations"
  stop_conditions:
    - "Unauthorized factor enrollment"
    - "Recovery bypass"
    - "Revoked factor accepted"
    - "Material authentication outage"
  rollback:
    mode: "Pause cohort expansion; use approved recovery/fallback"
    approver: "Risk owner"
  communications:
    owner: "Identity communications lead"
    support_runbook: "approved-runbook-reference"
~~~

Values in these templates are placeholders. Never put secrets, OTPs, or recovery codes into test plans or rollout records.

## 18. Comprehensive Practical Example

### Scenario

An organization prepares to enable MFA for internal users. The pilot shows successful TOTP enrollments, yet several users who changed phones cannot access their accounts. Helpdesk proposes resetting MFA after verifying via corporate email.

### Questions to Resolve

1. Has enrollment checked proof of possession and challenge expiry?
2. Does the phone replacement process verify via an existing factor or an approved recovery path?
3. Is corporate email sufficiently strong evidence under the threat model?
4. What is the limit of helpdesk authority to reset MFA?
5. Does a reset revoke old sessions/tokens or old factors per policy?
6. Are users notified and required to enroll a new factor?
7. Can the pilot expand while the recovery path remains unverified?

### Handling Approach

- Pause expansion if recovery represents a critical gap.
- Use test accounts to reproduce the device-replacement flow.
- Review identity proofing and helpdesk authorization.
- Design a recovery path with appropriate assurance.
- Test revocation, sessions/tokens, and notifications.
- Train helpdesk according to approved procedures.
- Re-run tests and review evidence before opening the next cohort.

Do not abandon MFA entirely just because one group experiences issues if scope can be contained and the recovery flow safely fixed. Conversely, do not continue rolling out merely because enrollment rates look good while recovery remains unprotected.

## 19. Common Mistakes When Testing and Deploying MFA

| Mistake | Consequence | Better practice |
|---|---|---|
| Testing only successful login | Misses enrollment, change, and recovery bypasses | Test the entire lifecycle |
| Factor active before proof of possession | Attackers can link uncontrolled factors | Activate only after verification |
| Recovery weaker than MFA | Recovery becomes an account takeover bypass | Evaluate assurance and identity proofing |
| Unaudited helpdesk resets | Unauthorized changes cannot be traced | Least privilege, approval, and audit |
| Failing to revoke old factors | Lost devices can still authenticate | Verify revocation and sessions |
| Not testing replay/rate limits | OTPs/recovery codes can be abused | Test freshness, one-time use, and abuse controls |
| Rolling out to everyone at once | Misconfigurations impact wide populations | Cohorts, gates, and stop conditions |
| Using SMS/email as default fallback | Lowers protection outside risk policy | Assess each method and assurance |
| Lacking support readiness | Users locked out and helpdesk overwhelmed | Runbooks, rosters, and pilots |
| Disabling MFA on provider error | Creates broad fail-open exposure | Approved fallback and risk owner |
| Not measuring recoveries/resets | Misses abuse signals | Telemetry and periodic reviews |
| Measuring only enrollment completion | Fails to show if factors are secure and usable | Combine security, reliability, and usability |

## 20. Self-Check Exercises

**Question 1.** A user has a valid login session but no current MFA factor. Can they add a new authenticator using only that session?

**Hint:** Follow policy and risk model. For sensitive changes, re-authentication or strong step-up is needed; do not treat an existing session as sufficient proof by default to alter factors.

**Question 2.** A user successfully used a recovery code. Can that code be reused?

**Hint:** No. Recovery codes must be one-time use; the system must mark them used atomically to defeat concurrent requests.

**Question 3.** Helpdesk verifies a caller using personal information easily found online. Is that sufficient to reset MFA?

**Hint:** No. Policy-compliant identity proofing, restricted permissions, proper approval, and an audit trail are required; public information should never be the sole proof.

**Question 4.** An old authenticator was removed, yet an old session's refresh token still works. What needs to be checked?

**Hint:** Check policy on session/token revocation after factor changes, risk level, and sync latency across systems. Do not draw conclusions solely from the old factor being removed.

**Question 5.** Enrollment completion rate is high, yet recovery requests and helpdesk resets surge. Should the rollout continue?

**Hint:** Do not expand automatically. Analyze cohorts, error types, recovery causes, and helpdesk capacity. Evaluate stop conditions and readiness before proceeding.

## 21. MFA Testing and Rollout Completion Checklist

- [ ] Scope, threat model, and testing boundaries defined.
- [ ] Enrollment activates only after proof of possession.
- [ ] TOTP, push, and public-key authenticators tested per specific characteristics.
- [ ] Challenge expiry, replay, and rate limiting tested.
- [ ] Adding, replacing, and removing factors have appropriate step-up.
- [ ] Old factors are revoked per policy and no longer accepted.
- [ ] Recovery codes are one-time use, protected, and absent from logs.
- [ ] Helpdesk/admin resets have identity proofing, least privilege, and audit.
- [ ] Sessions, refresh tokens, and trusted devices handled properly after changes.
- [ ] Lost devices, recovery channel changes, and interrupted recovery tested.
- [ ] Accessibility and usability evaluated.
- [ ] Dependency failures do not automatically cause MFA to fail open.
- [ ] Telemetry, dashboards, alerts, and support runbooks in place.
- [ ] Pilot cohort has readiness gates and an owner.
- [ ] Stop conditions, fallbacks, and rollbacks approved and tested.
- [ ] Exceptions have scope, approver, expiry, and review.
- [ ] Evidence contains no OTPs, secrets, or recovery codes.
- [ ] Expand only once critical security gaps are resolved.

**The output of a sound MFA testing and rollout effort** is evidence that legitimate users can enroll, use, change, and recover factors safely; revoked factors no longer authenticate; helpdesk processes do not become bypasses; and the organization can scale by cohort with clear telemetry, support, stop conditions, and fallback plans.
