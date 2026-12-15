# MFA re-enrollment — Re-enrolling Multi-Factor Authenticators

## 1. Objectives and Scope

In the **MFA Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, MFA re-enrollment is the process of setting up a replacement authenticator or binding after a user changes devices, loses an authenticator, or handles a security incident.

This process must answer two independent questions:

1. Does the operator have authority to change the account's authenticators?
2. Has the new authenticator been properly set up, verified as usable, and confirmed to meet policy?

A valid new TOTP code only proves the ability to use the new secret. It does not by itself prove the submitter holds authority over the old account. Ignoring this distinction allows an actor with a stolen password or session to enroll their own MFA and lock the account owner out.

This lesson helps readers:

- Distinguish re-enrollment, adding a backup, disabling a factor, and account recovery.
- Design re-enrollment authority with scope, expiration, and replay protection.
- Manage new candidates prior to activation.
- Replace TOTP, WebAuthn, or device bindings without opening a path to bypass MFA.
- Control revocation of old factors, recovery codes, sessions, and notifications.
- Handle failures, retries, and concurrent requests.

The states, data fields, and endpoints in this lesson are illustrative designs. Durations and evidence combinations must be defined per product. This lesson does not claim a flow achieves a specific AAL merely because MFA or passkeys are present.

## 2. Operations That Must Be Distinguished

| Operation | Purpose | Direct Outcome |
| --- | --- | --- |
| Add backup authenticator | Gain an additional accepted authenticator | New binding added; old binding may stay active |
| Re-enroll or replace | Transition to a new secret, credential, or binding | Replacement authenticator activated per decision |
| Suspend or revoke authenticator | Block an untrusted authenticator | That authenticator can no longer authenticate within its scope |
| Disable MFA requirement | Change sign-in policy | May lower account protection requirements |
| Account recovery | Regain access when unable to authenticate as required | Grants bounded authority to re-establish authenticators per policy |

For example, moving a TOTP app to another phone using the same seed preserves the same authentication secret. This operation does not eliminate the risk of someone else holding a copy of the old seed.

If seed exposure is suspected, re-enrollment must use a new seed and handle the old binding. Merely renaming a device in the UI does not rotate secrets.

Similarly, resetting a password does not automatically revoke TOTP, passkeys, sessions, or recovery codes. Each type has its own state and invalidation mechanism.

An error-prone design is:

~~~text
Disable MFA
Let user sign in with password
Remind user to re-enable MFA when convenient
~~~

That design creates a window where the account can be used under weaker conditions. The replacement flow should manage candidates and recovery authority directly, rather than turning disabling MFA into an intermediate step.

## 3. Establish Re-enrollment Authority Before Creating a New Authenticator

### 3.1. User Still Has an Authenticator Meeting Requirements

This is the re-authenticated change branch:

1. The user has an appropriate session to initiate.
2. The server requires a re-authentication event meeting policy for changing MFA.
3. The result is bound to the exact account, purpose, and timestamp.
4. The server grants bounded authority for one re-enrollment operation.

An old session does not automatically hold authority to change all factors. OWASP treats changing MFA factors as a high-risk action, recommending re-authentication rather than relying solely on an active session. [OWASP, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

For systems applying NIST SP 800-63B-4, binding an additional authenticator carries authentication-level requirements and notifications independent of the binding transaction. Specific rules must be checked rather than assuming "knowing the password suffices". [NIST SP 800-63B-4, Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#bind)

### 3.2. User Has Lost the Required Factor

A lost factor cannot be required as the sole condition to begin recovery. The user must go through a product-supported recovery method, such as a pre-established evidence combination or an authoritative verification workflow.

A successful outcome on that branch should grant authority for a specific action such as:

~~~text
REENROLL_MFA
    account: A
    allowed_method: TOTP
    replace: factor F1
    recovery_case: R1
    expires_at: policy-determined timestamp
~~~

This authority is not a full application session. It does not implicitly permit reading sensitive data, changing email, adding API keys, or deleting all other authenticators.

Receiving a code at a newly self-declared email only proves access to that new email. The server still needs policy-accepted evidence to change bindings of the old account.

### 3.3. Administrator or Support Performing Replacement

Operational authority must explicitly define:

- Who may initiate, who may approve, and who may complete.
- Which accounts, tenants, and authenticator types are in scope.
- What evidence permits the action.
- Whether separation of duties is needed for privileged accounts.
- Which actions require confirmation from the account owner via an appropriate path.

Support staff do not need to view TOTP seeds or collect device PINs to complete the workflow. Having permission to read a ticket does not create authority to change MFA.

## 4. Security Invariants to Preserve

1. **Authority to change MFA must be verified before granting setup capabilities that affect the account.**
2. **Inactive candidates may only be used in endpoints serving enrollment.**
3. **Verifying the new authenticator does not replace verifying account authority.**
4. **Candidate, proof, and completion decision must belong to the same account, operation, and version.**
5. **A revoked factor does not automatically reactivate when new enrollment fails.**
6. **A single-use grant cannot create multiple independent changes outside its granted scope.**
7. **Changing the authenticator set does not automatically raise the assurance level of existing sessions.**
8. **When no authenticator meeting requirements remains, the sign-in path does not automatically drop the MFA requirement.**

For example, an account whose only remaining factor was suspended due to an incident may transition to a state needing recovery. This state does not satisfy normal sign-in, rather than being a state allowing password-only sign-in.

Sign-in conditions must not be derived from an expression like:

~~~text
if no ACTIVE factor is found:
    skip MFA step
~~~

Account protection requirements are a separate policy. Lacking authenticators to meet policy must lead to the appropriate handling branch.

## 5. Data Model and Lifecycle

### 5.1. Separating Three Objects

| Object | Illustrative Data | Role |
| --- | --- | --- |
| Re-enrollment authorization | account, purpose, scope, evidence ref, expiry, state | Authorizes a defined action |
| Enrollment operation | operation ID, target factor, snapshot version, policy version | Tracks replacement progress |
| Candidate factor | candidate ID, method, material ref, generation, state, proof ref | Represents the new authenticator being set up |

`material ref` may point to an encrypted seed or a public key record, depending on factor type. Do not use a generic secret field and apply the same storage mechanism to all methods.

An illustrative model:

~~~text
ReEnrollmentOperation
    id
    account_id
    tenant_id
    authorization_id
    target_factor_id
    target_factor_version
    expected_factor_set_version
    policy_version
    candidate_id
    candidate_generation
    state
    expires_at

CandidateFactor
    id
    operation_id
    account_id
    method
    material_reference
    generation
    state
    proof_reference
    proof_expires_at
~~~

The server determines `account_id` from the authorized context and stored bindings. Changing a value in the request must not move the operation to another account.

### 5.2. Candidate Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING_UNVERIFIED
    PENDING_UNVERIFIED --> PENDING_VERIFIED: Verify new authenticator
    PENDING_VERIFIED --> ACTIVE: Valid replacement commit
    PENDING_UNVERIFIED --> EXPIRED
    PENDING_VERIFIED --> EXPIRED
    PENDING_UNVERIFIED --> CANCELLED
    PENDING_VERIFIED --> CANCELLED
    ACTIVE --> REVOKED: Revocation decision
    EXPIRED --> [*]
    CANCELLED --> [*]
    REVOKED --> [*]
```

`PENDING_VERIFIED` means a candidate verification check passed, not that it can be used for normal sign-in. Login queries must check active status and all relevant policy conditions.

If changing the candidate's seed, public key, or device, increment the generation or create a new candidate. Proofs from an old generation must not transfer to a new generation.

### 5.3. Re-enrollment Authority Can Be Bound to One Operation

One design uses the lifecycle:

~~~text
ISSUED -> BOUND_TO_OPERATION -> CONSUMED
                         -> EXPIRED or REVOKED
~~~

Once authority is bound to an operation, it can no longer be used to open another independent operation. Subsequent requests are checked against the exact bound operation.

This state split is a design choice to support multi-step flows. Do not require the client to resend the same token as a "new authorization" after every continue click.

## 6. General Re-enrollment Flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Authorization Service
    participant E as Enrollment Service
    participant D as State Store
    U->>C: Choose to replace MFA method
    C->>A: Re-authenticate or complete recovery
    A->>D: Store scoped and expiring authorization
    A-->>C: Restricted re-enrollment context
    C->>E: Start operation
    E->>D: Bind authorization to operation and candidate
    E-->>C: Method-specific setup information
    U->>C: Set up and present evidence from new method
    C->>E: Verify candidate
    E->>D: Store proof bound to generation
    C->>E: Confirm completion
    E->>D: Re-check and commit replacement
    D-->>E: Saved result
    E-->>C: Completed status
    E->>D: Process events via outbox written with commit
```

In this model, evidence is checked beforehand and the commit decision is re-checked when the change takes effect. An old approval result is insufficient if the account, candidate, or policy changed beyond permitted bounds.

If the old factor is still safe and is being replaced as planned, it can be kept until the new candidate is ready. If there are grounds for loss or exposure, measures to stop the old factor must be executed per incident workflow, without waiting for the above flow to finish.

NIST requires timely handling of compromised authenticators. Loss report verification conditions and impact scope still need to be controlled. [NIST SP 800-63B-4, Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b/events/#lost)

## 7. Re-enrolling TOTP

### 7.1. Issuing a New Seed for the Candidate

For replacement due to suspected exposure or lost seed control, the server generates a new random seed. The candidate starts in pending state and has a setup deadline.

Illustrative flow:

1. Verify re-enrollment authority.
2. Create operation and candidate.
3. Generate new seed via cryptographic random source.
4. Store protected seed along with algorithm configuration.
5. Deliver setup data over a protected channel for the exact context.
6. User adds configuration to authenticator app.
7. User submits code for the server to verify the candidate.
8. Server activates only upon the commit decision.

TOTP relies on a shared secret and time steps. Both sides must agree on parameters; RFC 6238 also requires protecting keys and preventing replay of previously verified OTPs. [RFC 6238, Algorithm Requirements and Security Considerations](https://www.rfc-editor.org/rfc/rfc6238.html)

Do not use a six-digit TOTP code as a seed. The displayed code is a short-lived output, not the root secret.

### 7.2. QR Codes and Setup Data Are Sensitive Data

TOTP setup QR codes typically contain enough data for an app to generate codes. Anyone holding a copy of the seed can continue generating codes even without holding the original phone.

Therefore, the design must:

- Serve setup data only to an active operation and the exact authorized person.
- Avoid letting the seed appear in public URLs, access logs, analytics, or ticket contents.
- Prevent inappropriate caching on responses containing setup data.
- Minimize third-party scripts on pages holding the seed.
- Handle closing, expiring, and cancelling operations so pending secrets do not persist indefinitely.

Displaying a device name only helps users recognize the binding. Renaming or re-scanning an old QR code does not invalidate the old seed.

### 7.3. Storing Seeds Differs from Storing Recovery Codes

The TOTP verifier needs the shared seed to compute expected values. Storing only a one-way hash of the seed generally does not support that task.

Seeds must be encrypted or managed in a protected verification mechanism with least-privilege access. OWASP distinguishes long-lived TOTP seeds from short-lived OTPs and recommends protecting seeds with encryption, such as via an appropriate KMS or HSM. [OWASP, TOTP Seeds and Validation Window](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#totp-seeds-and-validation-window)

A random recovery code can be verified by comparing a protected representation of the code. These two secret types have different lifecycles and usage needs.

### 7.4. Verifying Codes and Recording Usage

The server verifies the code against the seed, configuration, and chosen time window for the candidate. Attempt limits must be tracked per operation, account, and appropriate source; regenerating a candidate must not wipe out prior attempt counts.

The result can record:

~~~text
candidate_id = C2
generation = 3
proof_purpose = VERIFY_NEW_TOTP_FOR_REENROLLMENT
accepted_time_step = S
verified_at = verification timestamp
expires_at = proof expiration timestamp
~~~

Accepting the time step and saving the proof must be consistent so two verifiers cannot both accept a single code submission as two independent proofs.

Once the candidate becomes active, replay-protection state must be preserved. A code used to verify enrollment must not continue to be used as a fresh code for sign-in within the already-consumed time step.

Retries of the same request can return the saved proof per idempotency; that returns the old result, rather than accepting the OTP again.

Do not create a permanent blocklist for every six-digit string that ever appeared. Numeric strings can recur in the future; replay protection state must be bound to the factor, secret version, and appropriate time step.

### 7.5. Handling Clock Drift and Mis-Scans

An incorrect code may stem from scanning into the wrong account, mismatched parameters, or clock drift. The UI should help check these without asking staff to view the seed.

Do not expand the acceptance window infinitely to make enrollment succeed. If a clock-skew adjustment mechanism is needed, it must have bounds and separate monitoring.

Requiring two consecutive codes can be a product verification choice, yet is not a universal requirement for every TOTP flow. What matters is checking the right seed, configuration, and state of the authorized candidate.

## 8. Re-enrolling WebAuthn, Security Keys, or Push Devices

### 8.1. WebAuthn Uses a New Ceremony for Replacement Credentials

The server issues a registration challenge and binds the business context to the exact account, operation, candidate, and deadline. The response must be checked by a WebAuthn verifier following the full procedure.

Protocol checks include ceremony type, challenge, origin, RP ID, and corresponding authenticator, algorithm, or attestation requirements. Server-stored data regarding enrollment authority must still be verified separately. [W3C WebAuthn, Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)

Do not replace standard values like `webauthn.create` with a business name `REENROLL_MFA`. The business name is context managed server-side.

A new Credential ID must not overwrite another account's binding. Uniqueness constraints within RP scope and account authorization checks must be enforced at the appropriate data layer.

### 8.2. Usability Verification Is a Distinctly Purposed Step

A design may keep the credential pending after registration, then require a separate assertion from that credential before activation.

The candidate-testing endpoint must:

- Accept only the permitted candidate within the operation.
- Use a fresh, scoped, single-use challenge.
- Check authentication requirements per policy.
- Save proof bound to the exact public key and generation.
- Not grant a full application session merely because the test assertion succeeded.

This is a usability verification option. It does not replace the registration verifier and does not re-prove old account ownership.

If policy requires user verification or specific device types, compatibility errors are not a reason to silently lower conditions. The product must guide the user to an appropriate authenticator or a supported branch.

### 8.3. Push Devices Need Appropriate Cryptographic Binding

A push token helps route notifications to an app; knowing a push token does not by itself prove authority to register a device to an account.

The binding flow must clarify which device is being bound, who is approving, and what evidence confirms control of the device's key or secret.

QR codes or pairing codes must bind to a specific operation, have an expiration, and be single-use. On-screen approval must clearly state the action of adding or replacing an MFA method.

Do not continuously spam pushes to an old device to pressure the user into tapping approve. If the old device is unusable, transition to a policy-backed recovery branch rather than treating non-response as consent.

## 9. Changing Code Delivery Channels and Evaluating New Methods

### 9.1. Confirming a New Number and Authority to Change Numbers Are Two Checks

If the product supports changing a phone number used for authentication, a code sent to the new number only checks reachability of that number.

A proper flow needs both:

1. Evidence authorizing modification of the account's binding.
2. Evidence the new authenticator works under a supported method.

The new number should remain pending during verification. Do not update it to the primary recovery address before commit and then send an "account ownership verification" token to the very number just declared by the requester.

That approach creates circular evidence: an outsider supplies their channel, confirms their channel, and is treated by the system as the account owner.

### 9.2. Replacements Must Meet Method Policy

Successfully enrolling a weaker method does not automatically allow replacing a stronger one. For example, a privileged account may require a phishing-resistant authenticator; the recovery flow must not silently downgrade that requirement to receiving SMS.

Evaluate:

- Whether the new method is allowed for the account and action.
- Which properties were verified and which were only client-declared.
- Whether the new authenticator depends on a compromised device or vault.
- Whether the recovery branch allows changing method types or only replacing the same type.

Do not assume all passkeys share the same assurance level or all roaming keys share the same user verification capability.

### 9.3. Preparing Backups Requires Assessing Shared Dependencies

A new TOTP, recovery email, and backup codes residing on the same phone can all be lost in one incident. A new passkey saved into a compromised vault can also remain under the attacker's control.

The design must consider the independence of backup paths and the health of the environment receiving the new authenticator. Increasing the row count in the MFA list does not by itself prove the account has proper backups.

## 10. Committing Replacement and Revoking Old Factors

### 10.1. Two Different Replacement Plans

| Context | Handling Old Factor | When New Candidate Fails |
| --- | --- | --- |
| Planned device swap, old factor still safe | Can keep until replacement is approved | Retain old state per chosen policy |
| Lost, exposed, or grounds for untrustworthiness | Suspend or revoke per incident decision | Continue recovery branch; do not auto-reenable old factor |

If an overlap period is needed, that must be an explicitly decided behavior: what duration, which authenticators, and who can terminate it. Do not leave an indefinite overlap merely because cleanup was delegated to an unguaranteed job.

Conversely, authority to create a candidate does not automatically allow stopping all active factors. Target scope must be verified separately.

### 10.2. Illustrative Transaction

Suppose the candidate proof was verified by the verifier and safely stored. The commit step must re-check business state:

~~~text
BEGIN

Lock account and related records in consistent order
Read operation, authorization, target factor, candidate, and proof

Check:
    caller has valid context for operation
    account, tenant, purpose, and scope match
    authorization is bound to this exact operation
    operation, authorization, and proof have not expired
    current state permits commit
    factor set version and target version match expectations
    candidate ID, generation, and material reference are unchanged
    proof belongs to the right candidate and purpose
    new method meets applicable policy
    no hold or security change forces re-evaluation

Activate candidate
Revoke target within decision scope if not yet handled
Increment factor_set_version
Apply authorized session/recovery-code decisions
Consume authorization and record operation outcome
Close unnecessary challenges and contexts
Write audit and outbox

COMMIT
~~~

`factor_set_version` protects changes to the authenticator set. If a `security_epoch` mechanism exists to invalidate sessions, incrementing the epoch must follow a specific session decision rather than defaulting to conflating the two concepts.

If the target was already suspended due to an earlier incident, the operation must work with the recorded state and version. Do not require the target to be active to commit by temporarily restoring it.

If versions no longer match, return a result requiring reload or re-evaluation. Do not drop checks merely so the user can finish.

### 10.3. Do Not Hold Transactions Open While Calling External Services

Sending emails, pushes, or calling a slow provider should not prolong database locks during the replacement transaction.

Audit and outbox records can be written alongside the security change. Consumers handle notifications and sync post-commit, with controlled retries and deduplication.

If sending a notification fails after commit succeeds, do not re-enable the old factor to "roll back the email". The server must keep the committed security outcome, log the delivery error, and continue handling notifications.

### 10.4. Distributed Systems Need to Observe the New State

Activating a candidate or revoking a target in one database does not guarantee every verifier and cache immediately sees the change.

Deployment mechanisms must safeguard:

- Sign-in paths do not use stale caches to accept a revoked target.
- Consumers do not let older events overwrite newer state.
- Uncommitted candidates do not appear as active factors.
- Unavailability of a mandatory verifier does not result in skipping MFA.

If the architecture has latency, acceptable bounds and handling aligned with risk level must be defined. The UI should only report effects that have actually been executed.

## 11. Anti-Replay, Concurrency, and Retries

### 11.1. Single-Use Secrets Serve Different Purposes

| Data | Used For | Anti-Reuse Scope |
| --- | --- | --- |
| Recovery code | Supply evidence for recovery branch | Code and consumption recorded for the exact case |
| Re-enrollment authority | Permit replacement operation | Bound authorization and operation |
| WebAuthn challenge | Bind response to a ceremony | Corresponding challenge, ceremony, and context |
| TOTP code | Prove ability to use shared seed | Factor, seed version, and time step |
| Device pairing code | Link endpoint in authorized operation | Operation, purpose, and expiration |

Do not reuse a single generic token for password reset, email change, and MFA replacement merely because the actions live in the same UI.

### 11.2. A Used Recovery Code Need Not Be Resubmitted to Commit

A code accepted to grant recovery authority must be consumed and recorded in a consistent operation. The verification outcome is bound to the case and deadline.

Subsequent enrollment steps use this authorized outcome. They do not ask the user to resubmit a code already marked used.

If two requests simultaneously submit the same code, only one authorized outcome may be created per policy. Do not let each request obtain independent authority because both read "unused" before updating.

### 11.3. Two Tabs Replacing the Same Factor

Suppose tabs A and B both start at factor set version 10:

~~~text
Tab A:
    candidate CA
    expected version = 10

Tab B:
    candidate CB
    expected version = 10

Tab A commits:
    activates CA
    factor set version -> 11

Tab B commits:
    detects version 11
    does not use stale decision to continue replacing
~~~

The system can permit only one active operation or allow multiple operations while detecting conflicts at commit. Both approaches need clear rules for remaining candidates and authority.

Do not let tab B revoke CA merely because it selected "replace all MFA" from a stale state snapshot.

### 11.4. Retries After Lost Responses

If the server committed yet the client did not receive the response, a repeated request should return the saved result of the same operation.

Idempotency keys must bind to account, operation, action, and relevant payload. Reusing the same key with a different candidate must be detected, not returned as success as if it were the same request.

A status-reading endpoint can help the client recover UI state after network errors. That endpoint still needs authorization checks; knowing an operation ID does not automatically permit reading the outcome.

Do not generate new seeds, activate additional factors, or resend closed secrets merely because the client clicked "retry".

## 12. Managing Secrets, Abandoned Candidates, and Recovery Codes

### 12.1. Pending Secrets Also Need Protection

An inactive seed is still a secret. If leaked and the candidate is later activated, an actor may be able to generate codes.

Upon cancellation or expiration:

- Mark the operation and candidate unusable.
- Invalidate corresponding challenges and contexts.
- Void proofs that are no longer suitable.
- Delete pending secret material per chosen storage and retention mechanisms.
- Keep needed audit metadata without keeping raw seeds or tokens.

A slow cleanup process must not let expired candidates remain valid. Verifiers must check expiration at usage time.

### 12.2. Regenerating a Candidate Must Invalidate Old Proofs

A "generate new QR" button needs explicit behavior. If a new seed is generated, the candidate generation changes and any proof bound to the prior seed loses validity for activating the new seed.

Do not use two independent columns:

~~~text
seed = latest seed
verified = true from verifying old seed
~~~

Instead, proofs must bind to the exact material and generation. A retry request itself must also not silently create a new generation.

### 12.3. Rotating Recovery Codes by Incident Scope

After re-enrollment, the product may require re-establishing recovery paths. Replacing all old codes must follow policy or evidence they may have been exposed.

An illustrative mechanism uses `recovery_code_set_version`:

1. Prepare a new set using an appropriate random source.
2. Store protected representations for verification; do not put raw codes in logs.
3. Activate the new set and invalidate the old set in a consistent change.
4. Display the new codes in an authorized context.
5. Separately record recovery-path readiness status.

If old codes were ever on the lost phone, incident scope must account for that entire code set. Do not keep them merely because TOTP was replaced.

If the response displaying the new codes is lost, an authenticated operation can issue another set and invalidate the previous set by version. Plaintext does not need to be stored indefinitely just to support reloading.

### 12.4. Separating Factor Completion and Recovery Readiness

Two states can be tracked separately:

~~~text
factor_replacement = COMPLETED
recovery_readiness = NEEDS_SETUP
~~~

The product must decide which permissions, if any, the second state affects. Do not use it to open weaker sign-in.

A user clicking "I have saved the codes" only records a UI confirmation. It does not prove they stored the codes independently or will find them when losing a device.

## 13. Sessions After Re-enrollment

### 13.1. Factor Set and Session Evidence Are Two Data Types

An account having an active factor does not mean every session of the account authenticated with that factor.

Example:

~~~text
Session S1:
    created before the incident
    has no authentication using the new authenticator

Account A:
    new factor F2 is active

Conclusion:
    do not automatically upgrade S1 to MFA-authenticated with F2
~~~

NIST specifies that a session must not be considered at a higher AAL than the authentication event that created it. Thus, changing a configuration record cannot alter a session's authentication history and attributes. [NIST SP 800-63B-4, Session Bindings](https://pages.nist.gov/800-63-4/sp800-63b/session/#session-bindings)

### 13.2. Recovery Sessions Must Terminate at the Right Scope

After commit, unnecessary recovery contexts and challenges must be closed. The permission-clean path is requiring fresh sign-in via the normal flow with the activated authenticator.

If the product issues a new session immediately after enrollment, it must prove that session's authentication requirements were satisfied. Registration proof or a candidate verification code does not automatically substitute for all components of a sign-in.

New sessions need fixation protection and appropriate privilege, authentication timestamp, method, and expiration attributes. Do not reuse a recovery bearer token as a full application session.

### 13.3. Session Revocation Decisions Depend on the Incident

| Context | What to Consider |
| --- | --- |
| Planned device swap, no exposure signals | Which sessions require re-authentication per policy |
| Lost phone holding a session | Sessions and refresh tokens on that device |
| Password, email, or secret vault compromised | Broader scope of sessions and derived permissions |
| Stolen session used to start MFA change | Invalidate unauthorized grant and operation; handle affected sessions |
| Unable to reliably identify which device | Broader revocation scope if risk decision requires |

Authority to change one factor does not automatically allow an outsider to trigger account-wide sign-out. Broad-impact measures need basis and authority.

In self-contained token architectures, changing a factor does not immediately invalidate all old access tokens. Revocation mechanisms, version checks, introspection, or lifetimes suited to the architecture are needed.

If SSO is present, sessions at the identity provider and sessions at each application must also be evaluated separately.

## 14. APIs, UI, Notifications, and Support

### 14.1. Illustrative Endpoints

| Endpoint | Purpose | Key Conditions |
| --- | --- | --- |
| `POST /mfa/re-enrollments` | Create operation | Right-scoped authority, not bound to another operation |
| `POST /mfa/re-enrollments/{id}/candidate` | Create or swap candidate per policy | Right account, operation, generation, and limits |
| `POST /mfa/re-enrollments/{id}/verify` | Check new authenticator | Appropriate verifier and still-valid context |
| `POST /mfa/re-enrollments/{id}/commit` | Apply replacement | Proof, version, authority, and policy still suitable |
| `GET /mfa/re-enrollments/{id}` | Read permitted status | Read permission for the exact operation |
| `POST /mfa/re-enrollments/{id}/cancel` | Cancel incomplete operation | Authority and permitting state |

This is an example division of responsibilities, not a mandatory structure. Every mutating endpoint needs server-side authorization checks; hiding buttons in the UI does not replace access control.

For cookie sessions, appropriate CSRF protection is needed. Status-reading GETs must not have the side effect of activating or revoking factors.

### 14.2. Information Users Need

Before confirming, the UI should clearly state:

- Which authenticator is being replaced and which authenticators remain active.
- Whether sessions or recovery code sets need handling.
- When the change takes effect.
- What to do if the new setup fails.
- How to report a change the user did not request.

After completion, status must reflect the server-committed outcome. Do not report "MFA restored" merely because a QR code was displayed or the camera app scanned it.

Change notifications should use channels trusted per policy. A newly pending channel should not become the sole channel notifying about its own change.

Successful notification delivery does not prove the legitimate owner read or consented. If the channel also resides on the lost device, account for that limitation in incident response.

### 14.3. Useful Logs Without Secrets

Illustrative events:

~~~text
MFA_REENROLLMENT_AUTHORIZED
MFA_REENROLLMENT_STARTED
MFA_CANDIDATE_CREATED
MFA_CANDIDATE_VERIFIED
MFA_FACTOR_REPLACED
MFA_FACTOR_REVOKED
MFA_REENROLLMENT_EXPIRED
MFA_REENROLLMENT_CONFLICTED
RECOVERY_CODE_SET_ROTATED
RELATED_SESSIONS_REVOKED
~~~

Record operation ID, account ref, actor, authorization ref, policy version, candidate generation, before/after versions, and reason codes according to access permissions.

Do not log seeds, QR codes containing seeds, raw OTP codes, private keys, session cookies, or recovery tokens. Error output from libraries must also be filtered before entering logs or tickets.

Support staff should see which step is missing and which actions are authorized, rather than an override-all button.

## 15. End-to-End Examples

### 15.1. Planned TOTP App Switch

Minh still has working factor F1 and wants to switch to another device:

1. Minh re-authenticates per MFA change policy.
2. Server grants authority to replace F1 for one operation.
3. Server creates candidate F2 with a new seed.
4. Minh sets up and submits a code from F2.
5. Server saves proof bound to the exact seed generation.
6. Minh confirms the replacement.
7. Server commits F2 active and F1 revoked per decision.
8. Minh signs in or re-authenticates per post-change workflow.

F1 can stay usable during setup if policy permits and there is no incident. If Minh cancels before commit, F2 is closed and F1 keeps its existing valid state.

If the goal is only adding a backup, the decision scope needs to be adding a factor; do not revoke F1 via a replacement flow.

### 15.2. Lost Phone Holding TOTP and Session

Lan loses her phone and can no longer use F1. The loss report is handled through a verified branch; F1 is stopped per incident decision.

Lan uses supported recovery evidence to receive authority to enroll F2. This authority serves enrollment only, without opening app data.

Lan scans the QR code yet has not submitted a right code:

- F2 remains pending and cannot sign in.
- F1 does not automatically reactivate.
- Password-only sign-in still does not meet MFA policy.
- Lan continues the valid operation or restarts via a permitted branch once it expires.

When F2 completes, the system handles sessions on the lost phone and related privileges per incident scope. Replacing TOTP does not by itself resolve sessions sitting on the phone.

### 15.3. Actor With Session Wants to Add Their MFA

An actor obtains Ha's session S1 and opens the authenticator replacement page. The server requires eligible evidence for changing MFA.

The actor can install a TOTP app on their own machine and generate codes from a seed they know. That ability only proves control of that seed.

Without re-enrollment authority for Ha's account, the server does not create an activatable binding. Candidate creation, verification, and commit endpoints all enforce the same authority boundary, preventing the actor from skipping the first page and calling backend APIs.

A frontend flag like `recoveryApproved=true` does not change this decision.

## 16. Cases to Verify During Implementation

| Scenario | Expected Outcome |
| --- | --- |
| Only old session, lacking MFA change conditions | Cannot self-enroll new factor |
| User lost required factor | Supported recovery branch exists; does not require lost factor as sole path |
| Account ID or tenant ID altered in request | Does not move operation to another account |
| Authority granted for TOTP yet another method requested | Re-check scope and policy |
| Candidate lacks proof | Not active, cannot participate in login |
| Candidate verified yet not committed | Usable only in permitted enrollment context |
| Seed changed after verification | Old proof does not activate new seed |
| Two verifiers receive same TOTP code in same time step | Do not create two independent acceptances |
| Retry of already-succeeded verify request | Returns saved result if idempotency matches |
| Code used for enrollment re-submitted to sign in | Replay protection state remains enforced |
| WebAuthn challenge has wrong origin or operation | Rejected per protocol and context |
| Credential ID already belongs to another binding | Does not overwrite or transfer binding owner |
| Only new phone number confirmed | No authority yet to change old account's number |
| Candidate fails phishing-resistance requirement | Does not silently downgrade policy to finish |
| Old factor revoked, new candidate fails | Old factor does not automatically reactivate |
| No active factor left yet account still requires MFA | Does not open password-only sign-in |
| Two tabs commit from same factor set version | Conflict detected; does not mutate based on stale snapshot |
| Commit succeeded yet response lost | Retry returns old result, does not create extra factor |
| Operation expired yet cleanup job has not run | Verifier still rejects by deadline |
| Notification failed after commit | Security change preserved, notification retried under control |
| Consumer receives old revocation event after newer event | Does not overwrite newer version with stale state |
| New factor active, old session not re-authenticated | Does not automatically upgrade session authentication attributes |
| Old access token still verified offline | Apply revocation mechanism or realistic lifetime limit |
| Response containing new recovery code set lost | Reissue via valid authority, invalidate prior set by version if needed |
| Inspect logs, cache, analytics, and tickets | No seeds, sensitive QR codes, or raw tokens |
| Mandatory verifier or key store failing | Wait or handle error; do not skip MFA or accept candidate by default |

## 17. Key Takeaways

- MFA re-enrollment is an access-control change and must be protected as a sensitive action.
- Authority to change a factor, setting up a candidate, and verification evidence from the candidate are distinct steps.
- TOTP requires a new seed when the goal is eliminating an exposed old secret; WebAuthn requires credentials and ceremonies verified per protocol.
- A candidate becomes a sign-in authenticator only after a valid commit; old proofs must not be used for new material.
- A factor stopped due to an incident must not be restored merely to make a new flow more convenient.
- Recovery codes, single-use tokens, challenges, and TOTP codes need replay protection state matching their roles.
- Changing a factor does not automatically revoke sessions, raise session assurance levels, or restore all trust boundaries.
- Completion results must reflect the new active authenticator, properly scoped handling of the old authenticator, and controlled derived privileges.
