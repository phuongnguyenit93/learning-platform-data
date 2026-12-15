# Testing Compromised Enrollment, Factor Replacement, and Recovery Paths

## 1. Why the Factor Lifecycle Can Become a Backdoor

A system may require a strong passkey or TOTP at login, yet allow adding a new phone using only a password, changing a contact number from an old session, or resetting MFA through an email account an attacker just compromised. An attacker does not need to break an OTP if they can **replace the authentication factor** or go through a weaker recovery workflow. Therefore, MFA testing must cover the entire lifecycle, not merely the code-entry screen.

This lesson focuses on testing: initial enrollment, adding factors, proof of possession, changing/revoking factors, removing the last factor, lost devices, account recovery, staff assistance, trusted devices, and post-change notifications. All tests are conducted in a test environment using synthetic or authorized identities.

## 2. Trust Chain and Invariants

A new factor must bind to the exact user/tenant only when identity verification and policy requirements are satisfied. **Enrollment secrets** such as TOTP seeds/QR codes must be protected throughout generation, display, confirmation, and storage. A "pending" enrollment must never count as an active factor until the user proves possession of the new factor.

When changing or removing a factor, the current session may require step-up with an existing strong factor; policy must address complete factor loss through a dedicated recovery workflow. Access-control changes must emit audit events, out-of-band notifications to affected channels where appropriate, and anomaly detection triggers.

Invariants:
- Nobody can add or change factors for account B simply by altering `userId`/`tenantId` in the API.
- Already-consumed enrollment challenges/QR codes or OTPs cannot be reused.
- A password-only session cannot remove all MFA requirements when policy mandates step-up.
- Having access to email or SMS does not become sufficient identity proof for every high-risk context.
- Already-used or revoked recovery codes cannot be used.
- No support backdoor allows "skipping MFA" without approval/auditing.

## 3. State Model to Test

A factor may take states: NEW -> PENDING_CONFIRMATION -> ACTIVE -> SUSPENDED/REVOKED. A recovery request may take states: REQUESTED -> VERIFYING -> APPROVED/DENIED -> COMPLETED/EXPIRED. Clearly define who is authorized to trigger each state transition and which evidence validates the transition.

Example sensitive-action logic:

~~~text
requestFactorChange(actor, targetAccount, newFactor):
    require actor == targetAccount.owner OR authorized_recovery_agent
    require account active and not under fraud hold
    require policy(step_up, risk, account_type) satisfied
    create pending factor bound to account + session + purpose
    require proof of possession of pending factor
    notify independently; audit requested and completed events
    activate only after all required checks and approvals
~~~

This is conceptual pseudocode; some recovery procedures are staff-operated and require procedural verification and separation of duties. Never assume recovery agents hold unlimited privileges.

## 4. Enrollment Hijacking Test Matrix

| ID | Lab test scenario | Expected result |
| --- | --- | --- |
| E01 | Valid password, no MFA yet, enrolling first factor | Starts identity verification/enrollment flow per policy |
| E02 | Access QR seed from another session | Does not expose secret or bind to the wrong account |
| E03 | TOTP seed in pending state before confirmation | Cannot be used to sign in before ACTIVE |
| E04 | Submit expired enrollment confirmation code | Rejected, not activated |
| E05 | Alter `userId`/`tenantId` in add-factor API | Does not bind factor to another subject |
| E06 | Password-only session tries to delete last factor | Rejected when lacking sufficient step-up/recovery |
| E07 | Old factor revoked, attempt to log in again | Rejected even if replica cache is stale |
| E08 | Recovery code used concurrently twice | Only one consumption succeeds |
| E09 | User changes phone number after suspected SIM swap | Policy prevents auto-changing via the newly changed number itself |
| E10 | Help desk resets factor without evidence | Blocked/audited/approval-checked per permissions and policy |
| E11 | Factor-change notification delayed | Arrives at the defined channel without leaking secrets |
| E12 | Attacker attempts factor swap inside a cookie-hijacked session | Enforces step-up matching assurance and risk |

Add test cases for admin accounts, lost devices, shared devices, IdP outages, and expired exceptions.

## 5. Testing Recovery Without Lowering Standards

Recovery often has to handle users who have zero remaining factors. You cannot always require a lost factor, yet you must not assume email ownership equals account ownership. Threat-model compromised email, compromised phone numbers, forged documents, socially engineered support staff, overly broad admin privileges, and legacy recovery APIs.

Test protective layers suited to the account type: previously established identity proofing, multiple independent proofs, monitored waiting periods for high-risk situations, out-of-band notifications, two-person approvals, and recovery token lifetimes. Each protective layer must have clear criteria; avoid performative procedures that burden users with accessibility needs without raising assurance.

Verify post-recovery state: are old sessions/tokens revoked per policy, are lost factors still usable, were permissions altered unexpectedly, and was the subject notified of the event?

## 6. Atomicity and Race Condition Prevention

Factor addition/removal flows are prone to races: two requests concurrently setting a default factor; one session deleting a factor while another session uses it; two recovery tokens confirming simultaneously; a user revoking a factor right as a backend cache is consulted to grant access.

Test concurrent actions against the same account while observing factor-set versions/revisions and outcomes. Compare-and-set or transactional controls must prevent lost updates and half-completed states. Accounts should retain an approved valid access path unless policy requires locking for investigation.

Never allow factor-replacement actions to jump directly to ACTIVE while proof-of-possession remains pending. If a response is lost after commit, retries must be idempotent without creating duplicate unowned factors.

## 7. Testing Across UI, Mobile, SSO, and APIs

Do not stop at seeing the "Remove MFA" button hidden. Call APIs with test account privileges across varying session states, including legacy routes, mobile deep links, SSO admin consoles, and help-desk endpoints. All must enforce consistent policy and auditing.

Check CSRF/anti-replay protections on factor-change actions, protective cookie attributes, session binding, token audience/scope, and operation permissions. For WebAuthn, test revoked credential IDs, invalid origin/RP registrations, and differing user states; for TOTP, test old QR codes and secrets after rotation.

When migrating users from weak methods to passkeys, support safe enrollment without locking people out, while never opening a path to force downgrades via client parameters.

## 8. Audit Trails and Fraud Detection

Audits need events: `factor_enrollment_started`, `factor_verified`, `factor_added`, `factor_removed`, `recovery_requested`, `recovery_approved`/`denied`/`completed`, `factor_revoked`, `support_override`, and revoked sessions. Logs store only method type, actor, target, tenant, opaque IDs, timestamp, decision, correlation ID, and outcome; never log TOTP seeds, OTPs, recovery codes, biometric templates, or private keys.

Alert on rapid successive factor changes, factor changes immediately following logins from unfamiliar devices/regions, repeated failed recovery requests, help desk privilege overreach, or mass security key revocations. Never treat a single risk signal like IP as an independent "authentication factor."

## 9. Practical Exercise

1. Set up three test accounts: employee, administrator, and user who lost all devices. Define verification thresholds when adding, deleting, and recovering factors for each type.
2. Build a state machine for TOTP enrollment and try using a PENDING seed to bypass login.
3. Design a race test with two concurrent revoke/add-factor requests, proving no corrupt factor-set state occurs.
4. Assemble an evidence pack for a help desk receiving a phone-number change request from an impersonator.
5. Simulate a user responding to a "you just changed your factor" alert and the account-lockdown workflow when the change was unauthorized.

**PASS gate:** no lifecycle path bypasses authentication; recovery has risk-appropriate verification and evidence; every factor change binds to the right subject/session, is audited, can be revoked, and anomalous activity is detected.
