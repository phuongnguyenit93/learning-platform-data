# Recovery on device loss — Secure passwordless account recovery

With **passwordless** methods such as passkeys, users do not need to enter a password to prove account control. Instead, a device or authenticator holds a private key and signs a challenge; the service verifies the signature against the registered public key. This can provide very strong phishing resistance, yet it creates an essential operational question: **how do users regain access when they lose their phone, computer, or security key?**

**Recovery on device loss** is the process of restoring account control and re-establishing authenticators after a device or credential becomes unavailable. The process must prove the requester has authority over the account at an appropriate level, revoke potentially compromised credentials/sessions, and audit the changes. If a recovery path only requires an easily compromised email address, it becomes a shortcut bypassing the phishing-resistant passwordless mechanism itself.

This lesson belongs to the **Passwordless** chapter in authentication fundamentals. We will distinguish device recovery from account recovery, design pre-incident backup options, handle specific device-loss scenarios, protect recovery tokens, revoke sessions, and test attack paths.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **syncable passkeys**, device-bound passkeys, security keys, and platform accounts used for syncing.
2. Distinguish **device/authenticator recovery**, **account recovery at the service (Relying Party)**, and **platform/IdP account recovery**.
3. Build pre-incident backup plans: multiple authenticators, recovery codes, trusted devices, and support workflows.
4. Design recovery flows around remaining evidence and risk level without silently downgrading assurance over a weak channel.
5. Protect recovery tokens and prevent replay, enumeration, brute force, phishing, and social engineering.
6. Revoke lost credentials, sessions, refresh tokens, and potentially exposed access.
7. Produce threat models, state diagrams, and test suites for losing one device or losing all authentication methods.

## 2. Why does passwordless still need recovery?

Passkeys typically rely on cryptographic key pairs: the authenticator protects the private key, and the service registers the public key. At sign-in, the service issues a fresh challenge; the authenticator signs the authentication data and the service verifies the signature, origin/RP ID, and related conditions. The private key never needs to be sent to the service.

This solves many password risks, especially typing secrets into spoofed websites. However, it does not eliminate scenarios such as:

- A user loses or has a phone containing passkeys stolen.
- A computer fails, is wiped, or has its OS reinstalled.
- A USB/NFC security key is misplaced.
- A user loses access to the platform account used to sync passkeys.
- A new device cannot restore synced passkeys.
- A user loses every registered authenticator.
- An attacker compromises a device or platform account and attempts to alter credentials.
- A support agent is persuaded to bypass verification rules.

**Passwordless does not mean recovery-less.** A secure system must design backup paths at credential enrollment time, and must evaluate backup paths under the same threat model as primary sign-in.

## 3. Distinguishing three recovery scopes

A user may rely on several systems to sign in. When a device is lost, identify which service can recover which layer.

| Scope | Responsible system | Example | What must the RP do? |
| --- | --- | --- | --- |
| **Authenticator/device recovery** | OS, passkey sync platform, security key vendor, or user | Recovering an Apple/Google/Microsoft account via vendor workflows to restore synced passkeys; using a backup security key | Accept only valid assertions for registered credentials; never assume the RP can recover private keys. |
| **Account recovery at the RP** | The service the user wants to access | LearnHub verifies the account owner, allows enrolling a new passkey, and revokes the old passkey | Design evidence standards, controls, alerts, audits, and revocation. |
| **Identity Provider/platform account recovery** | External IdP or platform account | User loses access to a university account or passkey sync account | Verify linking results via issuer/subject and policy; never assume IdP recovery restores all internal permissions automatically. |

### 3.1. Synced passkeys vs. device-bound passkeys

| Characteristic | Synced passkey | Device-bound passkey |
| --- | --- | --- |
| Where private key lives | Securely synced across the provider's ecosystem/platform | Bound to a specific authenticator or device by implementation |
| When a device is lost | Recoverable on another device if the user can recover the platform account and meets provider protections | Requires a backup authenticator or an RP recovery flow |
| Provider dependency | Depends on the platform's sync and recovery mechanisms | Less dependent on sync, yet still requires device/key lifecycle management |
| Risks to consider | Compromise of platform account or sync ecosystem; other synced devices may become entry points | Device/key loss; hard to recover without another credential |
| RP control | RP does not directly manage synced private key copies | RP also lacks private keys; manages only registered credentials/public keys |

RPs generally cannot observe every internal protection detail or recovery workflow of a sync platform. **Never claim a synced passkey is universally safer or less safe than a device-bound passkey**; evaluate vendor policies, account types, device protection, and recoverability.

In WebAuthn, backup eligibility/state flags can indicate properties related to standard credential backup/sync capability. They are neither complete proof that the user can recover their platform account nor a substitute for the RP's recovery policy.

### 3.2. One device may hold multiple factors yet remain a single point of failure

A user may unlock a passkey with a PIN or biometrics. That does not mean they have multiple backup devices. Losing their only device can render both the passkey and its local unlock unavailable.

Distinguish clearly among:

- **Factors within one authentication:** how the authenticator proves key control and verifies the user.
- **Independent enrolled authenticators:** how many paths remain when one device is lost.
- **Independent recovery channels:** how many recovery options exist when primary authenticators are gone.

A multi-factor passkey does not automatically create redundancy if it exists on only one device.

## 4. Preparing recovery before device loss

Good recovery starts while the user can still sign in normally. Never wait until a user loses their device to discover they have no backup method.

### 4.1. Enrolling multiple authenticators

Encourage users to maintain at least two independent authentication paths when risk and UX allow, for example:

- A passkey on a personal phone.
- A passkey on a computer or another protected device.
- A physical backup security key stored securely.
- An organization-approved backup method for high-assurance accounts.

Two passkeys on the same device or inside the same ecosystem are not necessarily two independent failure domains. If the platform account locks, multiple synced passkeys can become inaccessible together. Document **what happens if a device, provider, or recovery channel fails simultaneously**.

### 4.2. Recovery codes

Recovery codes are pre-generated backup codes stored securely by the user. A sound design should:

- Generate codes with a cryptographic RNG and high entropy.
- Bind them to the right account, purpose, and code-set version.
- Display them only once upon creation or regeneration; instruct offline storage or a secure password manager.
- Never store plaintext codes in the database; store an appropriate verifier/hash and compare securely on use.
- Allow each code to be used once, consuming it atomically upon confirmation.
- Enforce attempt limits, lifetimes, or rotation rules per policy.
- Alert the user when a code is used and enable generating a fresh set after sufficiently strong authentication.
- Avoid storing recovery codes on the same device or account they are meant to recover if doing so creates a shared failure point.

Recovery codes are sensitive credentials. Anyone holding a code may gain recovery capability, so protect them like a high-value authentication factor.

### 4.3. Configuring and verifying notification channels

Registering a contact email/phone helps deliver security alerts, yet **receiving email/SMS is not automatically sufficient as sole proof** to bypass phishing-resistant passkey policies. Verify channels, protect channel edits, and notify old addresses before sensitive changes take effect.

### 4.4. Documenting backup plans

Let users inspect enrolled authenticators with recognizable details: device label, type, date added, and last used time where appropriate. Avoid exposing unnecessary sensitive metadata. Provide clear instructions for reporting lost devices and regaining access.

Example pre-incident checklist:

- [ ] At least one secondary authenticator is enrolled.
- [ ] Recovery codes have been generated and saved independently.
- [ ] Notification email/phone is verified and protected.
- [ ] Users know how to report a lost device and view active credentials.
- [ ] Administrative accounts have dedicated recovery workflows and audits.
- [ ] Support staff know how to verify requests without asking for passwords, OTPs, or recovery codes in chat.

## 5. Classifying device-loss scenarios

Not every device-loss case is identical. Risk depends on whether the device was stolen or merely broken, whether screen lock is enabled, whether someone else can unlock it, and whether app sessions remain active.

| Scenario | Primary risk | Recommended handling |
| --- | --- | --- |
| Device broken, user still has another authenticator | Loss of one credential | Authenticate with remaining credential; enroll new device; remove old credential once confirmed unusable. |
| Device misplaced with screen lock, holder unknown | Potential credential/session abuse | Report loss, assess risk, revoke sessions and credential if needed; don't wait for proof of misuse. |
| Device stolen while unlocked or with active sessions | Immediate unauthorized access risk | Prioritize remote lock/wipe if available, revoke related sessions/tokens and credentials, notify, investigate. |
| Lost one security key while another passkey remains | Loss of one authenticator | Re-authenticate with remaining authenticator, enroll new key, revoke lost key. |
| Lost device, synced passkey still on another device | Access continues via remaining device | Evaluate sync platform account as well; revoke lost device and related sessions. |
| Lost access to passkey sync platform account | Cannot restore synced passkeys | Recover via platform vendor; RP still applies its own policy before accepting credential or session changes. |
| Lost all authenticators and recovery codes | No self-service enrolled proof remains | Use heightened recovery/identity proofing; never bypass MFA via plain email alone. |

**Key distinction:** "I no longer have my phone" does not reveal whether it was stolen, has an open session, or simply died. Intake flows must gather minimal risk-triage details without asking users to disclose authentication secrets.

## 6. Recovery workflow at the Relying Party

Suppose **StudyHub** uses passkeys. User An loses a registered phone. StudyHub must determine whether An still has another authenticator, a recovery code, a synced passkey, or needs assisted recovery.

### 6.1. Mandatory principles

1. **Identify the right account:** recovery requests must bind to an internal account ID resolved reliably.
2. **Evaluate remaining evidence:** prefer pre-enrolled backup authenticators; if absent, enforce risk-calibrated recovery policy.
3. **Time-bound transactions:** recovery requests, challenges, and tokens must be unpredictable, expiring, and replay-resistant.
4. **Never downgrade assurance silently:** if an account requires phishing-resistant authentication, an easily compromised email does not satisfy that bar.
5. **Controlled enrollment of new credentials:** require strong proof before adding a passkey; send change alerts.
6. **Targeted revocation:** remove lost credentials and risky sessions/tokens; avoid needlessly wiping safe backup credentials.
7. **Audit and notify:** log key events, alert registered channels, and monitor post-recovery activity.

### 6.2. Decision tree

~~~mermaid
flowchart TD
    A["User reports lost device"] --> B["Identify account and classify incident"]
    B --> C{"Another enrolled authenticator available?"}
    C -->|Yes| D["Authenticate with remaining authenticator"]
    D --> E["Enroll new device/passkey"]
    E --> F["Revoke at-risk credential and sessions"]
    C -->|No| G{"Valid recovery code available?"}
    G -->|Yes| H["Verify and atomically consume recovery code"]
    H --> E
    G -->|No| I{"Can restore synced passkey?"}
    I -->|Yes| J["Recover platform account via vendor workflow"]
    J --> K["Sign in again and evaluate RP policy"]
    K --> E
    I -->|No| L["Heightened / assisted recovery workflow"]
    L --> M["Verify appropriate evidence and wait period if needed"]
    M --> N["Allow re-enrollment per policy"]
    N --> F
~~~

This is a conceptual decision tree. Option ordering can vary by account type and remaining evidence. Administrative or financial accounts may require extra approvals, waiting periods, and two-person controls.

### 6.3. End-to-end flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant RP as StudyHub RP
    participant V as Authenticator / recovery verifier
    participant DB as Credential and session store
    participant N as Notification channel
    U->>RP: Report lost device, request recovery
    RP->>RP: Identify account, rate-limit, create recovery transaction
    RP-->>U: Guide to permitted backup method
    U->>V: Provide remaining proof
    V-->>RP: Verification result
    RP->>RP: Check policy, freshness, transaction binding
    RP-->>U: Prompt to register new passkey
    U->>RP: Complete WebAuthn registration
    RP->>RP: Verify challenge, origin, RP ID, and attestation per policy
    RP->>DB: Store new public key/credential
    RP->>DB: Revoke lost credential and at-risk sessions
    RP->>N: Send recovery and credential change alerts
    RP-->>U: Complete or explain next steps
~~~

The RP does not receive the new passkey's private key. It verifies the WebAuthn registration response and stores the public key/credential ID along with necessary metadata.

## 7. Recovery options and assurance levels

No single recovery method suits every account. Evaluate **actual evidence**, takeover likelihood, and the impact of falsely accepting an impostor.

| Option | Strengths | Limits/risks | When to use |
| --- | --- | --- | --- |
| Second enrolled authenticator | Pre-bound proof linked to the account; can preserve high assurance | Can be lost together or share a failure domain | First choice when a backup device/key remains available. |
| Synced passkey on another device | Fast recovery if ecosystem access remains | Depends on platform account recovery and synced devices | User has another trusted device and secure platform account. |
| Single-use recovery code | Needs no old device; issued beforehand | Can be screenshotted, stored on the same device, or phished | Backup option when protected and stored independently. |
| Backup security key | Independent physical hardware; phishing-resistant | Can be misplaced; requires prior enrollment and safekeeping | Critical accounts or high-assurance users. |
| Recovery via IdP/platform account | Provider may offer verification workflows and backup devices | RP does not control the full workflow; IdP recovery doesn't prove in-app rights | Synced passkeys or federated identities. |
| Manual support / identity proofing | Handles loss of all credentials | Vulnerable to social engineering, forged documents, or collusion; slow | When no self-service proof remains and controlled processes exist. |
| Standalone email/SMS link | Accessible and familiar | Mailboxes/SIMs can be hijacked; not equivalent to phishing-resistant passkeys | Low-risk tasks if threat model and policy permit; never a shortcut for high-assurance accounts. |

### 7.1. Recovery cannot be artificially stronger than its weakest link

A recovery code may be designed as a high-entropy, single-use random secret. Yet if stored in a screenshot on the very phone that was lost, it is no longer independent. Likewise, an email account may be protected by a passkey, yet if resetting that email only takes weak SMS, the entire chain stays weak.

Evaluate the **real end-to-end recovery path**:

- Who can access the recovery channel?
- How was that channel enrolled and verified?
- Can tokens/codes be stolen or replayed?
- Does the user get notified when recovery starts and finishes?
- Post-recovery, can an attacker add extra factors or lock out the owner?
- Does the account's assurance drop permanently or only temporarily?

### 7.2. Waiting periods and post-recovery restrictions

For high-risk accounts, apply a waiting period after losing all authenticators or using manual support. During that window, restrict high-impact actions such as transferring funds, adding admins, changing recovery contacts, or exporting data. Notify prior channels and provide a way to dispute unauthorized changes.

Waiting periods do not replace identity proof. They only create a window to detect and block sensitive changes before they take effect. Controlled exception policies should exist for emergencies.

## 8. Recovery codes and tokens: detailed design

A recovery flow typically involves two types of artifacts:

- **Long-lived recovery codes:** generated in advance and retained by the user for authenticator loss.
- **Short-lived recovery transactions/tokens:** server-created when starting a recovery flow, bound to account, purpose, expiry, and state.

Do not confuse recovery codes with session cookies or access tokens. Each has its own purpose, audience, lifetime, and revocation rules.

### 8.1. Generating and storing recovery codes

Conceptual server-side structure:

~~~text
RecoveryCodeRecord:
  account_id
  code_verifier
  code_set_version
  created_at
  consumed_at
  revoked_at
~~~

- Use a CSPRNG for high-entropy codes; never use sequential numbers, birth dates, or short guessable strings.
- Store salted verifiers/hashes with an appropriate algorithm; if codes have low entropy, a KDF raises guessing cost but **never replaces proper entropy and rate limiting**.
- Display codes once; offer no "view old codes" feature.
- When generating a new set, invalidate the old set per policy and write an audit log.
- Consume codes atomically so two concurrent requests cannot spend the same code.
- Rate-limit attempts across account, transaction, and source signals; avoid permanent lockouts easily abused by attackers.

### 8.2. Recovery transactions

Every recovery attempt should have its own transaction:

~~~text
RecoveryTransaction:
  transaction_id
  account_id
  initiated_at
  expires_at
  requested_action
  proof_type
  proof_verified_at
  source_session_or_channel
  status: pending | verified | completed | rejected | expired
  attempt_counter
  consumed_at
~~~

These fields represent a logical model, not a mandatory schema. Transactions must live server-side, bound to the account and purpose. Never trust client-supplied account IDs or status fields.

### 8.3. Recovery code redemption flow

~~~text
POST /recovery/start
  identify account without revealing whether it exists
  apply rate limits
  create short-lived recovery transaction
  return generic instructions

POST /recovery/verify
  load transaction from trusted server-side state
  assert transaction is pending and not expired
  verify recovery code for the same account
  atomically consume the code
  mark proof as verified
  allow only the permitted recovery operation

POST /recovery/register-passkey
  require verified recovery transaction
  create fresh WebAuthn challenge bound to account and transaction
  verify registration response, origin, RP ID and challenge
  store new public key/credential ID
  apply lost-credential and session revocation policy
  complete transaction exactly once
  notify registered channels
~~~

Once a recovery code is redeemed, never allow it to mint unlimited sessions or run arbitrary admin tasks. Scope permitted actions clearly: restore authenticators, swap credentials, or re-issue a session. High-assurance accounts may need additional checks or post-recovery restrictions.

## 9. Revoking lost devices and credentials

When a user loses a device, two separate problems arise:

1. **Stop old credentials from signing in:** the RP marks the lost credential ID revoked/disabled and rejects future assertions from it.
2. **Stop already-issued sessions from accessing data:** revoke sessions, refresh tokens, and related grants per policy.

Deleting a credential at the RP does not erase the private key from the lost device. It instructs the RP to reject that credential on future logins. If the device is found later, the user may need to re-enroll after strong verification.

### 9.1. Pinpointing the exact credential to revoke

An account may hold multiple passkeys. When a user reports losing a phone, identify the right credential via stored metadata: credential ID, user-given device name, time added, and usage history. Avoid accidentally revoking every passkey when safe backup devices remain.

If the lost credential cannot be isolated, evaluate risk, revoke the entire suspected scope, and guide re-enrollment.

### 9.2. Sessions and tokens

- Revoke sessions on at-risk devices.
- Invalidate related refresh tokens or token families; handle refresh token reuse if rotation is active.
- Account for still-valid self-contained access tokens: enforce suitable TTLs, introspection/revocation, or session-state checks per architecture.
- Clearing client-side cookies is necessary for devices in the user's hands, **but insufficient** to revoke sessions on a lost device.
- With SSO/federation, separate RP sessions from IdP sessions; coordinate logout/deprovisioning per protocol support and policy.
- Require re-authentication for sensitive post-recovery actions.

### 9.3. Notifications and investigation

Alert registered channels about: recovery initiation, new credentials added, old credentials revoked, sessions logged out, and temporary restrictions applied. Provide a reporting path if the user did not initiate the event.

Audit logs should capture internal account ID, masked/hashed credential ID per policy, timestamp, event type, outcome, transaction ID, and necessary source context. Never log private keys, plaintext recovery codes, tokens, OTPs, or biometric data.

## 10. Defending recovery workflows against attacks

| Attack | How it happens | Defense |
| --- | --- | --- |
| **Account enumeration** | Attacker probes whether emails/accounts exist via recovery responses | Generic messages, rate limits, avoid exploitable timing differences. |
| **Recovery code brute force** | Guessing many codes against an account | High entropy, rate limits, proper KDF/verifiers, alerts, and single-use consumption. |
| **Phishing recovery** | Spoofed site captures recovery codes or tricks user into approving reset | Warn against sharing codes; bind transactions; state purpose clearly; use secure channels. |
| **SIM swap/email takeover** | Attacker seizes contact channel and requests reset | Never treat SMS/email alone as sufficient for high-assurance accounts; protect channel changes. |
| **Help desk social engineering** | Impersonating staff/users to get MFA removed | Independent verification, two-person approval for privileged actions, audits, and training. |
| **Replay** | Reusing codes, links, or completed transactions | TTL, nonce, single-use state, atomic consumption, and account/action binding. |
| **Session fixation/hijack** | Reusing old or attacker-controlled sessions post-recovery | Issue fresh sessions, rotate session IDs, revoke suspect sessions, protect cookies. |
| **Credential substitution** | Using account A's recovery transaction to enroll a credential on account B | Bind transaction, challenge, and account ID server-side; verify subject at every step. |
| **Recovery downgrade** | Bypassing passkeys/MFA via a weak backup path | Enforce assurance policy on recovery too; restrict post-recovery actions if proof is weaker. |
| **Race condition** | Two concurrent requests spend the same code or swap credentials | Transactions/locks/CAS; only one request may complete. |
| **Denial of service** | Flooding recovery requests or locking out victim accounts | Multi-dimensional rate limits, generic responses, avoid abusable hard lockouts. |
| **Lost-device abuse** | Attacker reports a device lost to force revocation of the owner's credential | Verify requester before state changes; alerts and dispute workflows. |

**Do not turn a lost-device report into unconditional revocation.** Users can misreport or attackers can try to deny access to the real owner. Urgent revocation is still essential when risk is high, yet it requires verification, alerts, and safe recovery mechanisms.

## 11. Account recovery when no authenticators remain

This is the hardest scenario: the user lost every passkey, security key, and recovery code. The system has no pre-enrolled self-service proof left. A **heightened recovery** workflow commensurate with account value is required.

### 11.1. Alternative evidence

Depending on the product, you may use:

- Valid initial identity proofing records plus structured re-verification.
- Previously verified backup devices or channels.
- Organizational verification (e.g., school or enterprise administrators) with proper permissions, evidence, and audits.
- Manual review by authorized staff drawing on multiple independent sources with anti-collusion controls.
- Waiting periods and alerts to prior channels so the owner can contest unauthorized requests.

Never rely on security questions, public social-media details, or a single help desk phone call as sole proof for high-risk accounts. Identity documents also require verification workflows, data protection, and forgery checks; they are not infallible proof.

### 11.2. Separating intake support from approval authority

For administrative accounts, the agent taking a request should not be able to both verify and complete privileged recovery unilaterally. Require a second approver, recording rationale, evidence, timestamps, and outcome. Separation of duties reduces the risk of social engineering or insider collusion.

### 11.3. Post-recovery restrictions

If recovery carries lower assurance than normal sign-in, do not immediately unlock all sensitive privileges. You can:

- Allow re-enrolling an authenticator while temporarily blocking financial or admin privilege changes.
- Revoke old sessions/tokens and require fresh login.
- Notify prior channels and apply a delay for especially sensitive edits.
- Require stronger verification before high-consequence actions.
- Audit existing credentials and IdP links.

Restrictions must be clearly communicated, time-bounded, and appealable; never leave accounts permanently stranded in recovery lockdown.

## 12. Integrating IdPs and platform accounts

In federated sign-in, users may lose IdP access rather than losing a device directly. The RP must distinguish:

- **Passkey recovery at the IdP:** handled by the identity provider.
- **Identity link recovery at the RP:** matching the exact bound `issuer + subject`.
- **In-app permission recovery:** verifying internal account, roles, lock state, and RP policy.
- **Session recovery:** revoking or re-issuing RP sessions based on verified evidence.

Never automatically merge a new account with an old account solely because emails match. If an IdP changes `subject` or `issuer`, require a clear migration/linking workflow. Even when the IdP recovers an account, the RP must decide whether to trust that recovery for sensitive actions or require extra step-up.

## 13. Practice exercise: designing recovery for StudyHub

**Context:** StudyHub supports passkeys on phones and computers; some users hold backup security keys; users can generate recovery codes. Instructors manage grades, and administrators grant permissions. Accounts link to CampusID for certain user groups.

### 13.1. Scenario policy design

| Scenario | Remaining evidence | Required decision |
| --- | --- | --- |
| Lost phone, passkey still on laptop | Enrolled authenticator | Re-authenticate, add new passkey, revoke phone credential and risky sessions. |
| Lost primary security key, backup key available | Independent authenticator | Use backup key, enroll new key, revoke lost key. |
| Lost phone, synced passkey on tablet | Ecosystem-recoverable passkey | Verify device/platform account, assess risk, handle lost device. |
| Lost all devices, recovery code available | Pre-generated backup code | Verify and consume single-use code, enroll new passkey, notify, revoke old credentials. |
| Lost all devices and recovery codes | No backup authenticators remain | Heightened recovery, identity proofing or org verification, cooldown, and post-recovery restrictions. |
| Stolen device with active admin session | Session and credential exposure risk | Emergency session/token revocation, lock credentials, audit activity, controlled recovery. |
| Lost access to passkey sync platform account | RP credential not necessarily lost, yet unusable | Recover at platform vendor; RP re-checks subject, policy, and sessions. |

### 13.2. Acceptance test suite

| Test case | Expected outcome |
| --- | --- |
| Valid backup authenticator used | Recovery succeeds per policy and enrolls new credential. |
| Wrong or already-used recovery code | Rejected; no credential changes or fresh sessions. |
| Reusing a completed recovery transaction | Rejected due to single-use state. |
| Using account A's transaction to enroll on account B | Rejected. |
| Two concurrent requests spending the same recovery code | Only one succeeds. |
| Existing vs. non-existing email | Response reveals no account information. |
| User reports lost device without passing verification | Does not automatically revoke/swap credentials on unverified requests, except policy-defined emergency locks. |
| Lost credential replayed after revocation | RP rejects assertion. |
| Old session on lost device | Revoked or invalidated per policy; never just clear cookies on remaining device. |
| Revoked refresh token family | Cannot mint new access tokens. |
| New passkey registered with wrong challenge/origin/RP ID | WebAuthn registration rejected. |
| Standalone email recovery for admin account | Fails high-assurance policy; grants no admin rights. |
| IdP recovery where subject mismatches prior link | Does not auto-remap or sign into old account. |
| Successful recovery | Emits alert, audit event, and accurate credential/session state. |
| Outage or timeout mid-recovery | Transaction is not improperly consumed; user can resume or restart safely per state. |

### 13.3. Self-assessment questions

1. Why can a passkey be multi-factor yet still be a single point of failure if kept on only one device?
2. How do synced passkeys differ from device-bound passkeys regarding recovery?
3. Why cannot the RP restore a private key simply by sending an email?
4. What properties must recovery codes have to resist guessing and replay?
5. When should you revoke just the lost credential versus revoking all sessions?
6. Why are email/SMS not automatically sufficient for high-assurance account recovery?
7. Does recovery at an IdP automatically restore in-app RP permissions?
8. How do you prevent help desks from being social-engineered into stripping passkeys?
9. If two requests submit the same recovery code simultaneously, what must the backend guarantee?
10. After recovery, which actions should be restricted or require step-up?

**Completion criteria:** Learners can draw a recovery decision tree, specify accepted evidence per branch, identify credentials/sessions to revoke, describe notifications/audits, and demonstrate via test cases that recovery never becomes a shortcut for account takeover.

## 14. Operations and monitoring metrics

Monitor recovery to detect abuse without collecting excessive sensitive data.

Useful metrics:

- Lost-device reports by account type and authenticator type.
- Recovery success/failure rates by evidence method.
- Recovery code usage rates and remaining code counts where policy permits safe tracking.
- Counts of passkey/security-key additions/removals and recovery channel changes.
- Sessions/tokens revoked following lost-device reports.
- Time from loss report to credential lock or recovery completion.
- Dispute rates for erroneous or abused recoveries.
- Help-desk intervention events, dual approvals, and anomalies by agent/team.
- Share of users with backup authenticators and up-to-date recovery codes.

Logs should include internal account ID, transaction ID, credential type (never private keys), timestamp, outcome, and policy reason codes as needed. Never log plaintext recovery codes, tokens, OTPs, biometric data, ID documents, or support secrets.

When anomalous recovery is detected, pause sensitive edits, require re-authentication, revoke suspect sessions, and alert the user. Maintain a clear incident playbook so operations teams never bypass controls ad hoc.

## 15. Further reading

- **W3C Web Authentication (WebAuthn):** credentials, challenges, user verification, backup eligibility/state, and registration/authentication flows.
- **FIDO Alliance — Passkeys:** synced passkey models, devices, authenticators, and UX.
- **NIST SP 800-63B:** authenticator lifecycle, recovery, and assurance levels; check the current revision and applicability.
- **OWASP Forgot Password Cheat Sheet:** recovery tokens, attempt limits, alerts, and reset protections.
- **OWASP Authentication and Session Management Cheat Sheets:** credential management, sessions, revocation, and re-authentication.
- **OWASP ASVS:** translating recovery, session, and authentication requirements into verification criteria.

In production, evaluate platform vendors, passkey types, devices, account value, support processes, and legal requirements. A trustworthy passwordless system protects both **the strongest login path and the weakest recovery path**, helping users regain access without handing account takeover opportunities to attackers.
