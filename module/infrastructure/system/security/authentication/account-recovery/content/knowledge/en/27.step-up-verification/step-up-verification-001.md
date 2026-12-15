# Purpose of Step-Up Verification in Account Recovery

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, step-up verification is a control point before the system allows an operation that can alter account control. The system requires evidence commensurate with the sensitivity of the operation, rather than treating having a session, being able to open an email, or passing a single recovery step as sufficient to perform everything afterward.

This topic belongs to the **Step Up Verification** chapter and focuses on the question: **Why is stronger verification required in a recovery flow, and what is that verification result allowed to unlock?** From this question, learners can design recovery for passwords, MFA, passkeys, or authenticators while keeping account takeover risks under control.

## 1. Understanding Step-Up Correctly

In NIST terminology, step-up authentication can raise the authentication assurance level of an already authenticated session when a subsequent operation requires a higher level. [NIST SP 800-63B-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63b/introduction/)

In product design, the phrase **step-up verification** is also sometimes used more broadly to refer to requiring additional evidence, fresher evidence, or confirmation for a specific operation. Therefore, it must be explicitly documented whether the system is elevating **authentication strength**, refreshing **authentication recency**, or verifying **authorization to perform an action**. These three outcomes may be related, but they are not identical.

| Concept | Question to Answer | Example in Account Recovery |
| --- | --- | --- |
| Authentication | Does the requester control an authenticator bound to the account? | Authenticating with a usable password or passkey. |
| Reauthentication | Is there authentication evidence fresh enough for the current moment? | Requiring reuse of an already registered security key before replacing MFA. |
| Step-up authentication | Does the current authentication level satisfy a higher requirement? | Adding an appropriate factor when the current session was authenticated only with a password. |
| Account recovery | When required authenticators are lost, is there a valid process to regain control? | Using pre-established recovery evidence according to the account's policy. |
| Authorization | Is the verified subject permitted to perform the specific operation on the specific account? | Allowing MFA replacement for that exact account, while disallowing edits to another user's account. |

Re-entering the same password can refresh the authentication timestamp, but it does not by itself create an independent second factor. Similarly, using two codes sent to the same mailbox does not turn that mailbox into two factors.

A passkey can provide strong authentication, yet the actual assurance level depends on the authenticator's properties and how the verifier validates the protocol. Do not label something AAL2 or AAL3 merely because the UI displays the words "passkey", "MFA", or "verified".

## 2. Why Does Account Recovery Need This Control Point?

Recovery flows allow changing the very things that determine who can sign in in the future:

- Setting a new password.
- Removing an active MFA factor and enrolling another MFA factor.
- Adding or replacing a passkey.
- Changing the recovery code delivery address.
- Reissuing recovery codes.
- Revoking trusted sessions or devices.

These are operations with long-lasting impact. An attacker with only temporary access to a mailbox or browser can seek to convert that temporary access into persistent control.

For example, a user forgets to sign out on a shared computer. The session remains valid. If the MFA replacement API only checks "is logged in", the next person sitting at that machine can enroll their own MFA and lock the account owner out. Step-up adds an extra check before this change. OWASP recommends re-authentication before sensitive changes and after risk events, including account recovery. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events)

The design must evaluate the entire chain:

```text
Initial access
    -> Accepted evidence
    -> Operation modifying sign-in mechanisms
    -> Post-change access
```

If any step allows bypassing the requirements of a subsequent step, merely adding a code-entry screen still fails to protect the account.

## 3. Objectives to Achieve

### 3.1. Prevent Using a Stolen Session to Take Over Control

A session proves that an authentication event occurred in the past. The person currently using the session may have changed.

Step-up requires fresh evidence at the boundary of a sensitive operation. A session sufficient for viewing ordinary account sections is not necessarily sufficient for changing authentication methods.

### 3.2. Limit Damage When a Recovery Channel Is Compromised

If an attacker takes over an email account, sending another code to that same email address does not create an independent source of trust.

The control point must evaluate what that evidence permits. A piece of evidence might only be sufficient to continue the workflow, not to remove all MFA or issue a full-privilege session.

### 3.3. Bind Verification Closely to the Actual Operation

A single successful verification should not indefinitely unlock all security changes.

For instance, a user verifies to **replace MFA A**. That result must be bound to the request to replace MFA A, and must not be reused to change the recovery email, export data, or modify MFA on account B.

### 3.4. Preserve Recoverability for the Legitimate Account Owner

Requiring the user to enter an OTP from a lost phone creates an uncompletable loop.

The purpose of step-up is not always to demand one more code. Its purpose is to achieve the required level of trust through a valid path that the user can still perform. If no eligible evidence exists, the system must have a pending state or a controlled support process.

### 3.5. Clarify the Basis of Security Decisions

The system needs to be able to explain:

- Why this operation required additional verification.
- Which type of evidence was accepted.
- Which policy applied at the time of the decision.
- Which request used the result and at what time.

This information supports incident investigation and operations. Do not log authentication secrets to achieve traceability.

## 4. When Should Step-Up Be Required?

The table below illustrates design scenarios. Final handling depends on the service's threat model and assurance requirements.

| Scenario | Issue to Control | Handling Direction |
| --- | --- | --- |
| An old session requests an MFA change | The session may have fallen into someone else's hands. | Require sufficiently fresh and appropriate evidence before making the change. |
| The user just reset their password | Changing the password does not by itself prove the user controls the old MFA. | Maintain separate requirements for changing or removing MFA. |
| Passkey lost on one device, but a backup security key remains | The user may still be able to authenticate with a previously bound authenticator. | Use the remaining authenticator if it meets the operation's policy. |
| Replacing all authentication methods from a new device | An account takeover may be in progress. | Assess risk and require an appropriate combination of evidence. |
| Recovery email was just changed, followed by a request to remove MFA | This may be a chain of changes carried out by an attacker. | Do not automatically treat a newly changed channel as sufficiently trustworthy for the next step. |
| The user lost all authenticators | Standard step-up cannot be performed. | Transition to a predefined recovery process. |

Distinguish **operation-mandatory requirements** from **risk-triggered requirements**. For example, the system can always require fresh verification when changing MFA, and then add further controls if it observes a new device and multiple failed attempts.

Do not use a low risk score to bypass a security requirement that is mandatory for that operation.

## 5. Selecting Evidence Based on What the User Still Controls

### 5.1. Registered Authenticators Are Still Available

Prioritize evaluating authenticators bound to the account before the recovery event began, such as another security key or an active authenticator app.

The fact that an authenticator is still usable does not mean it is always strong enough for every action. The backend must still inspect the properties and policy of that authenticator.

OWASP treats changing MFA factors as a high-risk action and warns against relying solely on an active session to permit the change. [OWASP Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

### 5.2. Primary Authenticator Lost, but Recovery Evidence Remains

Saved recovery codes, an established recovery channel, or an identity re-proofing process can participate in a recovery option. The accepted combination must satisfy the policy for the account.

NIST distinguishes recovery from routine authentication and sets requirements based on the account's authentication capabilities and identity proofing history. One cannot infer that a single recovery code is always sufficient to recover every account. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery)

A recovery code is a secret that permits its holder to perform a designated function. The strength of the process depends on how codes are issued, stored, and consumed, the combination of evidence, and the privileges granted afterward.

### 5.3. No Eligible Evidence Remains

A clear handling path is needed, for example:

- Pending review under a logged and access-controlled support process.
- Performing appropriate identity re-proofing if the account already has a corresponding identity baseline to match against.
- Denying automated recovery when assurance requirements cannot be met.

Do not require government ID documents by default for every service. For a pseudonymous account that has never been matched to a real-world identity, submitting an ID photo does not by itself prove the requester is the account owner.

Support staff must also not bypass policy simply because a caller knows a name, date of birth, or address, or is applying pressure for urgent handling.

### 5.4. Avoid Self-Minting Evidence for the Request Under Evaluation

Suppose the system allows:

1. Using an old session to add a new phone number.
2. Sending an OTP to the new number.
3. Using that OTP to remove the old MFA.

This sequence lets whoever controls the session manufacture their own verification condition. The OTP only proves they control the newly added number.

To block this chain, policy must evaluate **the provenance and binding time of evidence**, while enforcing controls right at the step of adding a new authenticator. You cannot wait until the MFA removal step to address the risk.

## 6. Risk Signals Help Select Controls, Not Replace Evidence

| Signal | Operational Value | Limitations |
| --- | --- | --- |
| New device or browser | Helps detect changes in access environment. | A legitimate user may have just switched devices. |
| Unusual IP or location | Suggests the need for additional review. | VPNs, mobile networks, and geolocation inaccuracies can cause false positives. |
| Multiple wrong entries or challenge creations | Suggests code guessing or automation. | Can also result from user mistakes. |
| Recent change to email, phone number, or MFA | Helps identify a chain of control changes. | Must know how the preceding change was verified. |
| Session not reauthenticated for a long time | Indicates current evidence is stale. | Continuous activity does not prove the account owner is still the person acting. |
| Compromise intelligence | Helps select a stricter recovery mode. | Must determine the reliability and source of the intelligence. |

A familiar IP address is not an authentication factor. A "trusted device" cookie also does not by itself prove the account owner is present.

When data is missing or the risk evaluation service fails, sensitive operations must follow a predefined safe branch: require eligible evidence, hold for review, or temporarily deny. Do not treat "unable to evaluate" as "low risk" by default.

## 7. Position of Step-Up in the Recovery Flow

```mermaid
flowchart TD
    A["Request for recovery or authentication method change"] --> B["Create context and identify operation"]
    B --> C["Apply policy and evaluate risk"]
    C --> D{"Existing evidence sufficient and fresh?"}
    D -->|Yes| H["Check authorization and execution conditions"]
    D -->|Insufficient| E{"Valid verification option available?"}
    E -->|Yes| F["Create challenge bound to the request"]
    F --> G{"Verification succeeded?"}
    G -->|Yes| H
    G -->|Incorrect or expired| I["Limit retries or terminate request"]
    E -->|No| J["Enhanced recovery or support process"]
    J --> K{"Meets recovery policy?"}
    K -->|Yes| H
    K -->|Not met| L["Hold for review or deny"]
    H --> M["Execute change and consume single-use grant"]
    M --> N["Update related sessions and authenticators"]
    N --> O["Notify and record event"]
```

Key points to understand in the diagram:

- **Context** holds the target account, operation, request, and executing session; the backend enforces these bindings.
- **Challenge** is a request for proof, not an already approved outcome.
- **Single-use grant** permits only the verified operation within a defined time window.
- **Support branch** must still satisfy recovery policy before proceeding.
- **Authorization** is checked even when verification succeeds; passing a challenge does not replace permission checks.

If recovery starts while unauthenticated, the system may use a restricted **recovery context**. This context serves workflow tracking; it is not a full-privilege session and does not allow reading arbitrary private data.

## 8. Example: Losing a Phone Containing an MFA App

Suppose a personal document management service has the following conditions:

- The account normally signs in with a password and TOTP.
- The user saved recovery codes before losing the phone.
- The user still remembers their password.
- The example's recovery policy accepts a valid password combined with a previously issued recovery code to unlock the TOTP replacement step.
- The account is not under suspected compromise requiring separate handling.

This is an illustrative policy for a specific service, not a formula applicable to every account or a claim of compliance with a specific AAL.

A possible processing flow is:

1. The user selects "I can no longer use my authenticator app."
2. The backend creates a recovery context with privileges limited to continuing the workflow.
3. The backend verifies the password and recovery code according to policy.
4. Once the code is valid, the backend atomically marks the code as used and records the result for that exact request. That code cannot be reused in another request.
5. The system permits setting up a new TOTP within the current request. Entering a new TOTP code proves the setup works; the basis for permitting MFA replacement remains the evidence from step 3.
6. The backend completes the replacement per policy and updates session state and related records.
7. The user signs in again with the new method before accessing regular functionality.
8. The system sends event notifications through appropriate established channels and provides instructions to respond in case of unauthorized changes.

If the new setup step is interrupted after the recovery code has been consumed, the system must have rules to resume the request using an active valid context or restart with other valid evidence. Do not revert the old code to an unused state merely for retry convenience.

Two mistakes to avoid in this example:

- Dropping the TOTP requirement right after a password reset and issuing a full-privilege session.
- Using a TOTP code newly configured by the requester as the sole evidence to allow removing the previous TOTP.

## 9. What Should a Verification Result Be Bound To?

A verification result used for MFA replacement can be modeled as a server-side record like this:

```json
{
  "grantId": "opaque-random-reference",
  "subjectId": "account-123",
  "contextId": "recovery-context-456",
  "requestId": "request-789",
  "action": "REPLACE_TOTP",
  "targetAuthenticatorId": "totp-existing",
  "actionDigest": "digest-of-canonical-action-data",
  "verifiedAt": "2026-11-23T03:00:00Z",
  "expiresAt": "2026-11-23T03:05:00Z",
  "evidenceRef": "server-side-evidence-record",
  "policyVersion": "recovery-policy-v7",
  "status": "AVAILABLE"
}
```

Identifiers, timestamps, and the five-minute validity window are illustrative data only. Actual lifetimes must be chosen based on sensitivity, verification method, and operational conditions.

| Attribute | Purpose |
| --- | --- |
| `subjectId` | Prevents using one account's result for another account. |
| `contextId` | Binds to the backend-verified recovery context or session. |
| `requestId`, `action` | Scopes the result to a single request and operation type. |
| `targetAuthenticatorId` | Identifies the old authenticator permitted to be replaced. |
| `actionDigest` | Detects modifications to operation data after verification. |
| `verifiedAt`, `expiresAt` | Bounds the freshness and usability window of the result. |
| `evidenceRef`, `policyVersion` | Allows re-checking the basis of the decision without putting secrets in the grant. |
| `status` | Supports single-use consumption and concurrency protection. |

If the operation data changes after verification, the backend must re-evaluate the relevant bindings. Do not allow the client to send `verified=true`, `assurance=high`, or `subjectId` and treat that as a security conclusion.

If a signed token is used instead of a random reference, the signature only verifies the issuer and integrity. The backend still needs mechanisms to prevent reuse, check revocation, and verify current state.

## 10. Backend Enforcement Before Modifying the Account

The pseudocode below illustrates the control enforcement point. Functions represent server-side business logic; this is not complete production code.

```text
completeSensitiveRecovery(serverContext, requestId, grantReference):
    requireValidContext(serverContext)
    enforceRequestIntegrity(serverContext)
    enforceAbuseLimits(serverContext, requestId)

    transaction:
        request = loadAndLockRequest(requestId)
        account = loadAndLockAccount(request.subjectId)
        grant = loadAndLockGrant(grantReference)

        requireContextOwnsRequest(serverContext, request)
        requireActionIsAuthorized(serverContext, account, request)
        requireGrantMatches(grant, account, serverContext, request)
        requireAvailableAndUnexpired(grant, serverTime())
        requireActionDataUnchanged(grant, request)
        requireCurrentPolicyStillSatisfied(account, request, grant)

        applyApprovedChange(account, request)
        consumeGrant(grant)
        markRequestCompleted(request)
        updateSessionRevocationState(account, request)
        enqueueAuditAndNotificationEvents(account, request)

    return limitedCompletionResult()
```

The goal of this structure is to make **checking, modifying, and consuming the grant** a single consistent decision. If two concurrent requests use the same grant, only one request performs the change.

Notification events can be written to an outbox in the same transaction and sent afterward. Email delivery failure must not cause an already completed operation to execute a second time. In multi-service architectures, equivalent consistency mechanisms are required; do not assume a single database transaction automatically spans every service.

`enforceRequestIntegrity` includes protocol-appropriate controls, such as CSRF protection for cookie-based state-changing endpoints. Passing step-up does not replace these controls.

## 11. Distinguishing Challenge, Recovery Token, and Execution Grant

Three kinds of data are easily conflated:

- **Challenge** asks the user to perform a proof.
- **Recovery token or code** is a secret or reference serving a recovery step.
- **Execution grant** is a backend-verified outcome authorizing an operation within a defined scope.

They do not necessarily have to be implemented as three separate tokens. What matters is that the authorization model keeps their roles distinct.

For example, opening a password reset link should not automatically grant permission to change both the recovery email and MFA. You must define exactly which permission that link confers.

OWASP requires password reset tokens to have appropriate randomness, expiration, and single-use behavior. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In this lesson's illustrative design:

- High-entropy random tokens are matched via an appropriate derived value rather than stored in plaintext for lookup.
- Short codes must have attempt limits, expiration, and proper storage protection; simple hashing alone does not make a short code hard to guess if data is leaked.
- Never log tokens, OTPs, recovery codes, session cookies, or secret keys.
- Never place secrets in the URL of a page containing third-party resources where they can leak via history, logs, or referrers.
- `verifiedAt` reflects the actual verification event; continued activity on the page does not automatically refresh this timestamp.

A challenge using WebAuthn must be validated by the verifier according to the protocol, including required bindings for challenge, RP, and origin. Do not treat an arbitrary response string as valid evidence just because the request originated from the system's page.

## 12. Step-Up Must Go Hand in Hand with Session Controls

Privileges during recovery and privileges after recovery must be designed separately.

### During Recovery

The recovery context may access only the APIs required for the workflow. Do not grant administrative access, full data viewing, or changes to other recovery channels merely because the user passed one step.

Bind the context to the request using backend-managed mechanisms. IP addresses and device fingerprints can assist risk detection, but they are insufficient to replace this security binding.

### After a Routine Security Change

Apply a session update policy appropriate to the change performed. When issuing a session across an authentication or privilege boundary, rotate the session identifier or secret to avoid continuing to use inappropriate stale state.

A single verification for replacing MFA must not automatically unlock all other account functions.

### After Recovery with Suspected Compromise

You must also address access an attacker might still hold: other sessions, refresh tokens, compromised authenticators, and active recovery requests.

With self-contained access tokens, revoking only the refresh token does not necessarily invalidate already issued access tokens immediately. The architecture needs a suitable mechanism such as session version checks, server-side state checks, or short token lifetimes paired with an accepted risk window.

Do not automatically issue a normal session solely upon a successful password change. An easier-to-control design ends the recovery context and requires signing in with the updated authentication configuration.

## 13. Abuse Prevention and Supporting Legitimate Users

Every additional verification point also introduces another surface that can be abused.

| Risk | Controls to Consider |
| --- | --- |
| Brute-forcing OTP or recovery codes | Rate-limit attempts by account, request, and source signals; monitor distributed behavior. |
| Repeatedly creating challenges to trigger email or SMS | Limit send frequency, resend cooldowns, and anti-abuse budgets. |
| Sending repeated push prompts to fatigue the user into approving | Throttle requests, display clear context, and provide a path to report unfamiliar prompts. |
| Using recovery requests to lock out others | Do not lock login for the entire account merely because an unverified request exists. |
| Account enumeration | Return appropriate responses at public entry points, avoiding easily observable differences in content and timing. |
| Tricking support staff into bypassing controls | Use workflows with criteria, permissions, audit logs, and approvals commensurate with risk. |
| Exploiting system errors to enter a weaker path | Predefine behavior when verification services fail; preserve assurance requirements. |

Limiting attempts on a single challenge does not by itself prevent an attacker from creating new challenges. Multi-level limits must be coordinated while avoiding making it easy for outsiders to cause denial of service to the account owner.

On the UI, you should:

- Clearly state the operation requiring verification, e.g., "Verify to replace your authenticator app."
- Display only options the user can safely select.
- Provide an option such as "I can no longer use this method."
- Indicate when the request expires and how to start over.
- Avoid exposing detailed lists of authenticators or contact information before eligibility is established.
- Provide an accessible support path for people with disabilities or lost devices while preserving evidence requirements.

A waiting period can help detect and respond to suspicious changes. However, waiting long enough does not turn invalid evidence into valid evidence.

## 14. Observing the Effectiveness of the Control Point

Evaluating step-up requires looking at both protection strength and user completion capability.

| Metric | How to Interpret |
| --- | --- |
| Rate of sensitive requests requiring step-up | Number of requests prompted for step-up divided by total sensitive requests in the same group. |
| Challenge completion rate | Completed challenges divided by started challenges; grouped by method and failure reason. |
| Abandonment rate | Workflows stopped before completion divided by workflows started within a defined observation window. |
| Support escalation rate | Indicates gaps between self-service options and the evidence users actually still hold. |
| Blocked grant reuse count | Suggests client bugs, concurrent requests, or abuse behavior. |
| Change events reported by account owners | Must be correlated with investigated cases to assess takeover risk. |

A high challenge pass rate does not by itself prove the system is secure. An overly weak option can make completion easy for both users and attackers.

A high failure rate also does not by itself prove strong controls. The system might be demanding evidence that most users have lost.

Logs should link requests, policy decisions, and execution outcomes using identifiers that contain no secrets. Avoid collecting additional sensitive data just to increase signal count.

## 15. Design Conditions to Uphold

A design that fulfills the purpose of step-up must uphold the following conditions:

1. Selected evidence matches the operation and account status.
2. Loss of an authentication factor has a defined recovery path and does not automatically lead to dropping assurance requirements.
3. Verification results are bound to the exact account, context, request, and operation data.
4. Freshness and expiration are checked by the backend at execution time.
5. Single-use grants are consumed consistently with the account modification.
6. The backend checks authorization and current policy even after the challenge has succeeded.
7. Related sessions and authenticators are handled according to the change type and suspected compromise level.
8. Users are notified and have a way to respond to unauthorized changes.

The data models, diagrams, and pseudocode in this lesson are illustrative design examples for learning. When applying a specific standard, you must cross-check all authenticator, recovery, and session requirements of that standard; do not infer compliance simply from adding an extra code-entry step.
