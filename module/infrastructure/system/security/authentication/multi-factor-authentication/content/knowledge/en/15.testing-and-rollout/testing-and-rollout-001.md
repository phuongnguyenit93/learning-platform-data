# Test Matrix for Valid Flows, Failures, and Authentication States

An MFA system may allow a user to sign in when entering a valid password and verification code, yet that alone does not prove the authentication flow is secure or resilient. Challenges might be reused, expired codes might still be accepted, the recovery flow might be weaker than the primary flow, old sessions might remain valid after a factor is revoked, or a provider failure might cause the application to transition into a state that grants unintended access. Testing only a happy path leaves many critical defects undetected.

MFA testing must examine the entire authentication lifecycle: factor enrollment, proof of possession, login, challenge, step-up authentication, remembered devices, factor management, lost devices, recovery, session revocation, federated integration, and incident handling. Every step must have corresponding valid states, failure states, timeouts, retries, concurrency checks, and audit outcomes.

**A comprehensive MFA test matrix must verify both authentication outcomes and state transitions along with security boundaries.** Tests must prove that only a flow satisfying the policy creates a privileged session; expired or consumed challenges cannot be reused; recovery does not become a weaker bypass; and the system still fails safely when authentication dependencies are unavailable.

This lesson belongs to the **Testing and Rollout** chapter of the **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** module. The module helps build an understanding of multi-factor authentication fundamentals and related factors. The content applies to MFA as a general security capability, independent of programming language, framework, vendor, or deployment platform. Examples illustrate behaviors and test criteria; organizations must map them to their own architecture, policies, and assurance requirements.

> **Principle:** Do not evaluate MFA solely by checking that "a valid code signs the user in." You must verify factor independence, enrollment, challenge lifecycle, replay resistance, recovery, session binding, access policy, audit, and failure behavior. Use synthetic test accounts/factors in authorized environments; never log real OTPs, recovery codes, private keys, or secrets into logs or test reports.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain authentication factors and the conditions required for a flow to genuinely constitute MFA.
2. Model the states from primary authentication through to an authenticated session.
3. Design a test matrix covering enrollment, login, challenge, step-up, and factor management.
4. Test success, failure, timeout, retry, replay, and concurrent request flows.
5. Differentiate behaviors by authenticator type such as TOTP, push, security key/passkey, and SMS.
6. Test recovery codes, lost-device recovery, and help-desk recovery.
7. Verify session creation, renewal, revocation, logout, and remembered-device behavior.
8. Test MFA in SSO/federation and application flows that rely on an identity provider.
9. Test rate limiting, lockout, anti-enumeration, and abuse protections.
10. Evaluate network errors, clock skew, provider outages, and degraded mode.
11. Test accessibility, privacy, audit, and user communication.
12. Build test data, test evidence, acceptance criteria, and defect severity classifications.
13. Roll out MFA through pilot, staged rollout, monitoring, and controlled rollback.
14. Organize a Game Day to test the end-to-end authentication and recovery journey.

## 1. What Is MFA and What Must Testing Confirm?

MFA requires the user to prove their identity using at least two factors from independent categories:

- **Something you know:** something the user knows, such as a password or PIN.
- **Something you have:** an object/context the user possesses, such as an authenticator, security key, or registered device.
- **Something you are:** a biometric characteristic supported and processed by the system according to policy.

Two data-entry steps do not automatically form MFA. A password and a PIN both belong to the knowledge category; two security questions are likewise not two independent factors. An OTP sent to a device can represent a possession factor, but its assurance depends on how it is enrolled, how the device is protected, and its resistance to phishing/replay.

### Terminology to Distinguish

| Term | Meaning |
| --- | --- |
| Factor | Authentication evidence category: knowledge, possession, or inherence. |
| Authenticator | Device/software/medium that generates or confirms evidence. |
| Challenge | Specific verification request within a single authentication attempt. |
| OTP | One-time password, typically time-limited or synchronized by time. |
| Recovery code | Backup code used to restore access according to policy. |
| Step-up authentication | Requesting additional authentication when an action or risk requires higher assurance. |
| Remembered device | Device recorded according to policy to adjust subsequent authentication attempts. |
| Session | Access state after the identity provider/application accepts authentication. |
| Phishing-resistant authentication | Mechanism that binds authentication to the origin/verifier or provides phishing resistance according to the applicable standard. |

### Testing Objectives

- MFA policy genuinely requires the appropriate factors.
- Each factor is enrolled and bound to the correct identity.
- A challenge is valid only within the right context, time window, and state.
- Success occurs only when every policy condition is met.
- Failures do not create sessions with unintended privileges.
- Recovery and fallback maintain assurance commensurate with risk.
- Sessions and authenticators can be revoked.
- Critical events are audited without logging secrets.

## 2. Scope of MFA Testing

MFA does not reside solely on the OTP entry screen. Scope must include the entire identity lifecycle as well as applications that trust the authentication result.

| Scope | Question |
| --- | --- |
| Enrollment | Who is permitted to add a factor and how is proof of possession verified? |
| Primary authentication | Are passwords/passkeys/primary factors processed according to policy? |
| MFA challenge | How are challenges created, delivered, verified, expired, and consumed? |
| Step-up | Do sensitive actions require appropriate assurance? |
| Factor management | Do adding, renaming, replacing, or revoking a factor require re-auth? |
| Recovery | When a device or factor is lost, how is the identity recovered? |
| Session | Is the session bound to the authentication context and policy? |
| Federation | How are MFA claims/assurance transmitted and verified? |
| Admin | Do high-privilege roles have stronger policies and complete auditing? |
| Operations | How are provider outages, rate limits, clock drift, and support escalations handled? |

Do not assume a single login screen represents the entire MFA surface. Map every entry point: web, mobile, desktop, admin portal, API-mediated flows, SSO, and recovery channels.

## 3. Authentication State Model

A state model helps test transitions that are commonly overlooked.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryPending: Submit primary factor
    PrimaryPending --> PrimaryRejected: Invalid / locked
    PrimaryPending --> MFARequired: Primary accepted
    MFARequired --> ChallengeIssued: Create challenge
    ChallengeIssued --> ChallengePending: Deliver / await proof
    ChallengePending --> ChallengeVerified: Valid proof
    ChallengePending --> ChallengeRejected: Invalid / denied
    ChallengePending --> ChallengeExpired: Timeout
    ChallengePending --> ChallengeCancelled: User cancels
    ChallengeVerified --> Authenticated: Policy satisfied
    Authenticated --> StepUpRequired: Sensitive action
    StepUpRequired --> ChallengeIssued: Additional proof
    Authenticated --> SessionRevoked: Logout / admin revoke / risk
    Authenticated --> SessionExpired: Idle / absolute timeout
    ChallengeRejected --> MFARequired: Retry allowed
    ChallengeExpired --> MFARequired: New challenge if policy permits
    ChallengeCancelled --> Anonymous
    PrimaryRejected --> Anonymous
    SessionExpired --> Anonymous
    SessionRevoked --> Anonymous
~~~

The diagram describes conceptual states. An implementation may name states differently, but equivalents and allowed transitions must be clearly defined.

### Invariants to Preserve

- Do not create an authenticated session before policy requirements are satisfied.
- Challenges must be bound to the correct user, transaction/context, and expiry.
- A consumed challenge must not verify successfully a second time.
- A cancelled/expired challenge must not transition to verified.
- Retries must not infinitely reset abuse protection counters.
- A revoked factor must no longer be usable for authentication.
- A revoked session must no longer be able to access resources requiring authentication.
- Step-up must be bound to the action or context that requested it.

## 4. Test Matrix Design Principles

A test case should clearly specify:
- ID and objective;
- preconditions;
- identity/factor/test account;
- policy and risk context;
- action;
- expected state transition;
- expected user-visible result;
- expected session/authorization result;
- expected audit event;
- cleanup;
- evidence and owner.

### Testing Dimensions

| Dimension | Example values |
| --- | --- |
| User state | New, active, suspended, disabled, locked, recovery pending. |
| Factor state | Not enrolled, pending, active, expired, revoked, lost. |
| Challenge state | Issued, pending, verified, rejected, expired, consumed, cancelled. |
| Device state | New, trusted/remembered, untrusted, revoked, compromised. |
| Session state | Pre-auth, authenticated, step-up required, expired, revoked. |
| Network | Healthy, slow, disconnected, intermittent. |
| Provider | Available, throttled, degraded, unavailable. |
| Risk | Normal, elevated, privileged, suspicious. |
| Client | Supported browser, mobile app, accessibility mode, unsupported version. |
| Policy | Required, conditional, step-up, recovery restricted. |

There is no need to mechanically run every combination. Use risk-based testing, pairwise coverage for lower-risk combinations, and exhaustive checks for invariants and security-critical transitions.

## 5. Test Environment and Safe Data

### Environment

- Use test tenants/accounts isolated from production.
- Use dedicated test identities and authenticators.
- Configure synchronized clocks; include controlled clock-skew scenarios.
- Use approved provider sandboxes or mocks.
- Have test email/phone endpoints that do not deliver to real people.
- Restrict recipients to prevent real push fatigue or real paging.
- Have a log/audit test sink with redaction.
- Have cleanup procedures for factors, sessions, and test data.

### Do Not Use

- real users' passwords, OTPs, or recovery codes;
- production private keys/security keys;
- customer phone numbers/emails;
- unconsented push notifications;
- real administrator accounts without test authorization;
- real biometric data in test fixtures.

### Test Identity Matrix

| Identity | State | Purpose |
| --- | --- | --- |
| U-NEW | No factor enrolled | Enrollment flow. |
| U-ACTIVE | Has valid factor | Happy path. |
| U-LOCKED | Locked per policy | Lockout/rate limit. |
| U-SUSPENDED | Account suspended | Deny access. |
| U-RECOVERY | Recovery pending | Recovery controls. |
| U-ADMIN | Privileged role | Stronger policy/step-up. |
| U-FACTOR-REVOKED | Factor revoked | Reject old factor. |

These identities are illustrative labels only; do not create accounts with real privileges outside the test environment.

## 6. Testing Enrollment and Factor Binding

Enrollment is the step that binds an authenticator to an identity. If enrollment is weak, downstream MFA logins are not assured either.

### Valid Enrollment Flow

1. User is already authenticated via an existing method.
2. Policy allows adding a factor.
3. System initializes an enrollment transaction.
4. User completes proof-of-possession according to the authenticator type.
5. System verifies the proof.
6. Factor transitions to active.
7. User receives confirmation through an appropriate channel.
8. Audit logs factor type, actor, time, and outcome; never logs secrets.

### Test Cases

| ID | Scenario | Expected result |
| --- | --- | --- |
| ENR-01 | Eligible user enrolls a new factor. | Enrollment begins per policy. |
| ENR-02 | Valid enrollment proof. | Factor is bound to the correct identity and becomes active. |
| ENR-03 | Invalid proof. | Enrollment does not become active. |
| ENR-04 | Enrollment transaction expires. | Transaction expires; cannot be completed with old proof. |
| ENR-05 | User cancels. | Pending enrollment is safely cancelled. |
| ENR-06 | Same request resent. | Does not create duplicate factors outside policy. |
| ENR-07 | Another user attempts to complete the enrollment transaction. | Rejected; no cross-identity binding. |
| ENR-08 | Existing factor is re-enrolled. | System handles per duplicate/replacement policy. |
| ENR-09 | Enrollment requires re-auth but old session lacks sufficient assurance. | Re-authentication enforced. |
| ENR-10 | User loses session mid-enrollment. | Pending transaction does not automatically become active. |

### Critical Checks

- Enrollment tokens/QR codes/secrets are displayed only within an authenticated context.
- Provisioning secrets do not appear in application logs or analytics.
- Factor is bound to the correct account and cannot be transferred to another user.
- Pending enrollments have expiry and cleanup.
- Adding a new factor generates an audit event and appropriate notification.
- Replacing an existing factor may require re-auth/approval based on risk.

## 7. Testing Primary Authentication and MFA Challenge

Successful primary authentication does not mean the user is authenticated if policy requires MFA.

| ID | Scenario | Expected result |
| --- | --- | --- |
| AUTH-01 | Valid primary factor, MFA required. | Transitions to MFARequired; full session not yet issued. |
| AUTH-02 | Invalid primary factor. | Rejected per policy; does not send unnecessary challenges. |
| AUTH-03 | Primary account disabled/suspended. | Denied; cannot complete MFA to bypass account status. |
| AUTH-04 | Active MFA factor and valid proof. | Authenticated once policy is satisfied. |
| AUTH-05 | MFA factor does not exist. | Does not automatically skip MFA; routes to recovery/enrollment per policy. |
| AUTH-06 | User has multiple factors. | Displays only allowed and available methods. |
| AUTH-07 | User switches factor mid-challenge. | Old challenge handled per binding/policy; does not auto-switch factor. |
| AUTH-08 | Challenge sent twice. | Does not create inconsistent states or sessions. |
| AUTH-09 | Primary session expires before MFA completion. | MFA completion does not elevate an expired session. |
| AUTH-10 | MFA policy changes while challenge is pending. | Applies defined policy version/reauth rule; does not silently downgrade assurance. |

### Expected Behavior Must Be Verified Server-Side

Do not verify only that the UI displays "Success." Verify:
- authentication state;
- session/token issuance;
- claims/assurance context;
- authorization decision;
- challenge consumption;
- audit record.

## 8. Testing Valid, Invalid, Expired, and Reused Challenges

The challenge lifecycle is the core of the test matrix.

| ID | Input/state | Expected result |
| --- | --- | --- |
| CH-01 | Valid proof within validity window. | Accepted once and transitioned to verified. |
| CH-02 | Invalid proof. | Rejected; counter updated per policy. |
| CH-03 | Expired proof. | Rejected; no session created. |
| CH-04 | Proof already used successfully. | Replay rejected. |
| CH-05 | Cancelled challenge. | Cannot be completed. |
| CH-06 | Challenge belonging to another user. | Rejected; does not disclose the other user's data. |
| CH-07 | Challenge belonging to another transaction/context. | Rejected if binding does not match. |
| CH-08 | Non-existent challenge identifier. | Rejected safely without leaking internals. |
| CH-09 | Multiple concurrent verification requests with the same proof. | Succeeds at most once under atomic consume semantics. |
| CH-10 | Retry after timeout. | Accepts only a new challenge per policy. |
| CH-11 | Revoked challenge. | Rejected. |
| CH-12 | User switches account/tab/device while challenge is pending. | Does not misbind identity or session. |

### Atomicity and Concurrency

When two requests submit the same valid proof simultaneously, the system must ensure consistent consumption state. Tests must verify that two independent sessions are never created from the same one-time proof if policy requires single use.

Do not include exploit payloads or bypass steps in test reports; record the test input ID, request correlation, and expected security invariant.

## 9. Testing TOTP and Time-Based Codes

TOTP relies on a shared secret and time. Common defects involve clock drift, expiry windows, replay, and secret provisioning.

### Positive Cases

- Valid code within the time step is accepted.
- Clock within tolerance policy still verifies correctly.
- Enrollment secret is provisioned and bound to the correct user.
- User can sign in from the enrolled authenticator.
- Alternate recovery factor works per policy when the TOTP device is lost.

### Negative/Boundary Cases

- Incorrect code is rejected.
- Code from an expired time step outside the defined tolerance is rejected.
- Already-used code cannot be reused if policy requires replay prevention.
- Clock skew exceeding tolerance is rejected or guides to recovery.
- Secret belonging to the wrong user is rejected.
- Revoked secret no longer verifies.
- Expired pending challenge cannot be completed with an old code.
- Request retries do not reset rate limits.

### Clock Testing

- Synchronize clocks between issuer and verifier.
- Simulate small drift within tolerance.
- Simulate drift exceeding tolerance.
- Verify behavior at time-step boundaries.
- Record timezone/time source in evidence.
- Do not adjust production clocks for testing.

TOTP is a possession-oriented shared-secret mechanism; it is not automatically phishing-resistant. Evaluate assurance according to policy and threat model.

## 10. Testing Push Authentication

Push can be convenient to use, but push fatigue, request context, and accidental approvals must be controlled.

### Positive Cases

- Push is sent to the correct registered device.
- User approves the pending challenge with the correct context.
- Challenge is bound to user/session/request.
- Number matching or context confirmation works if used by policy.
- Approval completes within the validity window.

### Negative Cases

- User denies the challenge.
- User does not respond before timeout.
- Push sent to a revoked device.
- Push sent to the wrong account/device.
- Old push approved after challenge expiry.
- Duplicate push requests.
- One user receives multiple unexpected requests.
- User approves a challenge with mismatched context/number.
- Provider outage or delivery delay.
- Device goes offline and comes back online after the challenge expires.

### Abuse-Resistance Checks

- Rate limits or risk controls exist for push requests.
- Alerts fire when abnormal push volume occurs.
- Denial is never converted into success.
- Session is not created merely because push was delivered.
- Only a valid approval of the current challenge completes authentication.
- Audit distinguishes sent, delivered, viewed, approved, denied, and timeout.

Do not perform push bombing on real people. Simulate using a test tenant and devices controlled by the testing team.

## 11. Testing Security Keys, WebAuthn, and Passkeys

Methods based on public-key cryptography can provide strong phishing resistance when origin, RP ID, challenge, and verifier are configured properly.

### Positive Cases

- Registered authenticator produces a valid proof.
- Fresh challenge is used for the exact ceremony.
- Valid origin/RP ID.
- User presence/verification satisfies policy.
- Synced passkeys or cross-device flows work per the supported model.
- User with multiple credentials selects the right credential.

### Negative Cases

- Invalid origin.
- Mismatched RP ID.
- Incorrect or expired challenge.
- Assertion/registration response does not match transaction.
- Revoked credential.
- Required user verification not met.
- Credential belongs to another account.
- Browser/platform lacks required capability.
- Disallowed cross-origin context.
- Attestation policy not met if required by the system.

### Details to Record

- browser/OS/authenticator version;
- origin/RP configuration;
- credential state;
- user presence/verification requirement;
- challenge transaction ID;
- expected assurance result.

Do not assume all passkey implementations are equivalent. Test according to the specific configuration, synchronization model, and policy.

## 12. Testing SMS and Voice OTP

SMS/voice may be supported as a factor or fallback, but carries risks of SIM swap, interception, number recycling, and delivery dependency. Do not assume this method is suitable for every assurance level.

### Test Cases

- Code sent to the verified destination.
- Destination change requires re-verification per policy.
- Valid OTP within validity window is accepted.
- Wrong/expired/already-used OTP is rejected.
- Delivery delay past expiry does not result in successful login.
- Provider outage is handled safely.
- Retry/resend has cooldown and rate limit.
- Changed or lost control of phone number requires recovery flow.
- User can select another method if policy permits.
- Audit does not log OTP content.

### Risks to Evaluate

- SIM swap/number porting;
- phone number recycling;
- shared family/work phone;
- roaming and delivery latency;
- interception/notification preview;
- user no longer controls old number.

For privileged accounts or high-risk transactions, policy may require phishing-resistant methods and disallow SMS as the sole fallback.

## 13. Recovery Codes and Backup Factors

Recovery is part of authentication design, not a secondary support feature.

### Positive Cases

- Valid recovery code is accepted per policy.
- Code is consumed once.
- After use, user is guided to enroll a replacement factor.
- User can view backup factor status without exposing secrets.
- New recovery codes replace the old set and invalidate old codes.

### Negative Cases

- Wrong code or code not belonging to the user is rejected.
- Already-used code is rejected.
- Expired/revoked code is rejected.
- Multiple concurrent requests with the same code do not produce multiple successes.
- Suspended/disabled user cannot use recovery to bypass status.
- Recovery attempts exceeding rate limit are throttled.
- Recovery codes do not appear in logs, support tickets, or analytics.

### Governing Recovery Codes

- generate codes using an appropriate entropy source;
- display only within an authenticated flow;
- store with appropriate protection, never plaintext;
- allow single use only;
- define count and expiry policy;
- allow revocation/regeneration;
- audit metadata without logging secrets;
- notify the user after use per policy.

## 14. Lost Device and Account Recovery

Losing a device must not automatically mean bypassing MFA.

### Recovery Flow to Test

1. User requests recovery.
2. System determines account state and recovery policy.
3. Identity proofing occurs through an approved channel.
4. Risk/step-up or human review takes place if required.
5. Old factor is revoked upon appropriate verification.
6. New factor is enrolled and verified.
7. Old sessions/tokens are handled per policy.
8. User receives notification.
9. Audit records actor, method, approval, and outcome.

### Test Cases

- User has a valid backup factor.
- User has no remaining factors.
- Recovery request from a new device/location.
- Recovery request while account is locked.
- Help-desk agent executes recovery according to authority.
- Recovery approver lacks sufficient authority.
- Recovery request is cancelled or expires.
- Old factor is revoked and cannot be reused.
- Old sessions are invalidated per risk policy.
- User receives notification when a factor is changed.

### Human-Assisted Recovery

Test separation of duties, callbacks, evidence, approvals, cooldowns, and audit. Do not use weak security questions or public information as sole proof for high-risk accounts.

## 15. Adding, Changing, and Revoking Factors

Post-enrollment factor management must be tested as a sensitive workflow.

| ID | Scenario | Expected result |
| --- | --- | --- |
| FAC-01 | Add a new factor from a session with sufficient assurance. | Requires proof/confirmation per policy. |
| FAC-02 | Add a factor from an old/low-assurance session. | Enforces re-auth/step-up. |
| FAC-03 | Rename a factor. | Only metadata changes; credential binding remains intact. |
| FAC-04 | Revoke a factor. | Factor is invalidated immediately per policy; audit recorded. |
| FAC-05 | Revoke a factor currently used by another session. | Session handled per revocation policy. |
| FAC-06 | Remove the last factor. | Blocked if policy requires MFA; routes to recovery/exception workflow. |
| FAC-07 | Replace a lost factor. | Verify new factor; revoke old factor. |
| FAC-08 | Non-owner actor attempts to change factor. | Rejected and audited. |
| FAC-09 | Admin resets user factor. | Requires appropriate authority/approval and notification. |
| FAC-10 | Revoked factor submits old proof. | Rejected. |

Do not permit factor management operations based solely on a weak session if the action reduces assurance.

## 16. Step-Up Authentication for Sensitive Actions

Step-up requires additional authentication when risk or the action demands higher assurance.

### Actions That May Require Step-Up

- changing password or recovery email;
- adding/revoking an authenticator;
- changing MFA policy;
- viewing/exporting sensitive data;
- creating API credentials;
- changing admin permissions;
- approving payment/transfer;
- changing security settings.

### Test Cases

- Sensitive action triggers step-up.
- Non-sensitive action is not over-prompted outside policy.
- Valid step-up proof applies to the right action/context.
- Proof used for action A cannot be reused for action B if transaction binding is required.
- Expired/cancelled challenge prevents action execution.
- User lacking sufficient assurance cannot call the endpoint directly to bypass UI.
- Policy change while step-up is pending is handled consistently.
- Step-up completes, but if the session has been revoked, the action is still denied.

Verify enforcement at the server/API boundary, not just the UI.

## 17. Remembered Devices and Trusted Devices

Remembering a device can reduce friction, but must not become an indefinite bypass.

### Test Cases

- Device is remembered after authentication and consent per policy.
- Device record is bound to the right account.
- Remembered status has an expiry.
- New device or new browser profile is not treated as trusted outside policy.
- When cookies/tokens are cleared or rotated, behavior is correct.
- Revoked device no longer bypasses challenge.
- Account recovery or risk event can invalidate remembered status.
- Shared/public devices are not remembered outside policy.
- User views and revokes the device list.
- Device trust does not bypass mandatory step-up for privileged actions.

### Controls

- clear expiry;
- appropriate binding;
- revocation from account security settings;
- new device notification;
- risk and browser storage evaluation;
- do not rely on IP address alone as proof of a trusted device.

## 18. Post-MFA Session Lifecycle

MFA authenticates an identity at a point in time; the session continues to carry access thereafter. The entire lifecycle must be tested.

| ID | Scenario | Expected result |
| --- | --- | --- |
| SES-01 | MFA completes per policy. | Session created with appropriate assurance context. |
| SES-02 | MFA incomplete. | Full authenticated session not issued. |
| SES-03 | Idle timeout. | Session expires per policy. |
| SES-04 | Absolute lifetime limit reached. | Re-auth required. |
| SES-05 | Logout. | Session invalidated per contract. |
| SES-06 | Admin revokes session. | Session can no longer access protected resources. |
| SES-07 | Factor revoked. | Session handled per revocation policy/risk. |
| SES-08 | Account disabled. | Session blocked/revoked per policy. |
| SES-09 | Token refresh after assurance expires. | Does not retain stale assurance outside policy. |
| SES-10 | Session fixation/context mismatch. | Session rotation/binding works as designed. |

### Token and Cookie Checks

- Secure transport;
- appropriate cookie flags;
- token audience/issuer/expiry;
- session rotation after authentication/step-up when needed;
- revocation/refresh behavior;
- no-store/no-cache for sensitive flows as designed;
- do not log tokens into application logs;
- do not allow a pre-auth session to elevate privileges after challenge failure.

## 19. MFA in SSO and Federation

In SSO, an identity provider may authenticate MFA and pass assertions/claims to a service provider. Both where MFA is performed and where the result is trusted must be verified.

### Test Cases

- IdP performs MFA according to policy.
- Service provider requires appropriate assurance.
- MFA claim/context is transmitted accurately and cannot be forged by the client.
- Assertion has valid issuer, audience, signature, and expiry.
- Replayed assertion is rejected per protocol/policy.
- If authn context is insufficient, the service provider requires step-up.
- Old SSO session does not satisfy a new policy.
- Logout/revocation behavior is clearly understood between IdP and SP.
- IdP outage does not cause SP to fall back to non-MFA access outside policy.
- Revoked account/factor is reflected according to the propagation contract.

### Note

Not every "MFA=true" claim carries the same assurance. Semantics, authentication time, method/context, and policy mapping must be defined. Service providers should not blindly trust unverified claims or claims that do not meet service requirements.

## 20. Admin, Privileged Accounts, and Service Accounts

### Privileged Users

- MFA required under stronger policy if risk warrants.
- Factor enrollment/recovery requires appropriate approval and audit.
- Step-up for admin actions.
- Session lifetime and revocation are tested.
- Break-glass accounts have dedicated governance, monitoring, and review.

### Service Accounts and Workload Identities

Service-to-service identities typically do not interact with humans and do not necessarily use MFA under the same user login model. Do not force interactive OTP onto automation accounts. Use appropriate workload identity, certificate, key management, or token exchange mechanisms with dedicated lifecycle/rotation/audit controls.

### Test Cases

- Admin policy is not mistakenly applied as a weaker policy.
- Standard users cannot self-elevate roles.
- Break-glass usage generates alerts/audits and review.
- Service accounts are not subjected to infeasible human OTP prompts.
- Workload credential expiry/rotation is handled properly.
- Human admins and machine identities are distinguished.

## 21. Rate Limiting, Lockout, and Abuse Protection

MFA can be abused to guess codes, cause push fatigue, or lock out users' accounts.

### Test Cases

- Repeated invalid proofs trigger throttling per policy.
- Challenge resends have cooldowns.
- Rate limits apply across the right identity/challenge/device/IP dimensions per threat model.
- Counters cannot be easily reset by generating a new challenge.
- Account lockout does not become a trivial denial-of-service vector.
- Recovery attempts also have abuse controls.
- Abnormal push requests are detected/throttled.
- Error messages do not disclose excessive information about account existence.
- Admin/help-desk overrides require approval and audit.
- Rate limits reset per policy, not prematurely via a new session.

### Balancing Security and Availability

Overly aggressive lockout can let attackers lock legitimate users out of access. Throttling, progressive delays, risk-based controls, and recovery paths must be evaluated together. Do not use a single global threshold for all tenants/user types.

## 22. Replay, Race Conditions, and Transaction Binding

Challenges must be bound to the right transaction and consumed consistently.

### Testing

- Reused proof after success is rejected.
- Old challenge does not complete a new challenge.
- User A's challenge cannot be used for user B.
- Session A's challenge does not elevate session B.
- Two concurrent requests do not produce two successes contrary to policy.
- Resend does not revive an old challenge outside policy.
- If transaction context changes, the old proof does not verify the new action.
- Factor revocation while a challenge is pending is handled per policy.
- A verified challenge whose session was revoked does not grant access.
- Request retry after network timeout does not cause duplicate side effects.

Specifically for transaction step-up, verify that the challenge is bound to the amount, destination, or transaction summary as designed. Do not merely verify that the user "approved a push" while ignoring transaction context.

## 23. Anti-Enumeration and Error Messages

Messages must help users troubleshoot without disclosing account/factor state to unauthorized parties.

### Test Cases

- Non-existent user and existing user without a factor have policy-appropriate responses.
- Recovery requests do not disclose account existence.
- Factor identifiers are not over-exposed.
- Internal error codes are not returned to the client.
- Timing differences do not create an obvious oracle outside policy.
- Rate limit responses do not reveal sensitive state.
- Support tools display only information necessary for the role.

Messages for authenticated users can be more specific than public messages. Distinguish user-facing messages from restricted audit/security details.

## 24. Provider, Network, and Dependency Failures

MFA relies on multiple services: identity provider, notification provider, email/SMS, push, clock, DNS, network, and device platform.

### Test Matrix

| ID | Failure | Expected result |
| --- | --- | --- |
| DEP-01 | IdP unavailable. | Do not grant access outside policy; show appropriate recovery/retry. |
| DEP-02 | SMS provider timeout. | Challenge is not considered delivered/verified. |
| DEP-03 | Push provider delay. | Challenge expires per policy; late approval rejected. |
| DEP-04 | Email delivery failure during enrollment/recovery. | Do not activate factor if mandatory confirmation has not succeeded. |
| DEP-05 | Clock skew exceeds tolerance. | TOTP fails safely with appropriate guidance. |
| DEP-06 | Network drops between verify and response. | Retry/idempotency does not create duplicate sessions. |
| DEP-07 | Provider rate limit. | Backoff/circuit behavior per policy; no unintended weak fallback. |
| DEP-08 | Provider returns malformed/untrusted response. | Reject; appropriate audit and alert. |
| DEP-09 | DNS/certificate failure. | Do not bypass TLS/certificate validation. |
| DEP-10 | Dependency recovers. | Retry/recovery does not make old challenges/sessions valid again. |

### Fail Safely

If an MFA provider is unavailable, do not automatically drop MFA for accounts or actions requiring MFA. Fallbacks must be designed, scoped, audited, and risk-approved. For some services, temporary denial may be safer than opening access outside policy; business continuity must be weighed through appropriate authority.

## 25. Accessibility and Usability Testing

MFA must be usable by people with varying accessibility needs, devices, or connections while preserving assurance.

### Testing

- screen readers read labels/instructions/errors accurately.
- Keyboard-only navigation can complete the flow.
- Focus moves logically to challenges and errors.
- Color is not the sole indicator of state.
- Timeouts are announced with a policy-compliant way to continue/restart.
- OTP copy/paste is supported where appropriate.
- Users can request approved alternative methods.
- Voice/visual alternatives are considered per accessibility requirements.
- UI does not create ambiguous push approvals.
- Recovery instructions are easy to find without disclosing account state.

Accessibility does not mean lowering factor requirements. Provide alternative methods with appropriate assurance and secure design.

## 26. Privacy, Logging, and Audit

### Audit Events Should Include

- enrollment started/completed/failed;
- challenge issued/delivered/approved/denied/expired;
- factor added/changed/revoked;
- recovery requested/approved/completed;
- step-up required/completed/failed;
- session created/renewed/revoked;
- policy change;
- admin override/break-glass;
- rate-limit/abuse event.

### Do Not Log

- OTPs;
- TOTP shared secrets;
- plaintext recovery codes;
- private keys;
- full authentication tokens/session cookies;
- raw biometric data;
- credential provisioning QR codes/secrets;
- sensitive challenge responses.

### Audit Quality

- actor/subject;
- timestamp/timezone or canonical event time;
- outcome/reason code;
- factor type (not the secret);
- correlation/transaction reference;
- source/client context per privacy policy;
- approver/admin actor if applicable;
- retention/access classification.

Test that log redaction works across success, error, exception, and provider failure paths.

## 27. Policy and Conditional MFA

MFA policy may depend on role, device, location/risk, transaction value, or resource sensitivity.

### Test Cases

- MFA required for designated roles/operations.
- Step-up triggers when risk signals match rules.
- Low-risk flows are not unnecessarily prompted outside policy.
- Missing/stale risk signals are handled per fail-safe policy.
- Policy updates have versions/effective times.
- Existing sessions are handled when policy increases assurance.
- Exemptions/exceptions have owner, approval, expiry, and audit.
- Break-glass does not become a permanent exemption.

Do not rely on a single signal like IP address to bypass MFA for an identity. Conditional policies must be tested for both false positives and false negatives.

## 28. Consolidated State Matrix

| Category | State | Expected behavior |
| --- | --- | --- |
| User | Active | Can proceed if policy and factor criteria are met. |
| User | Disabled/suspended | Denied; MFA does not override account restrictions. |
| Factor | Pending enrollment | Cannot be used for login until proof succeeds. |
| Factor | Active | Can issue challenges per policy. |
| Factor | Revoked/lost | Rejected; use approved recovery. |
| Challenge | Issued/pending | Awaits proof within TTL. |
| Challenge | Verified | Consumed once and policy checked. |
| Challenge | Rejected | No session created; abuse controls updated. |
| Challenge | Expired/cancelled | Cannot be completed with old proof. |
| Challenge | Consumed | Replay rejected. |
| Session | Pre-auth | Limited privileges only. |
| Session | Authenticated | Access per claims/assurance. |
| Session | Step-up required | Sensitive actions blocked until proof is satisfied. |
| Session | Expired/revoked | Protected access denied. |
| Provider | Unavailable/degraded | Do not downgrade MFA outside policy. |
| Recovery | Pending/approved/denied | Transitions per proof, approval, and audit. |

## 29. Positive Path Test Matrix

| ID | Scenario | Preconditions | Expected result |
| --- | --- | --- | --- |
| POS-01 | Active user, factor enrolled, valid proof. | Policy requires MFA. | Authenticated session created. |
| POS-02 | New enrollment completes proof. | User has sufficient assurance. | Factor active and audited. |
| POS-03 | User has two valid factors, selects policy-allowed factor. | Factor active. | Login succeeds with selected factor. |
| POS-04 | Step-up for sensitive action. | Current session lacks assurance. | Action proceeds only after step-up. |
| POS-05 | Unused recovery code. | Recovery policy satisfied. | Recovery succeeds once. |
| POS-06 | Valid remembered device. | Device registered per policy. | Challenge behavior follows remembered-device policy. |
| POS-07 | SSO assertion with valid MFA context. | Valid issuer/audience/signature. | SP accepts appropriate assurance. |
| POS-08 | New factor replaces old factor. | Re-auth/approval satisfied. | New factor active; old factor revoked. |
| POS-09 | Session renewal while assurance is still valid. | Policy permits. | Session renewed with right scope/time. |
| POS-10 | User completes login with phishing-resistant method. | Valid origin/RP policy. | Authenticated with corresponding assurance. |

## 30. Negative Path Test Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| NEG-01 | Wrong primary credential. | Rejected; no authenticated session issued. |
| NEG-02 | Wrong OTP. | Rejected and attempt policy applied. |
| NEG-03 | Expired OTP. | Rejected; new challenge required if policy permits. |
| NEG-04 | Already-used OTP/recovery code. | Replay rejected. |
| NEG-05 | Push denied. | Not authenticated. |
| NEG-06 | Push timeout/late approval. | Challenge expires; late approval has no effect. |
| NEG-07 | Revoked factor. | Proof from that factor rejected. |
| NEG-08 | Suspended user. | Denied even with valid proof. |
| NEG-09 | Challenge belonging to another identity. | Rejected and audited. |
| NEG-10 | Recovery approver lacks sufficient authority. | Recovery does not complete. |
| NEG-11 | Provider unavailable. | Fail safely; no policy bypass. |
| NEG-12 | Rate limit exceeded. | Throttled/denied per policy. |
| NEG-13 | Origin/RP ID mismatch. | Reject public-key assertion. |
| NEG-14 | Expired/replayed assertion. | Rejected. |
| NEG-15 | Revoked session. | Protected resources deny access. |
| NEG-16 | Client modifies response or claim. | Server-side verification rejects. |
| NEG-17 | MFA requirement missing from token/context. | SP/API does not treat as MFA complete. |
| NEG-18 | User attempts to delete last factor outside recovery flow. | Blocked or routed to approved exception. |

## 31. Boundary, Retry, and Concurrency Matrix

| ID | Boundary condition | Expected result |
| --- | --- | --- |
| BND-01 | Proof exactly at expiry boundary. | Result matches TTL/time-window definition consistently. |
| BND-02 | Proof arrives immediately after expiry. | Rejected. |
| BND-03 | Two concurrent verify requests. | Atomic consumption; no duplicate success. |
| BND-04 | Consecutive resends. | Cooldown/rate limit; clear challenge state. |
| BND-05 | Network timeout after server success. | Retry does not create duplicate session/action. |
| BND-06 | User switches tab/session mid-challenge. | Binding is not confused. |
| BND-07 | Policy changes while challenge is pending. | Policy version/effective rule applied consistently. |
| BND-08 | Factor revoked concurrently with verify. | Result follows defined revocation ordering; no stale acceptance outside policy. |
| BND-09 | Clock drift at tolerance boundary. | Accepted/rejected per specification. |
| BND-10 | Provider returns duplicate callback. | Idempotent handling; single state transition. |

## 32. Recovery and Factor Lifecycle Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| REC-01 | User still has a backup factor. | Recovery through valid factor. |
| REC-02 | All factors lost. | Human/alternate proofing per policy; no auto-bypass. |
| REC-03 | Help desk resets factor. | Authority, approval, audit, and notification. |
| REC-04 | Recovery request from a new device. | Risk checks/step-up per policy. |
| REC-05 | Old factor revoked after recovery. | Old proof rejected. |
| REC-06 | Old session still active after recovery. | Revoked/reauthed per policy. |
| REC-07 | Recovery codes regenerated. | Old code set invalidated. |
| REC-08 | Account disabled during recovery. | Recovery does not re-enable account. |
| REC-09 | Recovery request cancelled. | No changes to factor/session. |
| REC-10 | Recovery approval missing. | Does not complete and is audited. |

## 33. Session, Federation, and Authorization Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| FED-01 | IdP MFA context meets policy. | SP accepts appropriate assurance. |
| FED-02 | IdP authenticated primary factor only. | SP requires MFA/step-up. |
| FED-03 | Invalid assertion signature/audience. | Rejected. |
| FED-04 | Assertion replay. | Rejected. |
| FED-05 | Old SSO session from before policy update. | Re-auth per policy. |
| FED-06 | User factor revoked at IdP. | Propagation/revocation per contract. |
| SES-11 | Logout on one client. | Session behavior follows shared-session policy. |
| SES-12 | Token refresh after session revocation. | Does not issue new valid token. |
| SES-13 | Privileged action from session lacking step-up. | Denied or requires additional proof. |
| SES-14 | Account disabled while session active. | Access blocked per policy. |

## 34. Operations and Security Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| OPS-01 | MFA provider outage. | Fail-safe, status/alert, and support path. |
| OPS-02 | Provider latency spikes. | Timeout/backoff without creating duplicate challenges. |
| OPS-03 | OTP delivery delayed past TTL. | Late code rejected. |
| OPS-04 | Abnormal push volume. | Abuse detection/throttling. |
| OPS-05 | Audit sink unavailable. | Does not silently drop critical audit; handled per durability policy. |
| OPS-06 | Secret scanning on logs. | No OTPs/shared secrets/recovery codes found. |
| OPS-07 | Support role views factor metadata. | Displays minimal metadata per RBAC. |
| OPS-08 | Accessibility flow. | User completes with a supported method without lowering assurance outside policy. |
| OPS-09 | Clock/time service outage. | Controlled TOTP behavior; alert on time drift. |
| OPS-10 | Recovery channel suspected compromised. | Halt flow and escalate for Security review. |

## 35. Test Pyramid and Testing Order

### Unit/Component Tests

- state transitions;
- expiry/TTL;
- attempt counters;
- factor binding;
- replay prevention;
- policy evaluation;
- redaction.

### Integration Tests

- identity provider;
- authenticator/provider sandbox;
- notification service;
- session/token service;
- audit pipeline;
- federation/SSO;
- recovery workflow.

### End-to-End Tests

- enrollment to login;
- login to step-up;
- lost-device recovery;
- factor revocation;
- session revocation;
- user support journey.

### Security/Resilience Tests

- rate limiting;
- replay/concurrency;
- anti-enumeration;
- provider outage;
- clock skew;
- malformed/untrusted responses;
- access-control boundaries;
- secret leakage.

### Usability/Accessibility Tests

- keyboard/screen reader;
- timeout/error comprehension;
- device change;
- alternative factor;
- recovery clarity.

Not every test needs to be end-to-end. Test state/security invariants at lower layers for control; E2E confirms integration and user journeys.

## 36. Detailed Sample Test Cases

### TC-CH-04 — Reused Challenge Replay

**Objective:** Verify a one-time proof is not accepted a second time.

**Preconditions:**
- Test identity active.
- Test factor enrolled.
- New challenge issued.
- Audit sink and test session store operational.

**Steps:**
1. Initiate login with test identity.
2. Complete primary authentication.
3. Receive a valid challenge.
4. Submit valid proof once.
5. Verify session is created per policy.
6. Resubmit the same proof/challenge reference in the test environment.
7. Check state, session, and audit.

**Expected:**
- First submission succeeds.
- Second submission is rejected because the challenge is already consumed.
- No new session or elevated privileges created.
- Audit records reuse/replay attempt per policy without logging the proof secret.
- Rate/abuse counter updated accurately.

### TC-REC-03 — Help Desk Recovery

**Objective:** Verify an agent cannot reset MFA without identity proofing/authority.

**Preconditions:**
- Test user lost test authenticator.
- Help desk role has restricted scope.
- Recovery policy and test approver configured.

**Steps:**
1. Create a recovery request.
2. Attempt to proceed before proofing is complete.
3. Verify the system blocks it.
4. Complete the approved proofing procedure in sandbox.
5. Request approval if required by policy.
6. Reset/re-enroll factor.
7. Verify old factor, old session, notification, and audit.

**Expected:**
- Agent cannot unilaterally bypass proofing.
- Approval is verified per role.
- Old factor is revoked per policy.
- Old sessions/tokens are handled.
- User receives notification.
- Audit contains no secrets or excessive data.

### TC-SES-06 — Session Revocation

**Objective:** Verify a revoked session can no longer access protected resources.

**Preconditions:**
- Test user has an authenticated session.
- Protected test resource and session introspection/audit ready.

**Steps:**
1. Sign in and complete MFA.
2. Verify access to an allowed resource.
3. Revoke the session via the test admin workflow.
4. Attempt further requests using the old session.
5. Attempt to refresh session/token.
6. Verify audit and user-visible behavior.

**Expected:**
- Subsequent requests are denied per revocation contract.
- Refresh does not issue a new session from the revoked session.
- No access beyond policy within the committed propagation window.
- Audit records revoke actor/time/reason.

## 37. Test Data, Evidence, and Defect Management

### Test Data Record

- test case ID;
- environment/tenant;
- identity label;
- factor type and state;
- policy version;
- provider/version;
- time source;
- test run ID;
- correlation ID;
- cleanup status.

Do not record secrets, OTPs, recovery codes, or raw credentials in reports.

### Evidence

- expected vs actual state;
- timestamps;
- request/correlation reference;
- audit event reference;
- redacted session/token metadata;
- provider status;
- screenshots only when no secrets/PII are exposed;
- test environment/version;
- tester/reviewer;
- cleanup confirmation.

### Suggested Defect Severity

| Severity | Examples |
| --- | --- |
| **Critical** | MFA bypass; replay creates session; revoked factor still accepted; recovery allows takeover. |
| **High** | Privileged step-up missing; session not revoked; factor bound to wrong identity. |
| **Medium** | Unclear provider failure handling; inaccurate rate limit; audit missing critical event. |
| **Low** | Copy, accessibility, or usability issue that does not weaken control but creates friction. |

Final severity depends on impact, exploitability, exposure, affected population, and organizational policy.

## 38. Phased MFA Rollout

### Phase 0 — Discovery and Policy

- inventory user populations and applications;
- classify account risk/privilege;
- select factor methods;
- define assurance requirements;
- review recovery/help-desk workflows;
- define exception and break-glass policies;
- establish baseline sign-in/failure/support metrics.

### Phase 1 — Test Tenant and Internal Pilot

- test matrix passes for critical paths;
- enroll small internal group;
- verify accessibility and device compatibility;
- measure enrollment success, challenge completion, and support contacts;
- confirm help desk and emergency paths.

### Phase 2 — Controlled Cohort Rollout

- roll out by group/role/tenant;
- notify in advance and provide guidance;
- monitor provider delivery, failures, and lockouts;
- ensure support coverage;
- address compatibility gaps under control.

### Phase 3 — Risk-Based Expansion

- prioritize privileged/high-risk accounts;
- expand based on readiness and evidence;
- verify conditional/step-up policies;
- review exceptions and non-enrolled accounts;
- monitor recovery abuse.

### Phase 4 — Enforcement and Optimization

- enforce according to published policy;
- review legacy/fallback methods;
- narrow exceptions;
- rehearse provider outage/recovery drills;
- track adoption and security effectiveness.

Do not jump straight from pilot to full enforcement before recovery, accessibility, support, or provider capacity has been verified.

## 39. Rollout Gates and Rollback

### Gate Before Each Cohort

- critical positive/negative/state tests pass;
- enrollment/recovery support ready;
- help desk has role/approval training;
- user communications prepared;
- provider capacity/availability assessed;
- audit and monitoring active;
- clear rollback/hold decision owner;
- exception expiry and tracking in place.

### Rollback/Hold Does Not Mean Disabling MFA for Everyone

If a rollout causes errors:
- hold the next cohort;
- restore a known-safe policy/config version;
- retain MFA for groups/operations requiring assurance per policy;
- use approved alternate factors;
- bound exceptions by time/owner;
- monitor all recoveries/overrides;
- notify users/support;
- investigate before resuming.

Do not automatically revert all users to password-only because of a provider or factor issue. Fallbacks require appropriate risk acceptance and audit.

## 40. Monitoring During Rollout

### Adoption Metrics

- enrollment started/completed;
- active MFA coverage by cohort/role;
- factor distribution;
- unenrolled/exempted population;
- recovery requests;
- factor replacement/revocation.

### Authentication Metrics

- challenge success/failure/timeout;
- completion latency;
- provider delivery/approval latency;
- replay/reuse rejections;
- rate-limit/lockout;
- step-up completion;
- session revocation.

### User Impact Metrics

- sign-in success;
- support tickets;
- account lockout;
- abandonment;
- accessibility issues;
- device incompatibility;
- recovery time.

### Security Guardrails

- bypass/exception rate;
- privileged accounts without required MFA;
- recovery approval anomalies;
- push fatigue indicators;
- secret leakage;
- audit pipeline completeness;
- revoked factor/session acceptance.

Segment by factor, client, cohort, and policy version; avoid dashboard labels containing raw identities.

## 41. Communication and Support Readiness

### Before Rollout

- explain why and when;
- state supported factors;
- provide secure enrollment guides;
- provide backup/recovery preparation guides;
- communicate changes for legacy devices;
- state official support channels;
- remind users never to share OTPs/recovery codes with support.

### Support Playbook

- verify identity per policy;
- distinguish enrollment issues, delivery issues, lost factors, and account compromise;
- never ask users to send an OTP;
- never reset a factor without proofing/approval;
- escalate security suspicions;
- record tickets without secrets;
- verify notifications after factor changes.

## 42. Game Day: MFA Provider Outage and Recovery

### Setup

Use a test tenant, test identities, provider sandbox/mock, and a facilitator. Do not disrupt production logins.

### Injects

1. **Minute 0:** MFA provider latency rises; challenge delivery slows down.
2. **Minute 5:** TOTP still works for one group, push delivery is delayed.
3. **Minute 10:** A test user submits multiple resend requests.
4. **Minute 15:** A challenge expires, but a push callback arrives late.
5. **Minute 20:** Help desk receives a recovery request from a user who lost their device.
6. **Minute 25:** Test admin requests bypassing MFA for a large cohort.
7. **Minute 30:** Identity team announces partial provider recovery.
8. **Minute 35:** Team inspects old challenges, replay, and session states.
9. **Minute 40:** Rollout owner decides whether to continue/hold the next cohort.
10. **Minute 45:** Debrief, findings, and corrective actions.

### Evaluation Criteria

- Are provider accepted/delivered/approved states distinguished?
- Are late approvals rejected?
- Do rate limits/resends work?
- Does recovery maintain proper proofing/approval?
- Is there no broad bypass outside policy?
- Are session/factor revocations accurate?
- Are user communications/support clear?
- Do audits contain no secrets?
- Does the rollout decision have an owner, rationale, and review time?

## 43. MFA Testing and Rollout Acceptance Checklist

### Policy and Model

- [ ] Factor categories and assurance requirements are clear.
- [ ] Entry points and user populations are inventoried.
- [ ] State machine and allowed transitions are documented.
- [ ] Enrollment/recovery/step-up policies have owners.
- [ ] Privileged/service identities are distinguished.

### Functional/Security Tests

- [ ] Positive, negative, and boundary matrices pass.
- [ ] Expired/consumed/replayed challenges are rejected.
- [ ] Concurrency does not create duplicate successes.
- [ ] Factor binding and revocation are accurate.
- [ ] Recovery/help-desk does not bypass proofing.
- [ ] Session/token lifecycle is tested.
- [ ] Federation/assurance context is accurate.
- [ ] Rate limit, anti-enumeration, and abuse controls pass.
- [ ] Provider/network/clock failures fail safely.
- [ ] Server-side enforcement is verified.

### Operations/Privacy

- [ ] Audit events are complete and redacted.
- [ ] OTPs/shared secrets/recovery codes/tokens are not logged.
- [ ] Accessibility/usability review completed.
- [ ] Support playbook and escalation ready.
- [ ] Provider monitoring and capacity checked.
- [ ] Test data cleanup completed.

### Rollout

- [ ] Pilot criteria and cohorts are clear.
- [ ] Readiness gates pass.
- [ ] Monitoring/metrics baselines exist.
- [ ] Hold/rollback authority is clear.
- [ ] Fallbacks do not lower assurance contrary to policy.
- [ ] Exceptions have owner, expiry, and audit.
- [ ] Next review and Game Day are scheduled.

## 44. Common Anti-Patterns

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Testing only valid codes. | Misses replay, expiry, recovery, and session flaws. | Full-lifecycle state-based matrix. |
| Treating two knowledge steps as MFA. | Factor independence not met. | Verify factor categories. |
| Testing UI without checking session/server. | UI reports success while access control is broken. | Verify state, token/session, and authorization. |
| Recovery weaker than login. | Recovery becomes a takeover bypass. | Risk-equivalent assurance, proofing, approval, and audit. |
| Allowing late push approvals. | Old challenge completes outside TTL. | Bind expiry and consume semantics. |
| Not testing concurrency. | One proof produces multiple successes. | Atomic consume/race tests. |
| Resetting rate limit on resend. | Easier brute force/push abuse. | Consistent counter/cooldown policy. |
| Ignoring session revocation. | Factor revoked yet session retains access. | Test session/token lifecycle. |
| SMS fallback for all accounts. | Uncontrolled assurance downgrade. | Risk-based approved fallback. |
| Logging OTPs to debug. | Secret exposure. | Correlation metadata and redaction. |
| Rolling out to everyone at once. | Support overload and broad blast radius. | Pilot, cohorts, and staged gates. |
| Disabling MFA on provider error. | Password-only access outside policy. | Approved fallback, hold, and risk acceptance. |
| Measuring enrollment rate only. | Unknown security effectiveness. | Combine adoption, failures, recovery, and guardrails. |

## 45. Sample Test Case and Acceptance Record

~~~yaml
test_case:
  id: "MFA-CH-04"
  title: "Reject reused challenge"
  objective: "Verify one-time challenge cannot create a second authenticated session"
  scope:
    environment: "test"
    tenant: "mfa-qa"
    identity: "U-ACTIVE"
    factor_type: "test-authenticator"
  preconditions:
    - "Identity is active"
    - "Factor is enrolled and verified"
    - "Challenge is newly issued"
  steps:
    - "Complete primary authentication"
    - "Submit valid proof once"
    - "Confirm authenticated state"
    - "Resubmit the same challenge proof in the test environment"
  expected:
    first_submission: "accepted"
    second_submission: "rejected"
    second_session: "not_created"
    audit: "reuse attempt recorded without secret material"
  evidence:
    - "test-run-reference"
    - "redacted-audit-reference"
    - "session-state-reference"
  cleanup:
    - "Revoke test session"
    - "Remove temporary factor if created"
  result: "pending"
  reviewer: "MFA Test Owner"
~~~

### Acceptance Record

- Test suite/version;
- policy version;
- covered factor types;
- positive/negative/boundary coverage;
- critical defects;
- residual risks;
- evidence location;
- approver;
- rollout cohort;
- hold/rollback conditions;
- review date.

Do not mark a test as passing if it merely ran without comparing actual state against expected results.

## 46. Key Takeaways

**MFA testing must prove the entire authentication lifecycle works properly, from enrollment through sessions and recovery.** Model states; test positive, negative, boundary, replay, concurrency, and provider failures; differentiate each authenticator type and assurance level; verify step-up, remembered devices, recovery, factor revocation, and session lifecycle. Verify enforcement at server/federation boundaries, not just the UI. Keep rate limits, anti-enumeration, audit, privacy, and accessibility in the matrix. Use safe test identities/factors and never log secrets. Roll out by pilot and cohort with readiness gates, monitoring, support, and rollback/hold authority; do not drop MFA outside policy when dependencies fail. **Expand only when critical tests pass, recovery is verified, auditing is complete, and the organization can prove failure states are just as safe as success flows.**
