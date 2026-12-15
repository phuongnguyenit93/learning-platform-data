# Designing MFA Recovery

## 1. Practice Problem

In an enterprise management portal, users may lose a phone containing OTP, break a security key, or lose access to a device holding a passkey. Without a recovery path, they can lose access long-term. If the recovery path is too weak, an attacker only needs to bypass this path instead of defeating MFA.

The practice lab requires designing **MFA recovery for a multi-tenant application**, called **Harbor**. The design deliverable must explain who is authorized to recover, what evidence suffices, which state transitions are allowed, and why recovery cannot be used to call business APIs.

OWASP treats factor recovery and replacement as paths that can lead to account takeover; no single process fits all user groups. Recovery methods must be chosen by context and factor-change operations must be protected as well. [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA and Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

The thresholds, state names, and APIs in this article are illustrative designs for Harbor. They do not by themselves prove the system satisfies a specific assurance level.

## 2. Distinguishing Scenarios Before Choosing Recovery

| Scenario | Approach in the Practice Lab | What Must Not Be Assumed |
|---|---|---|
| Lost one device but still has another sufficient method | Sign in with remaining method, then manage factors with recent authentication | User is forced to go through helpdesk |
| Still has password and saved recovery code | Self-service flow verifying both | Knowing only the password suffices to remove MFA |
| No sufficient authenticator left, but account was previously proofed | Re-verification workflow matching records and policy | Any arbitrary ID document photo proves account ownership |
| No pre-established recovery evidence | Route to controlled review or cannot recover | Helpdesk must always have a bypass button |
| MFA managed by enterprise IdP | Recover at the authority managing the authenticator | App builds a local login path to bypass the IdP |
| Account disabled by HR lifecycle | Deny access recovery; handle account state via separate workflow | Recovery has authority to reactivate the account |

NIST SP 800-63B-4 distinguishes account recovery from binding a new authenticator while the user can still authenticate appropriately. For recovery of accounts capable of authenticating up to AAL2, the document specifies evidence combinations, such as a recovery code combined with a bound single-factor authenticator, or other options stated in the standard. Do not assume two codes of the same kind constitute two independent methods. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery).

In Harbor, the primary self-service flow is limited to **current password and a previously issued saved recovery code**. This flow does not cover the case of forgetting the password as well; password verification must not be silently skipped when that step fails.

## 3. Requirements and Security Invariants

### 3.1. Functional Requirements

Learners need to design full capabilities for:

1. Preparing backup methods while the account still has normal access.
2. Initiating a recovery request without disclosing whether an account exists.
3. Verifying evidence appropriate to the account type and tenant.
4. Allowing registration, verification, and activation of a replacement authenticator.
5. Revoking factors identified as lost or compromised.
6. Handling old sessions, refresh tokens, and recovery codes per policy.
7. Notifying, logging audit trails, and supporting fraud investigation.
8. Providing a support path for users unable to complete self-service without arbitrarily lowering requirements.

### 3.2. Invariants to Uphold

The conditions below form the contract of the practice lab:

- An unverified recovery request does not remove MFA, lock the account, or revoke valid active sessions.
- All evidence and contexts are bound to the exact account, tenant, purpose, and policy version.
- A cookie of an open session is not by itself sufficient to change MFA factors.
- An unverified recovery context has no business permissions; a verified context also only has factor re-enrollment permissions.
- A single saved recovery code can be consumed successfully only once across the entire system.
- A new authenticator that has not completed verification must not be used to create a full session.
- Recovery does not grant extra roles, change account ownership, or reopen disabled accounts.
- Retries do not create extra grants, authenticators, or out-of-contract revocation side effects.
- An expired, cancelled, or completed request must not transition back to an active state.

These invariants should appear in data design, APIs, and tests; not merely be written in UX documentation.

## 4. Threat Model

Assume an attacker may know the username, possess a leaked password, send direct requests, and replay captured data. In some scenarios, the attacker also holds a session cookie or has compromised email. Do not assume internal IPs are always trustworthy.

| Attack Vector | Goal | Control to Reflect in Design |
|---|---|---|
| Has password but lacks second factor | Remove MFA via recovery | Require pre-established additional evidence |
| Has stolen session cookie | Add attacker's authenticator | Re-authenticate or proper recovery conditions, not cookie alone |
| Compromised email | Use email as sole evidence | Do not equate email notifications with recovery authority |
| Replay recovery code | Perform multiple recoveries | Atomic, single-use consumption tied to exact code set |
| Swap account or tenant in request | Bind factor to another account | Server derives target from bound context |
| Persuade helpdesk | Bypass verification | Least-privilege roles, justified verification, independent approval when needed |
| Spam public requests | Lock out user or flood notifications | Abuse rate limiting; do not alter account state on unverified requests |
| Interruption after replacing factor | Maintain two inconsistent states | Transactional data, recoverable state, and retry mechanism |

A notification stating "a recovery request occurred" only has detection value. Successful delivery does not prove the request recipient is the account owner, and a waiting period does not by itself replace evidence.

## 5. Preparation Before a User Loses MFA

### 5.1. Backup Methods and Saved Recovery Codes

While the account is adequately authenticated, Harbor allows users to enroll backup methods and generate a set of saved recovery codes. The UI must explain how to store codes separately from a device that could be lost.

In the practice configuration, each code has a 256-bit random secret generated by a CSPRNG, accompanied by a non-secret identifier to look up the exact record. The server retains only a one-way verification value of the secret, bound to the account and code set. This is a practice choice for high-entropy codes, not guidance to hash short OTPs or passwords the same way.

NIST requires saved recovery codes to be stored hashed, subject to attempt limits, and invalidated after use; regeneration is also part of the lifecycle that must be handled. [NIST SP 800-63B-4 — Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery).

Additional design rules for Harbor:

- Do not store plaintext codes in logs, analytics, tickets, emails, or request history.
- Show secrets only at issuance; provide no API to read back plaintext code sets.
- Generating a replacement set must invalidate the old set and send appropriate notifications.
- A code belonging to A cannot verify B even with the same format.
- Prevent brute-force guessing across context, account, and request source, with accountable limits.

### 5.2. Notification Channels and Contact Changes

Notification channels are established while the user still controls the account. Do not let someone undergoing recovery enter a new email and treat that email as an already trusted channel.

Recently changed contact information can be a sign of account takeover. History and verification sources must be evaluated, but do not automatically revert to all old addresses: those addresses may also be compromised.

Principles on uniform responses, single-use secrets, and anti-abuse in the Forgot Password Cheat Sheet are useful when designing public endpoints. However, password reset and MFA recovery are two distinct processes; do not use password reset to automatically mark MFA as completed. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 6. Recovery State Machine

A Harbor request can move through the following states:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> EVIDENCE_VERIFIED: Sufficient evidence per policy
    REQUESTED --> MANUAL_REVIEW: Requires assisted verification
    MANUAL_REVIEW --> EVIDENCE_VERIFIED: Passes approved workflow
    MANUAL_REVIEW --> REJECTED: Insufficient evidence
    EVIDENCE_VERIFIED --> COOLING_OFF: Policy requires waiting
    EVIDENCE_VERIFIED --> REENROLLING: Permitted to re-enroll
    COOLING_OFF --> REENROLLING: Eligible and wait period elapsed
    REENROLLING --> COMPLETED: New factor verified and committed
    REQUESTED --> EXPIRED
    MANUAL_REVIEW --> EXPIRED
    EVIDENCE_VERIFIED --> EXPIRED
    COOLING_OFF --> EXPIRED
    REENROLLING --> EXPIRED
    REQUESTED --> CANCELLED
    MANUAL_REVIEW --> CANCELLED
    EVIDENCE_VERIFIED --> CANCELLED
    COOLING_OFF --> CANCELLED
    REENROLLING --> CANCELLED
```

`COMPLETED`, `EXPIRED`, `CANCELLED`, and `REJECTED` are terminal states. The diagram does not mean all cases are permitted to advance; every state transition edge must check conditions server-side.

`COOLING_OFF` applies only if policy selects it for the corresponding account type. Do not allow skipping the wait just because the user changes IP, calls support, or reloads the page.

More importantly, waiting is not evidence. A request lacking evidence must not become valid merely because it has existed long enough.

## 7. Self-Service Flow with Limited-Privilege Context

### 7.1. Initiating a Request

The client sends account and tenant locator information over HTTPS. The server applies abuse limits, creates an appropriate context, and returns a generic message. An opaque cookie can hold a random secret to bind the browser to the flow; possessing this cookie does not yet prove rights to the account.

Example public response:

```json
{
  "message": "Please continue with recovery instructions if the account is eligible.",
  "flowReference": "opaque-flow-reference"
}
```

Response design for existing and non-existing accounts must be evaluated across body, status, cookies, and processing time. Do not return `mfaEnabled`, full email, or factor lists from username alone.

### 7.2. Verifying Password and Pre-Issued Code

The user provides the current password and a saved recovery code. The server validates via a trusted verifier, records the outcome bound to the context, and atomically consumes the code.

Do not allow the client to send extra `verified=true`, `skipPassword=true`, or a new account ID to switch targets. Account and tenant identifiers must come from the relationship established server-side for the context.

If verification fails, the context does not receive re-enrollment permission. A correct password with a wrong code is insufficient to issue a business session or remove old factors.

### 7.3. Activating Re-Enrollment Permission

After sufficient evidence, Harbor grants the context only the ability to perform defined recovery operations. The context carries no administrative roles, cannot change email, and cannot read business records.

To handle lost responses, the context cookie can be established before the verification step. A server-side transaction updates the permissions of that exact context. Retries from the same context only read back the achieved state, without consuming extra codes or creating new grants. Other contexts must not benefit from this verification result.

If cookies are used, the design requires `Secure`, `HttpOnly`, an appropriate `SameSite` policy, and CSRF protection for state-changing operations. Recovery contexts and business sessions must be distinguished in the authorization checker. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

### 7.4. Registering and Verifying the New Authenticator

For passkeys, the server uses a maintained WebAuthn library and validates the ceremony against RP configuration. Registration must bind to the exact account, context, and challenge; user verification requirements must be enforced server-side when the profile demands it. User presence is not equivalent to user verification. [OWASP Passkey Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html).

In the practice lab, the new credential is in `PENDING` state. After registration, Harbor requires one verification check using the new credential with a separate challenge before activation. Learners must clearly describe which data is validated by the library and which challenge was consumed.

If implementing TOTP instead of passkeys, a new seed must be generated separately, stored encrypted, and held in pending state; do not copy the seed of the lost device. The user must prove they can generate a valid OTP before activation. Displaying a QR on the UI does not by itself prove the user enrolled successfully.

Verifying the new factor only proves the ability to use that factor. Authority to bind it to the account must come from the recovery evidence completed in earlier steps.

### 7.5. Completing and Returning to Normal Login

Harbor commits security changes per contract, invalidates the recovery context, and requires logging in via the normal flow. Do not automatically turn a recovery context into a full administrative session.

After successful login, the user is guided to generate and store a new set of recovery codes if the old set was invalidated. Do not put new codes into notifications or outboxes for convenient resending on lost responses.

## 8. Data Design and Concurrency Handling

### 8.1. Minimal Entities

| Entity | Key Data | Purpose |
|---|---|---|
| Account | `account_id`, `tenant_id`, `state`, `security_epoch` | Account scope and security state version |
| Authenticator | Owner, type, state, verification data, enrollment source | Manage old factors and pending factors |
| Recovery code set | Owner, generation, state | Controlled invalidation of a code set |
| Recovery code | ID, verification value, `used_at`, relation to set | Single-use consumption |
| Recovery request | Target, state, expiration, policy version, version | State machine and concurrency control |
| Recovery context | Request relation, token digest, scope, expiration, state | Bind browser with restricted permissions |
| Evidence reference | Type, source, timestamp, outcome, reviewer if any | Trace decisions without storing unnecessary secrets |
| Outbox event | Event ID, target, type, minimal notification data | Send notifications and integrate post-commit |

Do not use request ID as a bearer secret if it appears in logs or tickets. Having a reference identifier does not mean having authority to control the request.

### 8.2. Consuming Codes and Granting Single-Time Permission

The pseudocode below describes transactional requirements, not production-ready code:

```text
BEGIN TRANSACTION
  lock account and recovery request using a consistent lock order
  require account is ACTIVE and belongs to the bound tenant
  require request and context are not terminal or expired
  require policy permits this recovery method

  if this exact context already completed this verification step:
      return its current permitted state without creating another grant

  require fresh password-verification evidence bound to this context
  require evidence matches current credential/security version

  consume the matching active recovery code only if used_at is empty
  require exactly one code was consumed

  persist EVIDENCE_VERIFIED and the context's restricted scope
  persist an audit/outbox event without the password or recovery code
COMMIT
```

Expensive password verification can occur before the transaction, but the result must be time-bounded, bound to the context, and rechecked against the appropriate version before commit. Do not accept a client-supplied result flag.

An unprotected two-step "read unused code" then "write used" operation can allow two requests to win simultaneously. Use conditional updates, locks, or equivalent transactional mechanisms and verify the affected row count.

With retries on the same context, multiple HTTP success responses may occur for one persisted outcome. The proper assertion is only one consumption and one grant, not necessarily only one 2xx response.

### 8.3. Completion Transaction

Once the new factor is verified, Harbor's completion transaction needs to:

1. Re-verify account, request state, expiration, and required evidence.
2. Activate the exact pending authenticator of the request.
3. Invalidate authenticators identified as lost or compromised.
4. Invalidate the old recovery code set per practice lab policy.
5. Increment `security_epoch` so old sessions and refresh grants are rejected by the enforcement mechanism.
6. Terminate the request, context, and other recovery requests that have become invalid.
7. Write durable events for notification and investigation.

The practice lab assumes these authoritative states are managed by Harbor within the same transactional domain. If the authenticator resides at an external IdP, do not pretend a single transaction spans both systems. Coordination, retries, and pending states must be described, declaring completion only when changes at the authoritative place take effect.

Send emails post-commit via an outbox so retries are possible when the notification service fails. Credential data or plaintext recovery codes do not belong in notification payloads.

## 9. API Contracts and Support Workflows

### 9.1. Separation of Permissions on APIs

| Illustrative API | Required Permission or State | Permitted Action |
|---|---|---|
| `POST /mfa-recovery/requests` | Public, abuse-limited | Start flow, does not change factors yet |
| `POST /mfa-recovery/evidence` | Unexpired context, exact request | Submit and verify evidence |
| `GET /mfa-recovery/status` | Context belonging to flow subject | View allowed status details |
| `POST /mfa-recovery/enrollment/options` | Context with re-enrollment scope | Create challenge for new factor |
| `POST /mfa-recovery/enrollment/verify` | Same context and matching challenge | Verify pending credential |
| `POST /mfa-recovery/complete` | Sufficient evidence and policy conditions | Commit security changes |
| `POST /support/mfa-recovery/decisions` | Support role for exact tenant with decision authority | Record workflow decision, does not issue user session |

The server must not trust `accountId`, `tenantId`, or `credentialId` in the body merely because the caller has a valid context. Each referenced object must have the proper relationship to that context.

State-changing endpoints need CSRF protection if using cookies, rate limiting, and proper retry handling. Expiration must be checked server-side at every step, not only when creating the request.

### 9.2. Manual Review Is Not "Turning Off MFA for Users"

When all self-service options are lost, a support agent picks up a case but may only view necessary data. The workflow must specify verification information sources, authorized decision makers, conditions requiring additional approvers, and non-skippable steps.

For administrative accounts in the example, Harbor requires the intake agent and approver to be different people; no one may self-approve their own case. An enterprise choosing this model adds an extra control; it does not by itself prove compliance with a NIST level.

If using identity re-proofing, it must reconcile against existing workflows and account linkages. A record never previously proofed cannot be called "re-proofing" merely because the requester submits documents now.

Support agents must not ask for passwords, OTPs, or saved recovery codes over chat; must not directly edit an `mfa_enabled=false` column to close a ticket. If evidence is insufficient, the outcome may be inability to recover and routing through appropriate escalation.

## 10. Revocation, Notifications, and Handling Suspected Fraud

### 10.1. Revocation Must Have an Enforcement Path

In the practice model, sessions and refresh grants record `security_epoch` at issuance; upon use, checking components compare against the shared state source. Incrementing the epoch only works if every relevant access path actually checks it.

If an API only verifies a JWT locally without checking revocation state, old tokens may remain valid until expiration. When choosing caches or revocation mechanisms with delay, learners must document and measure the maximum window rather than claiming instant invalidation.

Removing an authenticator does not automatically invalidate all issued sessions or refresh tokens. The design must list each type of authentication artifact and how it is blocked after recovery.

### 10.2. Notifications Must Not Carry Secrets

Send notifications via established channels when recovery or relevant factor change events occur. Content can indicate time, device at a necessary level of detail, reference ID, and a path to report suspicious activity.

The reporting link must not automatically restore the lost factor or reopen old sessions. If used to pause a pending request, its effect must be strictly scoped and evaluated for denial-of-service risk. After `COMPLETED`, handling suspected fraud is an incident process, not reversing the state machine back to the old factor.

Logs and tickets only need correlation identifiers, evidence types, decisions, actors, and policy versions. Do not log secrets from forms or URLs. Events must be sufficient to answer who authorized recovery and which controls were applied.

## 11. Acceptance Test Suite

| ID | Test Case | Expectation |
|---|---|---|
| R01 | Correct password and valid saved code | Grant restricted re-enrollment permission, no business session yet |
| R02 | Password only | Do not remove MFA or grant re-enrollment scope |
| R03 | Session cookie or email access only | Do not bypass evidence conditions |
| R04 | Code from another account or tenant | Rejected, does not alter the other party's data |
| R05 | Resubmit already-consumed code from another context | Do not create another grant |
| R06 | Two concurrent requests using same code | Single consumption; no two independent flows both receive grants |
| R07 | Retry same context after verification response lost | Return saved state, do not consume again |
| R08 | Use recovery context to call data or role-granting API | Rejected |
| R09 | Wrong, expired, or other-context registration challenge | Credential is not activated |
| R10 | Credential created but usage not yet verified | Not considered recovery completion |
| R11 | Request expires during enrollment | Commit step rejected |
| R12 | Account disabled mid-flow | Not reactivated by recovery |
| R13 | Successful completion | New factor works; lost factor and old code set blocked per policy |
| R14 | Use old session or refresh token on another node | Blocked per published revocation contract |
| R15 | Email service temporarily fails after commit | Security state consistent; notification retried |
| R16 | Failure mid-completion transaction | No half-finished authoritative state changes appear |
| R17 | Support agent with wrong tenant or self-approval | Rejected with appropriate audit trail |
| R18 | Spam public requests for another user | Does not automatically disable victim's account or factors |

Run valid control cases for every critical branch. If all requests fail due to misconfigured WebAuthn, that is not evidence of secure recovery.

To test timing, use controllable clocks in unit/component tests; in integration tests, record exact timestamps and tolerances. To test concurrency, use synchronized starting barriers and inspect consumption, grant, and authenticator records rather than just counting HTTP statuses.

Practice cases use only test accounts, tenants, and secrets. Result reports must redact recovery codes, cookies, OTP seeds, and unnecessary personal data.

## 12. Capstone Deliverables

Learners need to complete a design package comprising:

1. Recovery scope and cases that must be routed to the IdP or other workflows.
2. Threat model and list of security invariants.
3. State machine with conditions, permissions, and expirations on each transition.
4. Data model, ownership constraints, and atomic consumption mechanism.
5. API contract, recovery context, and prevention of out-of-scope access.
6. Self-service flow, manual review, and handling of insufficient evidence.
7. Rules for activating new factors, revoking old factors, sessions, and code sets.
8. Test suite with controls, infrastructure failures, concurrency, and multiple nodes.
9. Notification evidence, auditability, and remaining limitations of the design.

A passing deliverable must explain both the path for legitimate users to regain access and why someone possessing only a password, email, or cookie cannot use the same workflow to take over the account. The destination is restoring controlled authentication, not creating a long-lived login exception.
