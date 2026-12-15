# Device Management, Factor Revocation, and Handling Unused Enrollments

An employee changes phones, enrolls MFA on the new device, and forgets to remove the old phone. Another person has two security keys, one of which sits unused as a backup for an entire year. When an employee leaves the company, the administrator removes the phone's name from the device management table, yet sign-in sessions and API tokens remain active. **All three scenarios involve the authentication lifecycle, yet none can be resolved simply with a "Delete device" button.**

Effective MFA management requires knowing **which authentication proofs are currently accepted, which accounts they are bound to, whether they remain under an authorized person's control, and whether revocation actually blocks access**. At the same time, cleaning up stale enrollments must avoid stripping users of their final backup method.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to understand the nature of multi-factor authentication and related factors. This is **general security knowledge, independent of programming languages or specific products**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **devices**, **authenticators**, **credentials/factor enrollments**, and **sign-in sessions**.
2. Design a lifecycle covering enrollment, activation, usage, replacement, revocation, and audit trails.
3. Evaluate removing a FIDO2 credential, invalidating a TOTP seed, unlinking a push app, changing a phone number, or invalidating recovery codes.
4. Classify **rarely used**, **unused**, **lost-control**, and **compromised** enrollments rather than treating them all identically.
5. Build workflows for device migration, lost devices, employee offboarding, and periodic review without causing accidental account lockouts.
6. Verify revocation effectiveness against both **authentication factors** and previously issued sessions/tokens.

## 1. Defining the Exact Object Being Managed

In a product UI, an entry might be generically called "My Devices." However, it can represent several different objects.

| Object | Nature | Example | What Does Revoking That Object Mean? |
| --- | --- | --- | --- |
| **Physical device** | Machine or hardware under a user's control | Phone, laptop, USB security key | May revoke device trust; does not necessarily invalidate individual credentials |
| **Authenticator** | Component creating or holding authentication proof | TOTP app, FIDO2 key, secure element on a phone | Invalidates the registered method/authenticator at the service |
| **Credential / enrollment record** | Link between account, service, and verification data | WebAuthn credential ID + public key; TOTP seed record | Service stops accepting the corresponding proof |
| **Authentication factor** | Category of evidence verified | Key possession, PIN knowledge, biometrics | Revoking one enrollment does not mean the user loses that entire factor type |
| **Session/token** | Proof issued post-authentication to maintain access | Session cookie, access token, refresh token | Requires separate expiration/revocation mechanisms |
| **Device management enrollment** | MDM/EMM record or org-managed device | Corporate laptop, enrolled BYOD phone | May affect posture/compliance; distinct from per-service MFA credentials |

For instance, a single phone may hold passkeys, a TOTP app, and a push app, while also holding sign-in sessions across three services. Deleting one "trusted device" record does not automatically destroy all those secrets, keys, and sessions.

Conversely, **a single physical FIDO2 key can hold multiple credentials for different relying parties (RPs)**. Revoking a credential at service A does not delete usage rights for that same key at service B; each RP must manage credentials enrolled with it.

```mermaid
flowchart TD
    U["A user account"] --> R1["WebAuthn credential at service A"]
    U --> R2["TOTP record at service A"]
    U --> R3["Recovery method"]
    R1 --> K["Security key or passkey"]
    R2 --> P["App on phone"]
    U --> S["Issued sign-in sessions"]
    K -. "May hold credentials for other services" .-> O["Service B"]
    P -. "Phone may be lost" .-> D["Device state"]
    S -. "Needs separate check" .-> T["Session/token revocation"]
```

**Fundamental rule:** before deleting, answer "which identifier is revoked, at which verifier, and do previously granted privileges remain valid?"

## 2. Lifecycle of an MFA Enrollment

A governance model should have clear states, though names and representations may vary across systems.

```mermaid
stateDiagram-v2
    [*] --> Pending: Enrollment request
    Pending --> Active: Verify and activate
    Pending --> Cancelled: Request expired/cancelled
    Active --> Active: Normal usage
    Active --> Suspended: Temporarily blocked per policy
    Suspended --> Active: Verified and legitimately reopened
    Active --> Revoked: Revoked/replaced
    Suspended --> Revoked: No longer trusted
    Active --> Revoked: Compromise detected
    Revoked --> Archived: Retain audit metadata per retention
    Cancelled --> Archived
    Archived --> [*]
```

| State | Meaning | Can Authenticate with This Credential? |
| --- | --- | --- |
| **Pending** | Awaiting proof that the enrollee controls the authenticator | **No** |
| **Active** | Bound to the account and currently permitted for use | Yes, when all policies are satisfied |
| **Suspended** | Temporarily paused due to risk or periodic review | No while blocked |
| **Revoked** | Verifier has invalidated the enrollment | **No**; never "restore" a suspected-exposed seed |
| **Archived** | Only minimal audit metadata remains | No |

This is a **conceptual model**, not a mandatory NIST structure or built-in vendor schema. Revoked enrollments should be considered permanently disallowed; to resume use, perform a **new enrollment and re-verify** per policy. Avoid accidentally restoring a credential flagged as compromised merely by flipping a status label.

### Three Overarching Principles

1. **Activate only after verification:** an incomplete enrollment request must not count as an active authenticator.
2. **Revocation decisions must be enforced at the verifier:** hiding a row in the UI is insufficient.
3. **Keeping trails does not mean keeping secrets:** store who/when/factor type/state, never OTP seeds, private keys, or recovery codes "just in case."

## 3. Enrollment Inventory: What to Record and What to Avoid?

Managing the lifecycle requires an **inventory of enrolled authenticators**, yet that inventory is also sensitive data.

| Management Field | Purpose | Notes |
| --- | --- | --- |
| Account ID and tenant/realm | Bind enrollment to exact person and org scope | Check against cross-tenant mistakes |
| Authenticator record ID | Distinguish individual enrollments | Stable internal ID; never use OTP as ID |
| Method type | FIDO2, TOTP, push, SMS, recovery codes, etc. | Do not call every method a "device" |
| Status | Pending/active/suspended/revoked | Effective status must be checked at authentication |
| Registration, verification, and last used timestamps | Detect stale enrollments and aid investigations | `last_used` alone is insufficient to infer an abandoned device |
| User-set description | Helps recognize primary/backup keys | Never treat user-supplied names as device proof |
| Assurance properties | UV/phishing-resistant/enrollment source, where evidence exists | Do not infer from device name or passkey label |
| Revocation timestamp and reason | Auditing and investigation | Never put authentication secrets in the reason field |
| Alert event / handling owner | Admin tracking and incident response | Restrict access to details |

Some credential types carry specific metadata: WebAuthn credential ID and public key, design-protected secrets for verifying TOTP/HOTP, push tokens, or verified phone numbers. **Never store raw OTP seeds or recovery details in descriptive/log columns.** A public key differs from a private key; storing a public key at the RP is a normal part of WebAuthn.

### Is "Last Used" Absolutely Reliable?

No. A **good backup key** may go unused for months because the user always uses their primary key. A synced passkey may be used on multiple devices without the RP necessarily identifying which physical device generated the assertion. A lost device might also have **no recent usage records**.

Thus `last_used` is a **review signal**, not sole justification to declare a credential abandoned or compromised.

## 4. New Enrollment: Stopping Session Hijackers from Adding Their Factors

Enrolling a new authenticator alters **future access rights**. If someone holding an old session cookie or password can immediately add a new key, they can retain access even after the account holder discovers the incident.

### Secure Enrollment Flow

1. **Identify account and request:** is the user self-enrolling or is an admin provisioning? Right tenant and right account?
2. **Reauthenticate when required:** demand commensurate authentication level and recency, prioritizing existing enrolled authenticators rather than trusting an old session alone.
3. **Create a time-limited enrollment request:** fresh challenge bound to account and transaction; disallow reuse.
4. **Provision and prove control of new authenticator:** verify response via method mechanism (WebAuthn assertion/registration verification, verification OTP code, or valid push proof).
5. **Save record with right status:** transition `Pending` to `Active` only after verification passes without duplicates/policy errors.
6. **Security notification:** notify via an appropriate channel that a new device/factor was added, providing a way to report if the user did not perform it.
7. **Audit and review old methods:** retain backup when needed, revoke old method if replacing, or detect signs of unauthorized enrollment.

```mermaid
flowchart TD
    A["Request to add device/authenticator"] --> B["Check session, permissions, and auth level"]
    B --> C{"Meets enrollment policy?"}
    C -->|No| X["Reject or controlled recovery"]
    C -->|Yes| D["Create expiring Pending challenge/request"]
    D --> E["Verify control of new credential"]
    E --> F{"Valid, right account, unrevoked?"}
    F -->|No| G["Cancel Pending, log failure"]
    F -->|Yes| H["Activate record, notify, and audit"]
```

### Examples by Method

- **WebAuthn/FIDO2:** RP checks challenge, origin, RP ID, registration data, UP/UV flags, and attestation conditions if required by policy; saves credential ID/public key for the right account.
- **TOTP/HOTP:** new seed delivered over protected channel; record stays inactive until verification code succeeds, with attempt limits and no seed/QR leaking into logs.
- **Push:** bind exact enrolled instance/authenticator, verify confirmation action, and never trust just a client-submitted device name.
- **Phone number:** verify channel usage rights per policy, recognizing SMS carries number-porting/SIM-swap risks and does not equal phishing-resistant authentication.

**Never treat "phone already appears in MDM" as automatic proof that the person enrolling MFA is genuinely the account owner.** Device management and factor enrollment can complement each other, yet remain two distinct decisions.

## 5. Distinguishing Actions Commonly Lumped Under "Delete Device"

| Action | What Changes? | What May Remain? |
| --- | --- | --- |
| Delete device name from UI | Display list or metadata | Credential at RP, sessions, and seed on device |
| Revoke WebAuthn credential at RP | RP stops accepting matching credential ID/public key | Key/credential remains on authenticator; credentials at other RPs |
| Revoke TOTP/HOTP seed | Server stops using that seed to verify codes | Seed copies on devices; previously issued sessions |
| Unlink push authenticator | Server rejects push approvals from that enrollment | Local app and data; previously issued sessions |
| Delete MFA phone number | Stops accepting that number for related functions | SIM or number persists outside service; number may be recycled |
| Remove device from MDM or remote wipe | Changes device management/state per MDM capability | Synced credentials elsewhere; RP sessions/credentials if unrevoked |
| Sign out session | Expires/revokes specific cookies or tokens | MFA credentials can still initiate new logins |
| Lock account / revoke permissions | Blocks access per IAM policy | Credentials may remain stored for recovery/auditing per workflow |

When a device is lost, **revoking the credential on the verifier side is often more essential than merely sending a remote wipe**: the device may be offline and never receive the wipe command. However, revoking credentials does not undo data already downloaded onto the device beforehand.

### Revocation Scope Can Be Broad or Narrow

- Revoke **one credential** when only one key is lost.
- Revoke **all credentials of the same type** when bulk seed/enrollment compromise is detected.
- Revoke **all methods and sessions of the account** when evidence shows full account takeover.
- Lock **organization access** immediately upon employee departure while handling credentials/tokens/devices per runbook.

Choose scope based on threats and related privileges; avoid deleting every factor in a routine phone-upgrade request, as that can strip the user of recovery paths.

## 6. Revocation Cases by Factor Type

### 6.1. FIDO2/WebAuthn Security Keys

The RP binds a credential ID to a registered public key. When revoking, the RP must **reject new assertions** from that credential, even if the device can still sign.

One physical key can hold credentials for the same or other RPs. Removing a credential from one RP does not wipe all contents from the key. If a key used across multiple services is lost, the user must **revoke it at each relevant RP** per their management capabilities.

### 6.2. Synced Passkeys vs. Device-Bound Passkeys

**Synced passkeys** can exist across multiple devices within a sync ecosystem. The RP may see **one credential** used from different environments; do not assume each usage maps to a separate physical device.

When a synced credential is suspected compromised, the RP must revoke the corresponding credential; the user may also need to inspect **sync accounts, trusted devices, and recovery flows**. Deleting a passkey on one phone **does not guarantee** all copies or RP sessions are invalidated.

For **device-bound passkeys**, losing the device may justify revoking the credential tied to that device, though severity depends on private-key protection and user verification.

### 6.3. TOTP/HOTP Apps

An OTP seed may have been copied to another device or backup. If a device is lost, merely uninstalling the app on a new machine **does not invalidate the old seed**.

If there are signs of seed exposure or inability to confirm control, you must:

1. Invalidate the old seed record at the verifier.
2. Verify the person authorized to change factors via an appropriate channel.
3. Enroll a new authenticator with a **new seed**.
4. Confirm codes from the old seed are rejected; handle issued sessions if risk demands.

For **HOTP**, advancing the counter or resynchronizing does not solve **seed exposure**. For **TOTP**, adjusting clock drift also does not make an exposed seed safe.

### 6.4. Push and Phone Numbers

For push, remove the binding of the **enrolled instance/authenticator**, not just the display label "My iPhone." Check alternative methods, prior approvals, and other valid push devices.

For SMS, a phone number can **change owners or undergo SIM swap**. When users change numbers or leave, update records and related recovery mechanisms; never treat SMS receipt at an old number as permanent proof of account ownership.

### 6.5. Recovery Codes

Recovery codes also have a lifecycle: creation, issuance, single-use consumption by design, replacement/revocation, and monitoring. When a user reports losing a code set or sharing codes, **invalidate the suspected-exposed set and issue a new set** after proper verification.

Never store plaintext codes in logs or support tickets. Successful use of a recovery code should be treated as a **major security event**, with alerts and follow-up review per policy.

## 7. Handling Long-Unused Enrollments

An entry "unused for 180 days" could be:

- A **backup** FIDO2 key stored safely.
- An old phone no longer used yet still holding a TOTP seed.
- A synced passkey used via another device while `last_used` did not reflect it accurately.
- An SMS method tied to a phone number that changed owners.
- A credential once used for a now-decommissioned app, or belonging to a departed employee.

Therefore **rarely used != unnecessary != compromised**.

### 7.1. Risk-Based Review Workflow

1. **Identify candidates:** based on record age, `last_used`, account status, device/phone changes, and authorized data sources.
2. **Classify role:** primary method, backup, privileged account, break-glass, or already replaced?
3. **Check data reliability:** is `last_used` updated across every channel, app, and synced copy?
4. **Notify user or owner:** clearly show which record will be affected, how to confirm continued use, and how to enroll a replacement.
5. **Verify post-revocation accessibility:** does the account retain at least one policy-compliant authentication/recovery path?
6. **Set appropriate state:** keep, require re-verification, suspend, or revoke; **never auto-lock all methods**.
7. **Record outcomes and post-check:** verify revoked credentials are rejected and legitimate users retain a sign-in path.

Some organizations set 90- or 180-day review thresholds, yet those are merely **examples of internal milestones**, not standard requirements for all authenticator types. Thresholds must adjust to credential role, risk, and retention policy.

### 7.2. Do Not Accidentally Delete Backup Methods

Backup keys are expected to be **rarely used**. Auto-deleting based on `last_used` can strip users of their sole recovery path right when their primary device is lost.

Better measures:

- Label **"backup"** and ask the owner to confirm they still hold the key.
- Let the user test re-verification with a permitted challenge without revealing secrets.
- Send warnings prior to changes and assist with enrolling replacements.
- Maintain separate policies for privileged and emergency accounts.

**Never ask users to email OTP codes or seeds to prove a backup key still works.** Testing must occur inside the official authentication flow.

### 7.3. When Should Revocation Be Immediate?

Do not wait for an "unused days threshold" when strong evidence exists, such as:

- The account's access terminated per HR or contract decision.
- The device/authenticator was reported lost, stolen, or reclaimed from the user.
- Signs of exposed seeds, recovery codes, or credentials.
- A method was enrolled without authorization or on the wrong account.
- A phone number was confirmed no longer under the user's control.
- Policy or compliance requirements **no longer permit** a specific authenticator type.

During incidents, timely revocation matters more than waiting for periodic cleanup cycles.

## 8. Device Migration: Avoiding Gaps and Uncontrolled Overlaps

### Migration When Old Device Still Works

For instance, a user switches phones holding a TOTP app:

1. Sign in and **reauthenticate** via a permitted method.
2. Initiate a **new record with a new seed**; never tell support to copy the old seed.
3. Complete TOTP verification on the new device.
4. Verify a policy-compliant method and backup path exist.
5. **Revoke the old seed**, confirming codes from the old seed fail.
6. Check active sessions and send a change alert.

If the system allows a transition window where **both methods remain active**, scope and duration must be controlled. Never leave old devices lingering forever because "migrated but forgot to delete."

### When the Old Device Is Lost

1. Verify the requester via **an enrolled backup method or sufficiently assured recovery**.
2. Identify credentials tied to the lost device, distinguishing syncable types from device-bound types.
3. Revoke untrusted records; handle related sessions/tokens according to risk.
4. Allow new enrollment via a protected flow; never grant full access based solely on "I lost my phone."
5. Notify, audit, and monitor for anomalous usage.

**Account recovery is not a permanent exemption from MFA.** The goal is returning to a strong, properly lifecycle-managed authenticator set.

## 9. Factor Revocation Differs from Session Revocation

This is an operational mistake with major consequences: a system revokes an OTP seed or FIDO2 credential yet **sign-in cookies remain accepted**. Someone who seized the device or session prior to revocation can keep operating until the session expires or is invalidated.

```mermaid
flowchart TD
    A["Lost device or suspected compromise"] --> B["Revoke credential at verifier"]
    A --> C["Identify related sessions, refresh tokens, and API tokens"]
    B --> D["Block new sign-ins with old credential"]
    C --> E["Revoke/restrict sessions per risk scope"]
    D --> F["Verify results"]
    E --> F
    F --> G["Enroll new authenticator, verify, and audit"]
```

| Decision | What to Verify |
| --- | --- |
| Revoke a credential | Does the verifier still accept the old credential ID or seed? |
| Revoke app session | Do old cookies/session IDs still work in that app? |
| Revoke refresh token | Can a new access token be requested from the revoked refresh token? |
| Self-contained access token | Could it remain accepted until expiry if the system checks only signatures without instant revocation? |
| IdP/SSO session | Does signing out at the IdP actually terminate RP sessions per policy? |
| Managed device | Did the lock/wipe command succeed, or is the device offline? |

**Changing a password or revoking an authenticator does not inherently revoke all API tokens, app sessions, or other devices.** Check the exact mechanisms of each involved system.

### When Is Broader Revocation Needed?

- **Proactive phone upgrade, no signs of compromise:** usually only revoking the old method and checking rights/sessions per policy suffices.
- **Stolen device, PIN/lock no longer trusted:** consider revoking sessions on that device and related credentials.
- **Evidence of account takeover:** may require revoking all sessions, refresh tokens, newly enrolled unauthorized credentials, and other rights/tokens.
- **Employee departure:** terminate organizational entitlements, disable accounts/sessions, and handle credentials per offboarding workflow; do not merely hide the device.

Decisions must be documented in runbooks based on threat scope; **avoid revoking everything across all users needlessly** during routine changes.

## 10. Organizational Scenarios: Onboarding, Role Change, and Offboarding

### When Employees Join

Workflows should link the right **authorized identity**, the right device recipient, and the right credential:

- Establish account and privileges before issuing authenticators.
- Enroll primary method and backup method with sufficient assurance.
- Verify successful enrollment in the protected service itself.
- Clarify who is responsible when devices break/are lost; instruct how to report.

Never share one seed across a team or use a shared MFA device when policy requires individual accountability.

### When Changing Roles or Replacing Corporate Devices

Evaluate whether new admin privileges require **phishing-resistant authentication, user verification, or managed authenticators**. A still-working TOTP credential does not prove it is strong enough for the new role.

Reassigning an old device to another employee must separate **device management**, **the previous user's credentials**, and **local sessions/data**. Wiping/clearing devices must accompany revoking enrollments at corresponding services.

### When Leaving or Losing Access

A typical sequence:

1. Confirm approved termination time and scope of entitlement removal.
2. **Disable organizational account/entitlements at the authorization source**, without waiting for device retrieval before blocking access.
3. Revoke related sessions, refresh tokens, and credentials per system policy.
4. Revoke MFA methods, other admin accounts, API keys, and delegated rights within scope.
5. Handle corporate hardware, data copies, and endpoint management actions.
6. Verify no access remains via SSO, standalone apps, or legacy channels.
7. Retain minimal audit records without keeping active seeds/credentials just for reference.

**Stopping new logins** and **terminating existing sessions** are two separate verification items during offboarding.

## 11. Emergency Accounts and Rarely Used Backup Methods

A break-glass account or backup key may be rarely used **by design**. Cleaning up based solely on age or `last_used` threatens recoverability when primary authentication infrastructure suffers an outage.

Dedicated policies for these enrollments need:

- **Clear owner**, overseer, and approved purpose.
- Authenticators protected independently of infrastructure prone to shared outages.
- Periodic safe usability checks without exposing secrets.
- Alerts on every unusual usage.
- Replacement roadmap before credentials, devices, or responsible staff expire.

**Never auto-apply "delete every method unused after N days"** to emergency accounts without evaluating recovery plans and assurance policies.

## 12. Sample Policy: Classification, Reminders, and Revocation

An organization can express policy logically and map it onto specific IAM/IdP systems.

```yaml
# Illustrative policy sample, NOT a standard IdP configuration
factor_lifecycle_policy:
  enrollment:
    require_fresh_authentication: true
    verify_new_authenticator_before_activation: true
    notify_existing_contact: true

  inventory:
    track_owner_type_status_and_timestamps: true
    label_backup_authenticators: true
    never_log_otp_secrets_or_recovery_codes: true

  dormant_review:
    candidate_after_days: organization_defined
    require_context_and_owner_review: true
    warn_before_revocation_when_safe: true
    preserve_approved_emergency_and_backup_paths: true

  revocation:
    enforce_at_verifier: true
    review_session_and_refresh_token_scope: true
    keep_minimal_audit_metadata: true
    re_enroll_with_new_secret_if_compromised: true

  offboarding:
    disable_entitlements_at_authorized_time: true
    verify_existing_sessions_are_handled: true
    verify_related_credentials_and_channels: true
```

`organization_defined` is where the organization selects thresholds after risk analysis; **never use the YAML template itself as proof that controls are enforced**. Enforcement must live in the verifier/RP, session system, and authorization source—not merely in an approval form.

### Separating Administrative Outcomes from Security Outcomes

A "delete enrollment" request is complete only with sufficient proof:

```text
Right account + right credential
            ↓
Enforce revocation at the verifier
            ↓
New requests using old credential are rejected
            ↓
Evaluate and handle related sessions/tokens
            ↓
Audit, notify, and preserve remaining valid access paths
```

If a row was deleted from a dashboard yet the verifier still accepts the old signature/code, that is **not completed revocation**.

## 13. Short Runbooks for Three Scenarios

### Scenario A — User Upgrades Phone, No Signs of Compromise

| Step | Action |
| --- | --- |
| 1 | Inspect account and enrolled methods |
| 2 | Reauthenticate, create new enrollment, and verify success |
| 3 | Evaluate remaining backup methods |
| 4 | Revoke old method record; do not just delete device name |
| 5 | Confirm old method is rejected in an appropriate test context |
| 6 | Notify of change and close record |

### Scenario B — Device Lost, Suspected Takeover

| Step | Action |
| --- | --- |
| 1 | Verify loss report via trusted channel, classify risk |
| 2 | Revoke at-risk credentials/seeds; review sessions and tokens on device |
| 3 | Check for unusual new enrollments, email changes, recovery codes, and API keys |
| 4 | Use sufficiently assured fallback/recovery to enroll new authenticator |
| 5 | Confirm old credentials cannot sign in and suspicious sessions are handled |
| 6 | Record timeline and alerts; assess incident root cause |

### Scenario C — Cleaning Up Unused Enrollments

| Step | Action |
| --- | --- |
| 1 | Filter candidates by relevant signals: age, role, account status |
| 2 | Distinguish valid backups from genuinely superseded enrollments |
| 3 | Verify owner, notify, and assist creating alternative methods if needed |
| 4 | Revoke records confirmed unneeded within approved scope |
| 5 | Verify no accidental user lockout and no lingering active old credentials |
| 6 | Save results and flag unverifiable cases for follow-up |

## 14. Testing and Monitoring Effectiveness

Testing should use **authorized accounts and devices**; never test revoking another user's credentials.

| Test | Expected Result |
| --- | --- |
| Unverified `Pending` record | Cannot complete sign-in |
| Enrolling new factor with stale session | Prompted to reauthenticate per policy |
| Revoking a WebAuthn credential | New assertions with that credential rejected at RP |
| Revoking an OTP seed | Codes from old seed no longer accepted |
| Revocation between concurrent requests | Post-revocation requests must not keep succeeding due to stale cache/state outside design limits |
| UI-only device deletion | Tests show if verifier still accepts it, admin action failed |
| Revocation due to lost device | In-scope sessions/tokens handled and verified |
| Cleaning up a rarely used backup key | Does not remove the account's final backup path |
| Revoking a synced passkey | RP rejects revoked credential from every synced device |
| Employee departure | New logins, old sessions, and org-scoped APIs blocked per policy |

### Operational Metrics Worth Tracking

| Metric | Meaning | Caution |
| --- | --- | --- |
| Active credentials per account | Assess backup resilience and attack surface | Many credentials is not inherently bad |
| Stale enrollments awaiting review | Spot lifecycle backlog | Does not mean all must be deleted |
| Anomalous factor add/delete events | Detect account takeover or support abuse | Needs context and false-positive tuning |
| Time from loss report to revocation | Measure response speed | Depends on incident priority |
| Revocation failure / unverifiable rate | Spot mismatch between dashboard and verifier | Must check consistency and caching |
| Lockout rate following cleanup | Measure impact on legitimate users | Minimize via warnings and fallback |
| Offboarding rate with lingering valid sessions | Measure entitlement-closure gaps | Must cover SSO, apps, and relevant tokens |

Do not store raw seeds or tokens to compute metrics. Favor event codes, internal IDs, and minimal metadata with access controls.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating "device" and "credential" as identical | Revoking wrong object or missing credentials | Manage clear boundaries by RP and method type |
| Deleting one UI row and assuming revoked | Verifier may still accept old proof | Verify effectiveness on the verifier side |
| Wiping only the old device | Device may be offline; sessions/seeds still work | Revoke at verifier and handle sessions |
| Deleting everything unused after fixed days | Loses backup keys, causes lockouts | Classify, verify owner, preserve recovery paths |
| Leaving old TOTP seed active after device swap | Old copy still generates OTPs | Issue new seed and revoke old seed |
| Thinking deleting passkey on one device deletes all synced copies | Credential may remain on other devices | Revoke at RP, inspect sync account |
| Revoking MFA while ignoring cookies and refresh tokens | Prior sessions still retain access | Manage session/token lifecycles separately |
| Allowing new credential addition without reauthentication | Session hijacker can persist access | Step-up and enrollment protection |
| Using easily found personal info for recovery | Impersonator can re-issue factors | Sufficiently assured recovery flow and auditing |
| Cleaning all unused credentials without disabling org access | Other paths still grant access | Block at authorization source and verify offboarding |

## 16. Scenario Exercises

**Question 1.** An account has two FIDO2 keys: a daily primary key and a backup key kept in a safe, unused for one year. Should the backup key be auto-revoked?

**Suggested answer:** Do not rely solely on `last_used`. Confirm backup role, owner, usability, and policy before deciding. Infrequent use may be intentional.

**Question 2.** A user deletes the TOTP app on an old phone and installs it on a new phone using the same seed. Is the service guaranteed to have revoked the old phone?

**Suggested answer:** No. The seed could have been copied or remain in backups. To cut off the old seed, revoke the record at the verifier and enroll a new seed.

**Question 3.** An admin removes a lost phone's name from the dashboard. Later an outsider still signs in with a previously issued cookie. Is this an MFA algorithm bug?

**Suggested answer:** Not necessarily. This is a session/token management and revocation-scope issue; deleting a device name does not automatically invalidate cookies.

**Question 4.** A synced passkey works on two machines. The user removes the passkey from the first machine. Is the RP guaranteed to stop accepting it from the second machine?

**Suggested answer:** No. Check the sync mechanism and revoke the credential at the RP. Deleting one local copy does not invalidate all copies.

**Question 5.** One security key is used across three websites. Website A revokes its corresponding credential. Do Websites B and C automatically revoke theirs too?

**Suggested answer:** No. Each RP manages its own credentials; if the key is lost, affected enrollments must be handled at each service.

**Question 6.** An admin notices a new MFA enrollment appearing even though the user never performed it. Should they just relabel it "untrusted" or do more?

**Suggested answer:** This signals potential account takeover. Revoke the unauthorized record and evaluate sessions/tokens, recovery methods, other changes, and access sources per incident response.

**Question 7.** A user changes phone numbers, yet the old number remains an account recovery method. What risk exists?

**Suggested answer:** The old number may be recycled or hijacked, allowing recovery code interception. Update and verify the new channel, and revoke the old channel.

**Question 8.** An employee leaves; the IdP account is disabled yet one app still allows previously issued access tokens. Is offboarding complete?

**Suggested answer:** No, if policy requires immediate termination of access. Check session/token revocation/validity at apps/APIs, not just blocking new IdP sign-ins.

**Question 9.** A WebAuthn enrollment is `Pending`, and the user has not proven possession of the key. Does it count as a valid backup factor?

**Suggested answer:** No. Only verified and activated records can be used per policy.

**Question 10.** Operations cleans up old factors and accidentally deletes the final authenticator, forcing the user onto a weak recovery workflow. What needs improvement?

**Suggested answer:** Before revoking, verify remaining active factors, classify backup methods, and ensure recovery is sufficiently strong; warn, verify, and offer replacement enrollment paths.

## 17. Factor Lifecycle Management Checklist

| Item | Pass Criterion |
| --- | --- |
| **Inventory** | Accurately identifies account, credential, RP, factor type, status, and owner |
| **Enrollment** | Activated only after verification, step-up when needed, non-reusable challenges |
| **Sensitive data** | No seeds, enrollment QRs, recovery codes, private keys, or tokens in logs/tickets |
| **Stale enrollment review** | Relies on multiple signals, not just `last_used`; distinguishes backup keys |
| **Device replacement** | New credential verified; old credential revoked with right scope |
| **Lost/stolen device** | Reviews factors, sessions/tokens, synced devices, and related privileges |
| **Revocation** | Evidence that verifier rejects revoked credentials |
| **Synced passkeys** | Does not confuse removing one machine with RP-side credential revocation |
| **TOTP/HOTP** | On suspected seed leak, generates new seed rather than merely swapping devices or syncing counters |
| **Offboarding** | Terminates entitlements, new logins, sessions/APIs, and handles devices per scope |
| **Emergency** | Preserves approved backup paths rather than auto-deleting merely for low usage |
| **Auditing** | Captures actor, reason, time, action, and verification result without storing raw secrets |

## 18. Takeaways

1. **Devices, authenticators, credentials, and sessions are distinct objects.** Revoking one does not guarantee the others become invalid.
2. **New credentials carry value only after full enrollment and verification.** Adding factors is sensitive and must be protected against session hijackers.
3. **Revocation must take effect at the verifier/RP.** Deleting a UI row or phone app is not proof of revocation.
4. **Cleaning up unused enrollments requires risk classification.** Rarely used backup keys can be vital; never auto-delete using one rigid time threshold.
5. **Synced passkeys and OTP seeds can exist in multiple places.** Upon losing control, revoke credentials at the service and review the ecosystem holding secrets/keys.
6. **Revoking factors and revoking sessions/tokens are separate tasks.** Old sign-ins can outlive deleted factors.
7. **Device migration and offboarding need post-checks.** Legitimate users retain access; unauthorized users cannot use out-of-scope sessions, tokens, or credentials.
8. **Minimal yet traceable auditing**, without copying authentication secrets into logs to prove deletion.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, binding and revocation, recovery, and session management.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor changes, enrollment, and backup options.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication and managing credential changes.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): distinguishing authentication from session lifecycles.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys and device/sync mechanisms.
- [W3C — WebAuthn](https://www.w3.org/TR/webauthn-3/): credentials, RP ID, verification, and credential backup flags.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): choosing MFA methods and protecting accounts.

Review intervals, revocation scopes, and audit retention periods must be set according to **risk, compliance requirements, and actual authentication system capabilities**; no single "delete every device after N days" rule fits all accounts.
