# MFA reset — Resetting Multi-Factor Authentication Factors

An employee loses the phone holding their authenticator app. They still remember their password, but can no longer generate TOTP codes. A support agent locates the account and clicks "Reset MFA." If that operation merely deletes the seed and allows password-only sign-in, the system has just created a bypass around the MFA requirement protecting the account.

**MFA reset** is the process of modifying or disabling authenticators bound to an account based on accepted authority and evidence, while controlling how the user re-enrolls. The outcome must be a deterministic, auditable access state rather than merely deleting a credential record.

In identity and access management (IAM), this operation connects credential lifecycle, recovery, session management, SSO, and privilege control. A reset does not automatically restore revoked roles, reopen suspended accounts, or substitute for handling a compromise incident.

After this lesson, learners will be able to define reset scope, choose appropriate verification paths, design scoped re-enrollment permissions, and explain how old sessions are controlled after the change.

## 1. "Reset MFA" must be defined as concrete actions

A single generic button can hide very different operations. Before implementing APIs or granting permissions to helpdesk staff, know which credentials are affected and which policies remain enforced.

| Scenario | Possible action needed | What must not be assumed |
| --- | --- | --- |
| Changing phones while old device still works | Enroll and verify new method, then revoke old method | Must delete all methods before adding a new one |
| Lost one authenticator while backup remains | Authenticate with remaining method and handle lost credential | Need to downgrade the whole account to single-factor |
| Lost all required methods | Policy-compliant account recovery, then grant re-enrollment | Knowing the password is enough for all accounts |
| Suspected seed or key exposure | Disable affected credential and handle related access state | Wait until user finishes setting up new method before disabling |
| TOTP mismatch due to clock or configuration | Diagnose cause within permitted scope | Every code error requires a reset |
| Admin requests disabling MFA long-term | Policy change or separately authorized exception | Same authority as one-time recovery support |

Changing a password and resetting MFA are also two different changes. Setting a new password does not invalidate a TOTP seed, passkey, or security key. Conversely, removing an MFA factor does not make an exposed password safe again.

For passkeys or authenticators capable of satisfying multi-factor methods on their own, do not think of reset merely as "removing the second factor." Scope can target a specific credential or the entire set of policy-accepted authenticators.

## 2. What evidence authorizes a reset?

### 2.1. The user still has a suitable authentication method

If the user still has a backup key or another accepted method, they can perform re-authentication required for credential management operations. The server must verify evidence, freshness, and context for that exact transaction.

An unexpired cookie does not prove the cookie holder is the account owner. OWASP recommends re-authenticating with a registered factor when changing MFA, evaluating risk, and notifying via an independent channel. [Source: OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

For example, a session created the day before may still view routine information, but needs step-up before deleting a security key. Clients must not send `mfaVerified=true` to substitute for server-managed evidence.

### 2.2. The user lost required authentication capability

When no compliant authenticator remains, the system moves to recovery. Options may include recovery codes, backup methods, recovery contacts, or pre-established support verification procedures. OWASP outlines these options and requires strict identity verification in support workflows. [Source: OWASP — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

Under NIST SP 800-63B-4, recovering an account with maximum AAL2 requires one of three paths: two recovery codes from different methods; one recovery code combined with a bound single-factor authenticator; or repeating identity proofing if the account was previously proofed. Two codes from the same method do not count as two different methods. [Source: NIST — Recovery at AAL2](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-at-aal2)

This is a requirement within the NIST guidance scope, not an assertion that every application has identical obligations. Still, a design that only sends an email link cannot claim compliance with every assurance level.

### 2.3. Reporting loss and granting recovery are two decisions

A credible report of device loss may require early protective action. NIST requires timely suspension, deactivation, or destruction of compromised authenticators upon detection. [Source: NIST — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b.html#loss-theft-damage-and-compromise)

However, being permitted to lock a lost authenticator does not equate to permission to bind a new authenticator and regain full access. The two actions have different consequences and can require different evidence and constraints.

A public endpoint accepting "I lost my phone" must never immediately wipe credentials for any arbitrary username. Doing so would let attackers lock out users en masse.

## 3. Separate reset scope from mandatory MFA policy

Suppose an account has:

```text
authentication_policy: MFA_REQUIRED
active_authenticators:
    - TOTP credential A
    - Security key credential B
```

If only the phone holding credential A is lost, the decision may be to revoke A and keep B after appropriate verification. There is no automatic need to delete key B or void all recovery codes without grounds for that scope.

If all accepted credentials must be revoked, the account can transition to:

```text
authentication_policy: MFA_REQUIRED
active_authenticators: []
access_state: REENROLLMENT_REQUIRED
```

Policy still mandates MFA. The user only receives a re-enrollment path after completing valid recovery; they do not gain application access as an MFA-satisfied session.

Contrast this with:

```text
authentication_policy: PASSWORD_ONLY
```

Disabling credentials and waiving the MFA requirement are not the same decision. Using a single `mfa_enabled=false` field for both authenticator state and policy easily causes systems to miss this distinction.

Least privilege also applies to support tools: permission to "reset TOTP for a user in a managed tenant" does not automatically include permission to permanently exempt MFA, change recovery email, or reopen a disabled account.

## 4. A controlled reset workflow

The model below illustrates a reset leading to re-enrollment. Some self-service cases can be auto-approved under policy; not every request requires manual staff approval.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Intake request
    REQUESTED --> EVIDENCE_VERIFIED: Sufficient evidence per policy
    EVIDENCE_VERIFIED --> APPROVED: Finalize authority and scope
    APPROVED --> RESET_APPLIED: Commit credential changes
    RESET_APPLIED --> COMPLETED: Re-enroll and authenticate per requirements
    REQUESTED --> DENIED: Not accepted
    EVIDENCE_VERIFIED --> EXPIRED: Evidence expired
    APPROVED --> EXPIRED: Execution grant expired
    DENIED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
```

This is a workflow state machine, not the entire account state. After `RESET_APPLIED`, the account may remain in `REENROLLMENT_REQUIRED`. If the re-enrollment grant expires, do not restore revoked credentials to revert to the old state.

### Step 1: Intake and triage

The request may describe a lost device or failing method. Those details aid triage, not authorize reset.

For public portals, responses should avoid disclosing whether the account exists or which methods it has. Return a generic message that the request will be processed if details match an eligible account. Rate limits must cover both request submission and evidence attempts.

### Step 2: Verify and evaluate current conditions

The server identifies the subject from verified evidence, checking tenant, account status, and privilege-tier requirements. The evidence source must bind to the exact workflow rather than being a free-text "verified" note in a ticket.

Privileged accounts may need extra approvals or controls. If an enterprise requires two-person approval, that is a policy choice to enforce—not an automatic universal rule for all systems.

### Step 3: Lock in the exact authorized action

An approval decision should specify:

- Target account and tenant.
- Affected credential or credential set.
- Reason and applicable policy version.
- Expiration of the execution grant.
- Which sessions, recovery artifacts, or pending attempts must be invalidated.
- Which narrow re-enrollment authority is granted.

Do not allow an operator to change "reset one TOTP" into "delete all factors and change email" after the initial request was approved. If scope changes, authority must be re-evaluated accordingly.

### Step 4: Apply and record evidence

Changes must be applied through a controlled function with final checks and deterministic transaction state. The user receives re-enrollment guidance if eligible; the account owner receives notification of the action via a managed channel.

### Step 5: Complete re-enrollment

The new authenticator must pass enrollment and method-specific confirmation. Scanning a QR, installing an app, or naming a device is not enough to complete it. Afterward, the system evaluates new session issuance against authentication policy rather than treating recovery itself as a full login.

## 5. Reset grants and re-enrollment grants must stay narrow-scoped

A recovery session or grant should permit only actions needed to complete the process. It must not carry all of the account owner's RBAC permissions into a context whose evidence has not met normal access requirements.

Example internal model for a reset execution grant:

```text
grant_id: opaque-operation-reference
purpose: MFA_RESET
subject_ref: internal-subject-reference
tenant_ref: internal-tenant-reference
approved_target_set: protected-credential-reference-set
approved_security_version: 24
evidence_ref: verified-evidence-reference
decision_ref: policy-decision-reference
expires_at: server-controlled-expiration
consumed_at: null
```

These references are not proof if the client can choose or alter them. The server creates and protects the decision; the request merely presents the corresponding artifact and intent within granted scope.

If using opaque bearer tokens, generate with sufficient randomness, limit lifetime, protect stored values, and enforce single use. If using signed tokens, signatures do not inherently provide single-use semantics or instant revocation; corresponding state management is still required.

After reset, an `MFA_REENROLLMENT` grant may permit starting and confirming a new authenticator, but must never permit:

- Reading business data just because the account owner is an administrator.
- Arbitrarily changing subject, tenant, or recovery channels.
- Creating long-lived API keys or assigning additional roles.
- Extending its own expiration or converting into a permanent MFA exemption.

In the example, the re-enrollment grant may live for 10 minutes. This is an illustrative product parameter, not a standard lifetime for all recovery grants. Upon expiration, continue through re-verified channels; do not open normal access so the user "has time to install an app."

If authenticated via cookies, execution endpoints need proper CSRF protection. GET requests from email links or link-preview crawlers must never execute credential-changing actions.

## 6. Final checks and atomic updates

Between approval and execution, the user might have added another method, the account might have been disabled, or the decision might have been revoked. Therefore, do not rely solely on checks performed when the ticket was created.

OWASP Transaction Authorization recommends a final verification gate bound to execution time to avoid bypassed authorization or time-of-check-to-time-of-use issues. [Source: OWASP — Transaction Authorization, Section 2.8](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#28-system-should-check-each-transaction-execution-and-make-sure-it-has-been-properly-authorized)

Pseudocode for an authorized reset:

```text
Receive evidence/operation grant and well-formed request.
Run preliminary checks and rate limits before expensive work.

In a transaction, using a consistent lock order:
    Read/lock account, request, and reset grant.
    Verify exact subject, tenant, purpose, and account state.
    Verify decision is uncancelled, grant is unexpired and unused.
    Verify security_version and approved credential set.
    Verify actor still holds authority at this point in time.

    Disable only the exact authorized credentials.
    Increment security_version per design.
    Invalidate old enrollment attempts and grants within policy scope.
    Mark reset grant used and record RESET_APPLIED.
    Preserve MFA_REQUIRED policy if still applicable.
    Set appropriate access state, e.g. REENROLLMENT_REQUIRED.
    Record session revocation state per chosen mechanism.

    If re-enrollment is permitted:
        Create narrow enrollment grant bound to the new security version.

    Write audit/notification events without secrets to outbox.
Commit before returning success.
```

The re-enrollment grant must be bound to the version **after** the change. If accidentally issued for the old version before incrementing, the user could immediately receive instructions that are already invalid; conversely, skipping version checks to fix that bug creates a revocation flaw.

Two requests using one reset grant must produce at most one effective state transition. Datastore transactions, locks, or conditional updates are required—not just an HTTP-layer boolean check.

If the version changed due to another operation, the system should re-evaluate current scope. Never blindly delete a new credential added after approval merely because an old snapshot granted "reset all."

Calls to an IdP or external system do not automatically sit inside a local database transaction. When multiple systems participate, design partial-processing states, controlled retries, and finalization rules. Do not report "revoked everywhere" after only queueing an event for another system.

## 7. Handle accurately by authenticator type

| Credential or artifact type | Impact to define |
| --- | --- |
| TOTP | Old credential/seed is no longer accepted by any relevant verifier |
| WebAuthn/passkey | Invalidate binding for the exact credential ID at the relying party |
| Push | Remove association for the selected device or credential; do not just delete display label |
| Phone number used as method | Treat number changes like sensitive channel/method changes with separate verification |
| Recovery codes | Define which used codes or batches need invalidation and when to reissue |
| Pending enrollment attempts | Prevent old QRs or challenges from completing post-reset against policy |
| Remembered devices | Evaluate whether "remember this device" artifacts remain exempt from challenges |

### TOTP: deleting from UI does not invalidate the secret

TOTP seeds may be cached across multiple nodes. If any node still accepts the old seed after reset, deleting the primary record did not take effect as communicated to the user.

Control caches, versions, and the actual verification path. Never email the old seed back to the user as a way to "restore the app," especially when reset was triggered by device loss or suspected exposure.

### Passkeys: server revocation does not delete client copies

Disabling a binding at the RP prevents that credential from being accepted by that RP as designed. It does not guarantee deletion of private keys on devices, synced copies, or credentials on other services.

Do not allow a revoked credential to be re-introduced through a weak endpoint using only its credential ID. New enrollment must follow proper enrollment flows and account policies.

### Recovery codes: single-use and batch rotation

A code used to prove recovery authority must be consumed so two requests cannot both succeed. Rules on whether to revoke the entire batch or retain unused codes must be defined by scenario and policy.

If the entire stored code set is suspected exposed, marking only the submitted code as used is insufficient for incident scope. Conversely, resetting one device is not a reason to automatically wipe all still-trusted backup options without a corresponding decision.

## 8. Old sessions can retain access after reset

Disabling an authenticator does not necessarily invalidate sessions created with it. The server might not re-invoke the TOTP verifier or public-key check on every request.

OWASP recommends re-authentication after risk events such as account recovery and major profile changes. [Source: OWASP — Session Management, Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events)

In a reset design, define the action for each access state:

| Access state | Question to answer |
| --- | --- |
| Session cookies | Destroy server-side sessions or force re-authentication? |
| Refresh tokens | Revoke specific grants or token families? |
| Self-contained access tokens | Do verifiers check revocation/version or just wait for expiry? |
| Trusted device cookies | Still allowed to skip MFA challenges? |
| IdP and SSO app sessions | Which system enforces session termination or downgrade? |
| Recovery/enrollment grants | Which grants are cancelled and which narrow grants are issued? |

For example, incrementing `security_version` in the database does not invalidate old tokens if resource servers never check that version. Implement verification checks and bound update propagation latency, or accurately document the window during which tokens remain accepted.

For suspected compromise incidents, scope may extend beyond revoking one authenticator. Review sessions, passwords, recovery channels, and sensitive actions. Do not assume resetting MFA resolved all of these components.

Users also must not inherit an "MFA authenticated" status merely because a reset process finished. New session evidence must satisfy actual policy rather than pre-assigning a high-assurance label.

## 9. Helpdesk and administrators are part of the threat model

A support caller may know a username, department, direct manager, or publicly findable personal details. Such data helps locate a profile, but does not implicitly prove authority to alter credentials.

Support processes must separate:

- The intake agent.
- The component or staff verifying evidence.
- The person or policy approving scope.
- The principal executing the technical change.

An organization may combine some roles for low-risk cases and separate them for privileged accounts. What must be ensured is that granted permissions are narrowly scoped and approvals cannot be bypassed with a self-entered note.

Internal operator permissions can be scoped by tenant, user group, authenticator type, and granted time window. Permission to reset administrative accounts should not come pre-bundled in every support agent's account just because they handle routine tickets.

Even if an operator holds an RBAC role, if a request violates ABAC conditions—such as targeting an account outside their managed tenant—the system must still deny it. Holding a support role is not a license to change every factor on every account.

Never ask users to read active login OTPs, send provisioning QR images, seeds, or entire recovery code lists to support staff over chat. If a recovery code is needed, it is submitted to the verifier within a designed flow rather than becoming multi-reader ticket content.

Change notifications should go to previously managed channels. If the same workflow both changes contact details and resets MFA, evaluate the risk of an attacker controlling the notification channel; never treat a new email provided by the requester as independent evidence.

## 10. SSO, revoked accounts, and workload identities

### Reset where credentials are owned

If the IdP manages MFA, SSO-integrated applications must coordinate with the IdP rather than merely flipping a local flag. A local application change does not prove the IdP authenticator was revoked.

Conversely, a successful IdP reset does not automatically end all local application sessions. Identify which systems hold sessions, which tokens remain alive, and which notification/revocation mechanisms are supported.

If a local fallback login path exists, it must obey appropriate policies. Never create a local password or drop local MFA to compensate for a user temporarily unable to enter SSO.

### Do not restore expired permissions

A departed employee may still have a personal email once used for recovery. Restoring the ability to hold a credential does not alter the decision to terminate that identity's access.

Account state and permissions are re-checked before execution and before issuing new sessions. A reset never unlocks an account suspended by another process unless explicit authority exists for that reactivation.

### Workloads use separate credential workflows

API keys, client secrets, certificates, and service accounts must not be modified via a user MFA reset button. They require separate rotation, re-issuance, or revocation workflows with corresponding authority.

If a human account holds permissions to manage workloads, their recovery must retain access restrictions during re-setup. A recovery grant must never be used to mint long-lived secrets and skip fresh policy-required authentication.

## 11. Errors, retries, and auditing

### Do not downgrade assurance when verification sources fail

Verification service timeouts, key-store errors, or IdP failures must be distinguished from valid evidence outcomes. Never turn errors into approvals just to let the user escape a loading screen.

A waiting period before execution can be part of risk controls, but creates no additional identity proof. "Waited 24 hours" does not equate to knowing who requested the reset.

### Do not restore dangerous credentials to fix UX errors

If a reset committed but the user never received the response or instructions, the system needs a path to check state and re-issue narrow authority after appropriate verification. Never re-enable a revoked seed or replay an already consumed recovery grant.

If only notification failed, retry delivery from the outbox without repeating credential deletion. Event data must remain separate from recovery grant secrets.

In distributed processes, confirmation from an IdP or cache may still be pending. Internal state must reflect that; operators should never receive a "revoked everywhere" message just because the first request was accepted.

### Auditing decisions and outcomes

An illustrative event:

```text
event_type: MFA_RESET_APPLIED
operation_ref: internal-operation-reference
subject_ref: internal-subject-reference
tenant_ref: internal-tenant-reference
actor_ref: internal-actor-reference
actor_type: SUPPORT_OPERATOR
decision_ref: verified-policy-decision-reference
scope: SELECTED_AUTHENTICATORS
resulting_access_state: REENROLLMENT_REQUIRED
policy_version: mfa-reset-policy-v3
session_action: POLICY_SCOPED_REVOCATION
```

Record who requested, which evidence types were verified, who or which policy approved, execution scope, and outcome. Never write recovery tokens, seeds, OTPs, backup codes, or full identity documents into routine technical logs.

If verification records must be kept, they belong in a dedicated store with appropriate purpose, access rights, and retention. A ticket link or operation ID does not by itself prove the process verified things properly.

Metrics can track reset rates by flow type, rejection counts, time to re-enrollment, and revocation propagation errors. Metric labels must be bounded; avoid putting accounts, tokens, or personal evidence into labels.

## 12. Scenarios to verify

| Scenario | Expected outcome |
| --- | --- |
| Unauthenticated requester submits arbitrary username | Does not immediately remove MFA or lock that account |
| Valid session lacks policy-required evidence | Cannot reset based solely on cookie |
| Lost all authenticators | Routes to recovery; does not pretend old factor verified |
| Recovery code used concurrently in two requests | Only one consumption takes effect |
| Client swaps tenant or subject after verification | Does not reset another account |
| Client widens scope after approval | Rejected or requires re-evaluation |
| New credential added after scope finalized | Not wiped based on stale snapshot ignoring version check |
| Two requests use the same reset grant | At most one change application |
| Decision expires or is cancelled before commit | Not executed |
| Account suspended while pending | Not reopened or issued new sessions against policy |
| Delete all authenticators on an MFA-mandatory account | Preserves MFA requirement and transitions to re-enrollment state |
| Recovery grant calls admin API or creates API key | Denied as out of scope |
| Old TOTP seed lingers in verifier cache | Revocation/version mechanism blocks continued acceptance per commitment |
| Pending enrollment attempt QR/challenge created pre-reset | Cannot complete against new state and policy |
| Old access token or trusted-device cookie used | Enforces announced limits and revocation actions |
| Notification fails after commit | Retries notification without resetting again |
| IdP or verification store fails | Does not convert error into valid recovery authority |
| Support agent outside assigned tenant | Blocked despite holding generic support role |
| Logging, tracing, and support tooling enabled | Does not leak authenticator or recovery material |

Concurrency checks must exercise real datastores and transactional mechanisms. Revocation checks must go through the resource server or target application's verification path, not just check that a database column changed.

## 13. End-to-end scenario

An administrator loses their phone containing TOTP while retaining a backup security key. Instead of disabling MFA for the whole account, the system requires appropriate authentication with the remaining key, allows handling the lost TOTP credential specifically, and applies policy to affected sessions.

If the backup key is also lost, the request routes to privileged-account recovery. Helpdesk cannot substitute department questions or send a link to a new email provided by the caller. Once evidence and approvals are satisfied, the reset executes, while the account keeps its MFA requirement.

The user receives limited authority to enroll a new authenticator. During this period, they cannot use administrative privileges to provision new accounts or create workload secrets. The new method becomes active only after confirmation, and new sessions are issued under active authentication requirements.

If an old session is later found to have created an API key during compromise, resetting MFA alone does not close the incident. Operations must investigate and revoke affected artifacts under separate procedures while preserving audit evidence.

An MFA reset is executed with control when the system knows exactly who is authorized to act, which credentials were affected, how narrow re-enrollment permissions remain, and which access states truly remain valid.

## References

- [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)
- [NIST SP 800-63B-4 — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b.html#loss-theft-damage-and-compromise)
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
