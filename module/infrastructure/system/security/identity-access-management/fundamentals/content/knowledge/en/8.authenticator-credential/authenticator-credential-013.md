# Authenticator Loss

## 1. Authenticator Loss Is Both a Security and Availability Event

**Authenticator loss** is a situation where a user no longer controls or cannot use an authenticator bound to an account. Examples include losing a phone with an OTP app, misplacing a security key, damaging a device holding a private key, or deleting an app without retaining the required credential.

This event creates two simultaneous problems:

- The legitimate user may be unable to log in.
- Someone else may have an opportunity to use the device, secret, or persisting sessions.

Do not wait for proof of unauthorized login before handling a lost authenticator. Nor should you treat every inability to log in as the same incident and apply a "disable MFA" button to all of them.

NIST treats loss, theft, damage, and unauthorized duplication as lifecycle events requiring management; it mandates timely invalidation of compromised authenticators. [NIST SP 800-63B-4, Section 4.3](https://pages.nist.gov/800-63-4/sp800-63b.html#loss).

In an IAM system, the goal is not merely helping the user get back into the account. The system must eliminate untrusted access paths, preserve permission boundaries, and return the user to the authentication level policy requires.

## 2. "Lost Device" Differs from "Lost All Authentication Methods"

One device can hold multiple components of an access chain. Conversely, a credential may still remain usable on another device depending on the mechanism.

| Scenario | What to Determine Before Handling |
|---|---|
| Lost primary security key while a registered backup key remains | Does the backup key meet current policy? |
| Lost phone holding TOTP | Which seeds and accounts resided on that device? |
| Phone lost while unlocked | Are email, password manager, or business app sessions active? |
| Deleted OTP app | Does a valid usable copy exist, and must the old secret be rotated? |
| Lost a device with synced passkeys | Does the credential remain on another device, and is the sync account affected? |
| Lost a device with device-bound credentials | Can another method be used without recreating the lost private key? |
| Forgot PIN or locked out of activating authenticator | Loss of usability; remediation depends on the authenticator |
| Forgot password while another authenticator remains | Does the change or recovery flow match the remaining evidence? |

The fact that someone can still log in does not mean the incident is over. They may still hold a backup key while the lost key remains accepted by the system.

Similarly, losing access to an OTP app does not prove the secret disappeared everywhere. If the secret was ever copied, copies can continue generating codes.

## 3. Four Tasks That Must Stay Distinct

When handling authenticator loss, separate the purpose and authority of each action:

| Task | Purpose | What Must Not Be Inferred |
|---|---|---|
| Report loss | Intake the event and initial details | Reporter already has login rights |
| Restrict or disable authenticator | Prevent use of the untrusted method | Requester may register any replacement method |
| Recover or bind new authenticator | Re-establish verified authentication capability | Granting extra roles or reopening a disabled account |
| Handle sessions and tokens | Block previously issued access paths when policy requires | Deleting a credential automatically invalidates all sessions |

Authority to **report a loss to reduce risk** can differ from authority to **recover full access**. Do not force someone who lost a factor to complete that very factor just to submit a loss report.

NIST describes alternative authentication methods when reporting loss and evaluating the authenticity of invalidation requests based on risk. That does not mean every public report is allowed to replace authenticators or issue sessions. [NIST SP 800-63B-4, Sections 4.3 and 4.5](https://pages.nist.gov/800-63-4/sp800-63b.html#invalidation).

In the illustrative Harbor system, an unverified report can open a case and guide next steps. Security changes are executed per policy matching evidence levels and incident signals. Never bulk-disable accounts solely from a username entered by a stranger.

## 4. Identifying the Scope of Impact

### 4.1. Mapping Devices, Credentials, and Accounts

Asking "which phone was lost?" is not enough to decide what data to revoke. Identify related bindings:

```text
Lost device
  ├─ TOTP authenticator for admin portal
  ├─ Passkeys or private keys for several services
  ├─ Logged-in email session
  ├─ Business application sessions
  └─ Notification or recovery-support channel
```

The list above is an example of dependencies, not a claim that every phone holds those items.

In IAM records, each credential should have an internal identifier, owner, type, state, and necessary management metadata. Users can assign labels like "work phone" or "backup key," but self-declared labels are not hardware evidence.

Never display TOTP seeds or private keys for support agents to "verify the device." Inventory must rely on metadata and ownership relationships, without requiring reading secrets.

### 4.2. Are Backup Methods Truly Independent?

If OTP, recovery email, and password manager are all accessible only from the same phone, they can all be lost when the phone is lost.

Two apps generating TOTP from the same seed are not two independent secrets. Replacing or disabling the old seed affects every copy using that seed.

With synced credentials, disabling a credential at the RP can cause all copies of that credential to lose access at the service. Never assume one Credential ID corresponds to exactly one physical device.

Backup planning is therefore not just counting login buttons. Examine whether methods share a device, sync account, secret, or recovery path.

## 5. Conceptual Handling Workflow

```mermaid
flowchart TD
    A[Receive loss report or detect incident] --> B[Assess evidence and impact scope]
    B --> C[Restrict or disable affected method per policy]
    C --> D{Method meeting requirements remains?}
    D -->|Yes| E[Authenticate with remaining valid method]
    D -->|No| F[Verified recovery workflow]
    E --> G[Grant appropriate authenticator management authority]
    F --> H{Sufficient recovery evidence?}
    H -->|No| I[Deny replacement authority and escalate appropriately]
    H -->|Yes| G
    G --> J[Register and verify new authenticator]
    J --> K[Handle sessions, tokens, and dependencies per policy]
    K --> L[Notify, retain audit trail, and log in via standard flow]
```

This diagram does not mean all actions must wait until the end of the flow. If the device holds exposed sessions, blocking sessions may need to happen immediately upon sufficient grounds. Exact ordering depends on incident severity and each component's authority.

There is also no edge saying "wait long enough and treat the evidence as valid." Waiting periods can serve as an additional policy control, never a replacement for verifying account authority.

### 5.1. Sufficient Replacement Method Remains

A user with a registered backup key can use that key to authenticate under current requirements and then manage the lost credential.

Check actual requirements. Having only a password left does not mean the user satisfied a flow requiring MFA. However, a still-valid password might be permitted by policy for a limited action like reporting loss and requesting suspension of the authenticator.

Do not force every user through a helpdesk if they already have a policy-compliant self-service path.

### 5.2. Insufficient Methods Remain

This case requires recovery. Acceptable evidence must be defined upfront based on account type, setup history, and risk level.

Options may include pre-issued recovery codes, other backup methods, or a verified support process. Never replace them with questions whose answers come from public profiles.

If evidence is insufficient, the outcome may be inability to restore access yet. Ticket-resolution pressure does not turn a weak method into sufficient evidence.

## 6. Credential State and Recovery Requests

### 6.1. "Reported Lost" Is an Event, Not Every System State

Harbor uses an illustrative model:

| Credential State | Meaning |
|---|---|
| `PENDING` | New credential being set up; cannot yet be used for ordinary login |
| `ACTIVE` | Permitted for use per policy |
| `SUSPENDED` | Temporarily paused during incident handling or review |
| `REVOKED` | Usage binding invalidated under Harbor policy |

In Harbor, `REVOKED` is a terminal state for the credential record. If the method needs to be re-established, the system goes through a proper new binding process; it never flips back to `ACTIVE` simply because the user says they found the device.

If temporary suspension is supported, unsuspending `SUSPENDED` must be a separately verified operation. Never let a request from the suspended credential itself unsuspend itself.

This is an example model; other systems may use different state names. What is mandatory in design is that the server truly enforces rejecting credentials according to their state.

### 6.2. Recovery Has Its Own Lifecycle

A recovery case may have verified evidence while the new authenticator is not yet activated. Or the lost credential may be blocked while the user has not yet qualified to receive a replacement method.

Do not use a single `recovered=true` flag to represent all those effects. You must know clearly:

- Which evidence was verified.
- Which credentials were blocked.
- What authority was granted for the recovery context.
- Whether the new credential has been verified in use.
- Which actions on sessions, tokens, or IdPs remain pending.

When an infrastructure step fails, record a pending state and handle retries properly. Never report "all access revoked" just because a ticket was closed in a support tool.

### 6.3. Concurrency Checks

Suppose a login challenge was created before the key was reported lost. Afterward, the credential is revoked, and then a valid assertion arrives at the server.

Harbor re-checks credential and account state at completion. An old challenge is not a license to bypass a security change that just took effect.

If caches, queues, or multiple nodes exist, define the window during which stale state may still be accepted and mechanisms to shrink it. Writing correctly to one table does not prove every login path is using the new state.

## 7. Replacing Authenticators by Type

| Lost or Untrusted Type | Handling to Design |
|---|---|
| TOTP | Generate a new secret, verify registration, and block the old secret; do not merely rename the device |
| Security key/WebAuthn | Register replacement credential and disable old credential in the right scope |
| Forgotten or suspected exposed password | Set a new password via proper flow; never send back the old password |
| Certificate and private key on device | Handle credential and revocation status at the authority, plus how verifiers check it |
| SMS channel or phone number | Evaluate number control and change flow; keeping the same number does not prove the old device is safe |
| Synced credential | Account for copies and the sync account; do not assume one device was isolated solely via RP action |

With TOTP, keeping the old seed and scanning it onto a new phone migrates or clones code-generation capability rather than eliminating copies an attacker might hold. When the goal is removing a suspected compromised secret, rotate the secret and enforce rejecting the old one.

With WebAuthn, the server's public key cannot recreate a lost private key. A replacement method is attached to the account via an authorized registration workflow.

Remote device lock or wipe can be a supplemental measure if supporting infrastructure exists. Never rely solely on it to invalidate credentials at the server: the device may be offline or the command unexecuted.

## 8. Losing an Authenticator Does Not Invalidate All Sessions

### 8.1. Credentials and Sessions Have Different Lifecycles

An authenticator is typically used to establish or elevate a session. Afterward, the application may accept cookies or tokens without requiring the authenticator on every request.

Thus, disabling a lost key prevents new logins, yet a cookie on a lost phone can still work unless addressed.

OWASP treats recovery and high-risk events as triggers for reviewing reauthentication and session lifecycle controls. [OWASP Session Management Cheat Sheet — Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events).

In Harbor, each access path requires distinct handling:

| Object | Impact to Confirm |
|---|---|
| Lost credential | Cannot be used for new logins or step-up |
| Web session on affected device | Blocked per incident policy |
| Related refresh grants | Stop issuing access tokens once revoked |
| Outstanding access tokens | Blocked via state checks or expire per lifetime contract |
| Sessions at SSO apps | Handled across the boundary between IdP and each app |

If you cannot reliably determine which sessions belong to the lost device, policy may choose a broader scope, such as revoking all sessions of the account. That is a risk-vs.-disruption trade-off, not a random action.

### 8.2. Revocation Must Have an Enforcement Path

A JWT verified purely locally by verifiers can remain accepted until expiration if verifiers do not check revocation state. Changing a password or deleting an authenticator does not alter that JWT's signature.

If using account security versions, revocation lists, or introspection, specify which components check them and what cache latency exists. Never just add a database field and declare instant revocation.

RFC 7009 describes OAuth token revocation and notes propagation delays may occur; impact on related tokens depends on policy and authorization server capability. [RFC 7009, Section 2.1](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

### 8.3. When Using an External IdP

Applications should not create a local password to bypass MFA at the IdP just because a user lost a device. Authenticators must be managed at the authority per the identity federation contract.

Blocking logins at the IdP also does not automatically guarantee local sessions in every application have ended. SSO design must state which apps receive events, which re-check state, and the maximum duration old sessions remain accepted.

## 9. Recovery Must Not Become an Account Takeover Path

OWASP notes that changing MFA is high-risk and should not rely solely on an active session; reauthentication and independent notification may be needed. [OWASP Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

In Harbor, recovery privileges are narrowly scoped:

```text
Permitted:
  - view necessary state of the recovery flow
  - register replacement authenticator when eligible
  - verify the new authenticator
  - complete security steps permitted by policy

Not automatically permitted:
  - read business data
  - grant additional roles
  - switch the account to another tenant
  - change account owner
  - reopen an account disabled by HR offboarding
```

If using one-time recovery codes, the server must consume them atomically and handle concurrency. Two requests must not use the same code to create two independent replacement grants.

Never log recovery codes, OTP seeds, passwords, or cookies into tickets. Support staff do not need to see the secrets users use to prove control.

For privileged accounts, Harbor may require a second independent approver on manual support branches. That is a control choice of the sample system, not a claim that all accounts require the same procedure.

## 10. Synthesis Scenario: Lan Loses Her Work Phone

Lan holds an admin account at Harbor. Her phone contains TOTP, logged-in work email, and an admin portal session. Lan also has a registered backup security key kept elsewhere.

Handling aligned with the illustrative policy:

1. Lan uses a trusted endpoint and official channel to report the incident.
2. The system determines the scope covering TOTP, related sessions, and the potentially affected email channel.
3. Lan authenticates using her backup security key as required by Harbor.
4. Old TOTP is disabled; Lan enrolls a new secret and completes verification.
5. In-scope sessions and refresh grants are handled per policy.
6. The system confirms enforcement across nodes and emits notifications through trusted remaining channels.
7. Lan logs in again with an eligible method; the case closes only when required effects show clear results.

Renaming the old TOTP entry to "new phone" does not resolve the incident. Clearing cookies only on Lan's current browser also does not block cookies still sitting on the lost phone.

If email is accessible only from that phone, do not treat email as a fully independent backup channel. Incident handlers must also evaluate the email account and notification reachability.

If Lan has neither the security key nor eligible alternative evidence, the system transitions to recovery. It never allows entering just a password to regain admin access because the user is in a hurry.

## 11. Operations, Notification, and Evidence

### 11.1. User Guidance

Messages should help users know:

- Official channel for reporting loss.
- What information to provide without revealing secrets.
- Which methods remain usable.
- Expected impacts such as being logged out of devices.
- How to recognize or report activity they did not perform.

Never tell users to click an arbitrary link in a support message and read back an OTP to a caller. Guidance workflows must align with anti-account-takeover goals.

### 11.2. Audit Trail to Record

Incident reports may need case ID, affected account and tenant, affected credentials, reference-level verified evidence, decision maker, state changes, and effective timestamps.

Never store plaintext secrets to prove "verified correctly." Minimize personal data in tickets and restrict access to appropriate roles.

Notifications must describe the event clearly enough for the account owner to spot discrepancies, without sending new replacement secrets in the same notification payload.

### 11.3. Completion Based on Effect, Not Just Ticket Status

Credential disablement may succeed while the session revocation service is failing. Harbor records what completed, what is pending, and how retries work.

For local state changes, appropriate transactions and durable events can handle post-commit effects. For external IdPs or apps, confirm results per that system's mechanism; never assume one overarching transaction spans every service.

If a required step has not succeeded, the UI must accurately reflect the current level of protection. Never turn a "loss report received" notice into a promise that "all unauthorized access has been blocked."

## 12. Cases to Verify in Design

| Test Case | Expected Outcome |
|---|---|
| Loss report lacking sufficient evidence | Intake recorded appropriately without granting authenticator replacement authority |
| Using policy-compliant backup method | Enters defined management permissions |
| Only password remains on account requiring MFA | Cannot obtain business session at full assurance |
| Revoked credential answers old challenge | Does not create new logins outside published validity contract |
| New credential registered but unverified | Replacement not marked complete |
| Recovery code submitted concurrently in two requests | Does not grant two independent authorities from one use |
| Old TOTP secret still exists on a copy | Codes from old secret rejected once replacement takes effect |
| Synced credential disabled | Impacts the exact credential scope; does not falsely claim only one device blocked |
| Node with stale cache | Enforcement latency measured and matches contract |
| Session revocation service fails | Pending state recorded; overall completion not reported |
| Account disabled while recovery is underway | Not reopened by recovery |
| Device found after credential was revoked | Credential not automatically reactivated |
| Session at RP persists after IdP change | Behavior matches designed session-linking policy |
| Logs and tickets inspected | No plaintext seeds, passwords, recovery codes, or cookies |

Positive and negative test cases must have proper controls. When testing revocation commands, record when the change occurred and when each verifier actually began rejecting, rather than just checking one flag in an admin page.

## 13. Common Misconceptions

**"Losing an authenticator is just a user-support issue."** It is also a risk of losing control over secrets and sessions. Security handling must coordinate with availability recovery.

**"Having a backup method means no need to revoke the lost one."** A backup method keeps the legitimate user authenticating; it does not disable the method someone else might hold.

**"Just changing the password stops all old access."** Other credentials, sessions, and tokens must be evaluated; each has its own revocation enforcement.

**"Finding the phone again makes the old credential safe automatically."** The device could have been accessed or secrets copied. Reuse must be decided by policy and current state, not merely finding it.

**"Successful recovery may elevate privileges so the user can keep working."** Recovery restores appropriate authentication capability. It does not grant extra permissions, switch tenants, or bypass account lifecycle states.

Handling authenticator loss well means knowing which mechanisms are no longer trusted, blocking their use in the right scope, addressing related access paths, and restoring authentication capability with proper evidence.
