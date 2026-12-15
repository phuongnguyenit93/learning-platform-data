# Adding, Replacing, and Removing Factors with Appropriate Authentication Requirements

## 1. Why Is Changing Authentication Factors a Sensitive Operation?

An account with Multi-Factor Authentication (**MFA**) enabled is typically protected by a password combined with an OTP app, security key, or passkey with local user verification. However, if a system allows anyone holding an old signed-in session to **add a new key, change the code-receiving phone number, or remove an old factor**, the strong protection on the sign-in screen can be bypassed right inside **the factor management workflow**.

For example: an unauthorized person learns the account owner's password yet lacks their security key. They find the "I lost my key" feature, then use a compromised recovery email to **delete the old key and enroll their own key**. Subsequent logins may have completely valid cryptographic signatures—yet the credential is bound to the account for **the wrong subject**. This is an **authenticator lifecycle** flaw, not a signature algorithm flaw.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter in module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. The content applies to **general** authentication security, independent of programming languages, frameworks, or identity providers.

After this lesson, you will be able to:

1. Distinguish **initial enrollment**, **adding an authenticator**, **replacement**, **removal/revocation**, and **account recovery**.
2. Determine when **reauthentication** or **step-up** is needed prior to factor changes.
3. Design a workflow binding a new authenticator to **the right account**, verifying proof of control, and preventing unauthorized enrollment.
4. Keep accounts working when users change devices without creating a path weaker than primary MFA.
5. Handle losing one or **all** authenticators via a dedicated, controlled recovery workflow.
6. Manage sessions, tokens, notifications, auditing, and concurrency requirements when removing/replacing factors.
7. Evaluate flows using attack scenarios, policy matrices, and defensive testing.

> **Guiding principle:** Authority to **add, replace, or remove** a method used for future authentication must be protected commensurate with the access level that method will unlock. Weak factor-management paths must never nullify a strong login MFA policy.

## 2. Using Accurate Terminology: Factor vs. Authenticator

| Term | Meaning | Example |
| --- | --- | --- |
| **Authentication factor** | Evidence category: knowledge, possession, or biometric | Password belongs to knowledge; enrolled FIDO key belongs to possession/control |
| **Authenticator** | Mechanism generating evidence for the verifier | Security key, enrolled TOTP app, passkey |
| **Credential** | Information enabling the verifier to identify and validate an authenticator | Public key + credential ID, bound OTP seed |
| **Binding / enrollment** | Associating an authenticator or credential with the right account | Storing the new key's public key on the account after verification |
| **Reauthentication** | Re-verifying the user prior to a protected operation | Requiring the security key while changing factors |
| **Step-up** | Elevating authentication evidence to meet a higher assurance level | Moving from a single-factor session to meeting MFA requirements |
| **Revocation** | Terminating permission to use a credential/authenticator | Marking a lost key as revoked |
| **Account recovery** | Restoring access when routine methods are no longer usable | Recovery codes, controlled support workflow |

**Counting devices is not counting factors.** Two enrolled FIDO keys can be **two backup authenticators**, yet owning two keys does not create a third factor category. Similarly, two copies of the same TOTP seed **are not two secret-independent authenticators** merely because codes appear on two phones. Conversely, one cryptographic authenticator requiring a local PIN/biometric can supply multi-factor evidence when the protocol and verifier check properly.

### 2.1. Lifecycle Operations to Distinguish

| Operation | Account Still Has Valid Method? | State After Operation | Primary Risk |
| --- | --- | --- | --- |
| **Initial factor enrollment** | Possibly not yet | Initial authenticator bound | Binding wrong credential at account creation |
| **Adding a backup factor** | Usually yes | Set of accepted authenticators grows | Adding an unauthorized person's key |
| **Replacement** | With or without the old one | New key active; old revoked as planned | Transferring authentication authority to wrong owner |
| **Removing one factor** | Other suitable methods remain | Set of authenticators shrinks | Lowering assurance or locking out the account |
| **Removing the final factor** | Risks leaving none | May lose MFA protection completely | Creating a single-factor sign-in path |
| **Recovering when all lost** | No usable authenticator left | Access re-established via special workflow | Social engineering, hijacking recovery channel, MFA bypass |

**Resetting a password does not equal resetting MFA**, and **signing out a device does not equal revoking a credential**. Each operation affects a different type of state and needs explicit rules.

## 3. Security Invariant: Changing Methods Must Not Lower Protection

For any account, ask: *If a stranger gains permission to perform this operation, what will they be able to sign into or change in the future?* Permission to create or remove authenticators often equals permission to reset **the long-term access barrier**.

Required invariants:

1. **Authorized subject only:** only the legitimate user or authorized personnel/workflows may alter factors.
2. **Sufficiently strong evidence:** before changing, the verifier requires reauthentication or recovery proof commensurate with risk and target assurance level.
3. **Fresh evidence:** a session created days ago, even if unexpired, is not inherently enough to delete all MFA.
4. **Right account and purpose:** challenge, request, new authenticator, and result must bind to the exact account and *add/replace/remove* operation.
5. **Verify new authenticator:** the system activates only after proving control of the new method.
6. **No policy downgrade:** after removing a factor, the account must still meet required factor types and mandatory methods, or transition to a controlled recovery/lock state.
7. **Effective revocation:** a removed credential is no longer accepted by the verifier; related sessions/tokens are re-evaluated.
8. **Traceability:** record who, when, what evidence/assurance level, what operation, outcome, and approval source; never log secrets.

### 3.1. "Signed In" Does Not Equal "Authorized to Change Factors"

An unexpired session cookie only shows the service trusts **a previously created session**. The session may be stolen, long-lived, or authenticated only at a low level. Before changing factors, the service must check **actual assurance level**, recency of last authentication, account status, risk level, and operation permissions.

Client-side parameters such as `mfa_enabled=true`, `trusted_device=true`, or `reauth_ok=true` **are not evidence** unless the backend verifies the corresponding source and state.

### 3.2. Assurance Level and Recovery Evidence

**Authentication Assurance Level (AAL)** per NIST concerns confidence in the authentication process, not button click counts. When an account requires AAL2 or AAL3, adding/replacing methods must follow matching binding/recovery policies; **never assume** an email, SMS, or security question suffices to replace a strong security key.

This does not mean every action demands the exact same OTP form or that every user who loses a key is permanently locked out. **Recovery is a purpose-built workflow** with checks, risk limits, and matching assurance—not an exception to "skip MFA."

## 4. Lifecycle Model of an Authenticator

```mermaid
flowchart LR
    A["Not enrolled"] --> B["Verifying / PENDING"]
    B -->|Valid new proof and sufficient authority| C["Active / ACTIVE"]
    B -->|Expired or cancelled| X["Cancelled / EXPIRED"]
    C -->|Lost, replaced, removed| D["Revoked / REVOKED"]
    C -->|Risk review needed| H["Suspended / SUSPENDED"]
    H -->|Verified and permitted| C
    H -->|Revocation decided| D
    D -. "Re-enroll via new workflow" .-> B
```

This state set is a **reference model**; products need not use identical names. What matters is:

- **PENDING grants no sign-in rights** until the verifier validates the new credential and the operation commits.
- **ACTIVE** must maintain bindings to the right account, credential identifier, and applicable policies.
- **REVOKED** is a rejection state from its effective timestamp onward; not merely hiding a button in the UI.
- **SUSPENDED** can help during investigations, yet un-suspending must be protected.
- Re-enrolling a device after revocation must be **a fresh verified binding**, not an unconditional reactivation of the old record.

### 4.1. Lifecycle Data to Store

| Data | Purpose |
| --- | --- |
| `account_id`, `authenticator_id/credential_id` | Link to exact account and identify device/method |
| `method_type`, `assurance_properties` | Track method and ability to satisfy policy |
| `status` | PENDING, ACTIVE, REVOKED... |
| `created_at`, `activated_at`, `last_used_at`, `revoked_at` | Lifecycle investigation |
| `enrollment_request_id`, `policy_version` | Cross-check against request and policy at enrollment time |
| `verified_by` or assurance evidence reference | Record how the subject was verified without storing secrets |
| `revocation_reason` | Lost device, replacement, suspected compromise, legitimate request |

For **WebAuthn**, the service may store `credential_id`, public key, state, and required metadata; **never store private keys or raw fingerprint templates** merely to verify assertions. For TOTP, the seed is a high-value secret requiring proper storage/protection and zero exposure in logs or QR codes post-provisioning.

## 5. Initial Enrollment: Do Not Confuse Bootstrap with Adding a Factor

When an account **has no authenticator yet**, you cannot require verification via an "existing MFA key." Instead, a **trusted bootstrap workflow** aligned with how the account was provisioned is needed:

- **New personal account:** verify account creation/contact channel per policy and bind the first credential in the exact context.
- **Employee account:** use identity provisioning, invitations, or verification via the organization's identity management system.
- **Privileged account:** require stricter governance per policy, potentially requiring approval and phishing-resistant authenticators from the start.

**Proving control of a mailbox** is not legal identity proofing; distinguish **identity proofing**, **account enrollment**, and **authentication**. For accounts requiring high identity assurance, the initial workflow must have dedicated evidence and policy, not merely an email link.

### 5.1. Sound Bootstrap Steps

1. Confirm the account was created/authorized by an authoritative source.
2. Authorize who is permitted to set up the initial authenticator.
3. Create a **new enrollment request**, bound to the exact account, lifetime, and purpose.
4. Verify control of the authenticator being enrolled per that method's protocol.
5. Save the credential to the right account and **activate only after successful verification**.
6. Provide guidance on enrolling a **backup authenticator** or suitable recovery method.
7. Notify completion and write an audit log without secrets.

If an organization mandates MFA before using sensitive resources, a new account that **has not completed binding** must have restricted privileges or remain in an onboarding state—never granted access just because a password was set.

## 6. Adding an Authenticator While the User Still Holds an Existing Method

This is the ideal scenario: the user **can still prove account control** using an already-enrolled method. The flow should separate **verifying authority to change** from **verifying the new authenticator**.

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Service / Verifier
    participant OLD as Existing Authenticator
    participant NEW as New Authenticator
    U->>RP: Request to add new method
    RP->>RP: Check permissions, AAL, session, risk, policy
    RP->>OLD: Require reauthentication / step-up
    OLD-->>RP: Proof from enrolled method
    RP->>RP: Verify and create short-lived enrollment request
    RP->>NEW: Protected challenge or provisioning
    NEW-->>RP: Proof of control of new method
    RP->>RP: Verify binding, duplicates, expiry, policy
    RP->>RP: Commit new credential to exact account
    RP-->>U: Notify completion; prompt to test backup method
```

### 6.1. Step A — Reauthenticate to Earn Permission to Add

First determine:

- Is the account active and does the requester have authenticator management permissions?
- Has the current session met the **required assurance level** and sufficient recency?
- Is the method used for step-up still ACTIVE, unrevoked, and accepted by policy?
- Are there alerts for recent device loss, recovery changes, unfamiliar logins, or account restrictions?
- For sensitive accounts, is additional approval or a reasonable waiting period needed?

**Never use an OTP received on a newly unverified phone number to prove authority to modify the existing account.** Proof that "I hold the new number" only proves possession of **the new method**, not that the person is the authorized owner of the account.

### 6.2. Step B — Verify Control of the New Method

Depending on the method type:

- For FIDO2/WebAuthn: the authenticator creates a credential, and the RP validates the **registration response** against challenge, origin, RP ID, and policy.
- For TOTP: the app receives provisioning secret; the user enters a code generated from the seed to prove the new authenticator is configured and synchronized.
- For SMS/phone channels: send a code to the new number to confirm the communication channel, while evaluating SIM swap risk and channel eligibility policy.

Receiving a valid response **does not automatically allow activation** if Step A has not passed. Both **authority to add** and **control of the new method** must succeed.

### 6.3. Step C — Commit Binding and Notify

Only after successful verification does the system:

1. Consistently transition the credential from PENDING to ACTIVE.
2. Bind the exact account, method type, and assurance properties.
3. Prevent an already-used/expired request from **re-enrolling** or changing purpose.
4. Save an audit event and **notify** via a pre-existing trusted channel, not solely the new channel.
5. Give the user a way to recognize and revoke authenticators they did not enroll.

If concurrent requests occur, the backend must prevent invalid duplicate bindings or **exceeding factor count limits**, re-checking permissions at commit time rather than only when opening the page.

## 7. Specific Checkpoints for Each Method Type

| New Method | Mandatory Verification Before ACTIVE | Key Notes |
| --- | --- | --- |
| **FIDO2/WebAuthn key** | Registration response, challenge, origin/RP ID, credential public key, UP/UV per policy | Never accept client-declared public keys outside a trusted registration ceremony |
| **Platform passkey** | WebAuthn registration and appropriate UV/credential policy | Can be synced or device-bound; do not infer assurance from product name alone |
| **TOTP app** | Code generated from exact new seed within allowed time window | Protect QR/seed, avoid logging, prevent old seeds from auto-reactivating |
| **HOTP token** | Code proving token and counter are properly synchronized | Update counter safely, prevent replay |
| **SMS OTP** | Code sent to new number and verified before expiry | Phone numbers carry SIM swap and porting risks; unsuitable for all assurance levels |
| **Recovery codes** | Issued from authorized flow; delivery confirmed per policy | Codes must be random, single-use each; not treated as a daily login method |

### 7.1. For WebAuthn: Registration and Sign-In Are Two Different Actions

In **registration**, the authenticator creates a credential key and the RP stores the bound public key. In **authentication**, the RP validates an assertion signature from an already-enrolled credential.

Do not conclude from "a public key can verify a signature" that the account owner **authorized enrollment**. Any stranger can generate their own valid key pair. Security rests in the **binding workflow** linking the credential to the account and WebAuthn checks.

Attestation may be used if enterprise policy requires identifying device types; **not all services need attestation**, and attestation does not replace authenticating the person authorized to add the key.

### 7.2. For TOTP: Provisioning Seeds Are High-Value Secrets

TOTP relies on a shared secret between authenticator and verifier. When the user scans a QR code, the image contains setup/seed data and must be protected. The system should:

- Display provisioning only within a protected enrollment session.
- Never log seeds, QR codes, or live tokens.
- Set an expiration on enrollment requests and destroy unactivated seeds.
- Verify at least one valid code to confirm setup before marking ACTIVE.
- Enforce attempt limits, code consumption state, and replay protection.
- When replacing a seed, revoke the old seed as planned; **never keep both indefinitely for convenience**.

Two copies of the same seed on two phones still control **the same secret**. When independent backup is needed, enroll a separate backup method/credential where supported.

### 7.3. For SMS: Controlling a New Number Does Not Prove Control of the Old Account

An SMS code sent to a new number only shows the party can currently receive messages at that number, not that they own the account whose MFA is changing. Especially for critical accounts, never let **a newly added number** serve as the sole proof confirming the very action of adding that number.

SMS/PSTN carries risks of **SIM swap, number porting, interception, and social engineering**; NIST treats PSTN-based out-of-band methods as restricted options with specific conditions. Prioritize phishing-resistant authenticators for sensitive accounts whenever feasible.

## 8. Replacing While the Old Authenticator Still Works: Add First, Remove Later

If a user changes phones while **still possessing the old device**, the safest, least disruptive workflow is typically:

1. **Sign in/reauthenticate** with the still-trusted method.
2. **Add** the new authenticator via the full binding workflow.
3. **Test** that the new authenticator can validly authenticate for the account.
4. **Remove/revoke** the old authenticator through a protected action.
5. **Confirm** post-replacement that the account still meets MFA and recovery policies.
6. **Notify** of the change; check the state of active sessions and the old device's access rights.

```mermaid
flowchart TD
    A["Old authenticator is ACTIVE"] --> B["Sufficient reauthentication"]
    B --> C["Enroll new method PENDING"]
    C --> D{"New verified and meets policy?"}
    D -- No --> E["Cancel PENDING, keep old method"]
    D -- Yes --> F["Activate new method"]
    F --> G["Test authentication with new method"]
    G --> H{"Works and backup remains?"}
    H -- No --> I["Stop, investigate before deleting"]
    H -- Yes --> J["Revoke old method"]
    J --> K["Review sessions, notify, audit"]
```

**Why not remove first?** If the new method fails to work or is bound incorrectly, the user can lock themselves out, forcing recovery and increasing risk and support costs.

### 8.1. Overlap Window When Two Methods Are Simultaneously ACTIVE

During transition, two authenticators may be active together. This prevents disruption yet increases the number of credentials usable for sign-in. You should:

- Keep the transition period aligned with policy.
- Clearly display name/type, enrollment timestamp, and last used time so the user recognizes each one.
- Require appropriate reauthentication when deleting the old factor.
- Promptly revoke the old method once the new one is verified and confirmed by the user.
- Never leave "temporary" seeds or recovery methods active indefinitely.

**Important exception:** if the old method is **suspected of compromise**, do not keep it ACTIVE just to finish the "add first, remove later" sequence. Perform emergency suspension/revocation per runbook and transition to a secure recovery workflow.

## 9. When Losing One Factor or Losing All: Recovery Is Not Routine Enrollment

### 9.1. Losing One Device While Another Authenticator Remains

If the account has **two independent keys** enrolled or a suitable backup authenticator, the user can:

1. Authenticate using the remaining usable authenticator.
2. Report loss and **revoke** the old device's credential.
3. Add a replacement method, verifying before activation.
4. Review related sessions/devices and revoke suspicious sessions.
5. Receive notification and verify account protection.

Do not let the management UI merely **hide the lost key** while the verifier continues accepting assertions from that credential.

### 9.2. Losing All Enrolled Authenticators

When no method remains for reauthentication, the system cannot demand proof **that can no longer be presented**. It must switch to **pre-designed account recovery**, with clear risk and assurance levels:

- Pre-issued, sufficiently strong **recovery codes**, checked once, attempt-limited, and stored safely.
- **Recovery contact/method** pre-registered, verified, and protected beforehand per applicable policy.
- **Controlled support workflow** when no self-recovery proof remains: verify the requester per organizational standards, limit agent authority, log events, and require approval when needed.
- **Temporarily restrict sensitive functions** until a new credential is bound and verified, if policy/risk requires.

There is no "magic password" to bypass all factors. Automatically **disabling MFA when a user clicks "I lost my phone"** or relying solely on lookup-able personal info is a dangerous bypass.

### 9.3. What Stages Can a Recovery Workflow Include?

```text
User reports lost authenticator
          |
          v
Check account and suspected compromise status
          |
          v
Select approved recovery method
          |
          v
Verify recovery evidence + attempt limits / approval
          |
          v
Grant SHORT-LIVED recovery privilege, solely to re-enroll
          |
          v
Enroll and verify new credential
          |
          v
Revoke old credentials + evaluate session revocation
          |
          v
Notify, audit, restore privileges per policy
```

Specifically, a **recovery session** need not hold **full account permissions**. It can be restricted strictly to binding a new method; sensitive privileges unlock only after normal authentication is re-established.

### 9.4. Are Security Questions and Email Sufficient?

Questions like "Name of your first school?" or "Date of birth?" often have guessable or discoverable answers; they should not be treated as MFA or strong proof to replace a security key. Email can serve as a communication/recovery channel under policy, yet **does not inherently carry the same assurance** as a phishing-resistant authenticator—especially if the email itself was compromised or shares the same password.

When an organization targets high assurance, recovery must be specifically designed for that target; never assume "whoever opens the email is the account owner" in every situation.

## 10. Removing Factors: Reducing Risk Surface Without Locking Out Users

Removing a factor is as sensitive as adding one because it can **lower protection for future logins**. Before permitting removal, the verifier must:

1. Verify the subject and appropriate **reauthentication/step-up**.
2. Verify the credential to remove **genuinely belongs to the account** and check its current state.
3. Determine which methods remain after removal to satisfy **mandatory policy**.
4. If removing **the final factor**, block the routine action or transition to an approved special workflow; never let a sensitive account silently revert to single-factor.
5. Commit revocation in the **authoritative backend**; never merely delete a UI row.
6. Write an audit record and send notifications via a pre-existing channel.
7. Consider revoking pre-existing sessions/tokens, especially if the factor was compromised.

### 10.1. Avoiding Accidental Lockout

A policy stating "at least two authenticators must remain" can be a helpful operational measure, yet **does not equate to** "two factor types must exist" and should not be applied rigidly to every user. One multi-factor authenticator can provide two factor types in a single method; conversely, two TOTP apps sharing one seed are not two independent secrets.

Policy should specify:

- Required **authentication level** after changes.
- Feasible and secure **backup/recovery requirements**.
- Rules for **privileged accounts** or device-restricted zones.
- Support channels for users with accessibility needs or unable to use a particular authenticator type.

### 10.2. Removing in an App vs. Revoking at the Verifier

Deleting a passkey from one device **does not delete the public key at the RP**; if a synced copy exists on another device, that credential can still be used. To revoke **account login rights**, the RP must invalidate the corresponding credential ID on its side.

Conversely, deleting a credential from the RP's list **does not necessarily wipe the private key from every device**; what matters is that the RP **rejects future assertions** for the revoked credential.

For TOTP, deleting the app on one phone does not invalidate the seed at the verifier. Revocation must prevent any copied seed elsewhere from authenticating successfully.

## 11. Selecting Authentication Requirements by Operation and Risk

The following table is a **reference policy**; exact assurance levels and methods must be chosen by the organization based on account type, resources, and applicable standards.

| Scenario | Appropriate Pre-Change Evidence | Additional Actions |
| --- | --- | --- |
| Adding backup method while strong key remains | **Reauthentication** using enrolled authenticator, recent and policy-compliant | Verify new method, notify |
| Changing phones while old phone remains | Use old method and check modification authority | Add and test new before revoking old |
| Removing an unneeded method | Reauthenticate, check minimum post-removal policy | Audit, review sessions and backup methods |
| Removing **final factor** of MFA-required account | Disallow in routine flow if dropping below policy | Route to approved workflow/recovery |
| Lost one key while backup key remains | Authenticate with valid backup key | Revoke lost key, add new key |
| Lost all authenticators | Pre-defined **recovery**, commensurately protected | Scoped recovery privileges, test new, audit |
| Changing factor on admin account | Strong, recent method; policy may require additional approval | Independent alert, monitoring, and action limits |
| Suspected compromised credential/session | Do not trust an old session for reauthentication | Isolate, revoke sessions/factors, and verify subject |
| Changing SMS phone number | Verify account owner via **existing trusted method** | Also verify control of new number; check SIM swap |
| Employee leaves organization | Administrative authority verified per HR process | Revoke credentials/privileges/sessions; do not depend on personal devices |

### 11.1. AAL Is Not an "MFA Enabled" Toggle

NIST SP 800-63B-4 defines levels **AAL1, AAL2, AAL3** with requirements for evidence types, authenticators, and protocols. An account **having enrolled** MFA does not mean the current session **authenticated** at AAL2.

Factor-change decisions must evaluate **achieved assurance**, timestamp, and authentication method—not merely an `mfa_enabled` flag. With SSO, details like authentication time or method can be passed from IdP to RP if protocol and parties define it clearly; the RP must still **enforce** policy for sensitive operations.

### 11.2. Risk Signals Cannot Replace Authenticators

Familiar IP, browser fingerprint, "trusted device," usual location, or login time can assist **risk scoring**. They do not by themselves prove **possession** or **biometric** factors.

Deleting a security key from a "corporate IP" still requires appropriate authentication proof. In endpoint-compromise incidents, the controlled device itself can retain **enough familiar signals** to keep the risk score low.

## 12. Recovery Codes, Backup Methods, and Accessibility

A sound lifecycle strategy does not just defend against attacks—it also prevents **permanently locking out legitimate users**.

### 12.1. Where Do Recovery Codes Fit?

Recovery codes are typically **randomly generated, single-use** code sets issued while the user still has valid access. To protect them:

- Each code is accepted **only once**, even under concurrent requests.
- Enforce attempt limits, expiration/revocation status per policy.
- Store verification material safely; never log plaintext codes or include them in support screenshots.
- Allow regenerating/invalidating old sets after appropriate authentication.
- Notify when a code is used, especially if used to add a new authenticator.
- Recommend storing codes separately from primary devices and passwords.

A recovery code **does not become a possession factor** merely by being printed on paper. It is a **controlled recovery mechanism** with its own risk profile.

### 12.2. Better Backups Than "Keeping the Same Seed Everywhere"

Whenever possible, prepare an **independent backup authenticator** before an incident, such as another separately enrolled security key. However, design must account for cost, device support, users unable to use biometrics, offline capability, and device management environments.

Synced passkeys can reduce lockout risk when losing one device, yet **introduce a trust boundary with the sync ecosystem and its recovery process**. Never assume a synced passkey resides solely on non-exportable hardware, or that switching phones always requires the RP to register a new credential.

### 12.3. Accessibility Is a Security Requirement

Users may lose devices, lack smartphones, have motor impairments, or be unable to use a specific biometric. Provide **alternative authentication and recovery options that remain sufficiently secure**, rather than creating exceptions like "ask a few personal questions and disable MFA."

An overly difficult method can push users to store secrets unsafely or seek workarounds; usability and assurance must be designed together.

## 13. Session Boundaries, SSO, and Concurrent Requests

### 13.1. Changing Credentials May Require Handling Sessions Too

Related yet distinct lifecycle items:

- **Credential** allows generating authentication proof on future logins.
- **Session cookie/token** allows continuing previously granted access.
- **Refresh token** can issue new access tokens without immediately requiring re-login.
- **IdP session** and **RP application session** can have separate lifetimes/revocations.

When a security key is lost, **revoking the old credential** blocks new assertions yet **does not automatically terminate previous sessions**. Based on risk, organizations must revoke sessions, refresh tokens, or force reauthentication. With SSO, coordinate IdP/RP per supported mechanisms—never assume IdP logout instantly revokes every application session.

### 13.2. APIs and Mobile Must Not Bypass Policy

If the website requires step-up to delete an authenticator while the **mobile app API** allows deletion with just a session ID, policy has been bypassed. The backend must enforce identical assurance conditions across **all clients**: web, mobile, admin, partner, and authorized automated flows.

Machine-to-machine accounts need dedicated workload identities and permissions rather than mechanically applying interactive human MFA. Yet service accounts must never hold authority to alter human users' MFA without matching authorization and auditing.

### 13.3. Concurrency and TOCTOU During Add/Remove

Two requests may arrive near-simultaneously:

1. Request A adds a new key.
2. Request B deletes the last key.
3. Both read the count of ACTIVE methods before either updates.
4. If handled inconsistently, the account could end up with **no valid methods**, or a new key added after privileges were revoked.

A sound design checks **current state** and commits outcomes via **atomic/transactional** updates at the authoritative store. Post-commit, account policy must remain intact: no unauthorized duplicate credentials, no dropping below mandatory levels, and no activating expired requests.

```text
Receive factor-change request
    -> check account state + current reauthentication
    -> verify challenge/request unexpired and valid purpose
    -> conditionally lock/update account's credential set
    -> verify invariants on method counts/types and assurance level
    -> commit change
    -> post-commit: notify, audit, update sessions per policy
```

This is **architectural pseudocode**, not implementation syntax for a specific database. Never hold a database transaction open while waiting for the user to scan a QR, enter a PIN, receive an SMS, or call external services; use `PENDING` state and commit binding only after all conditions finish.

## 14. Threat Model and Defensive Controls

| Scenario | Where Is the Flaw? | Critical Controls |
| --- | --- | --- |
| Attacker with password adds their own FIDO key | Add flow lacks sufficiently strong proof | Reauthentication/step-up, binding protection |
| Attacker with old session cookie deletes MFA | Trusting signed-in session as full authority | Check age and assurance, backend enforcement |
| Hijacked recovery email replaces all factors | Recovery path weaker than primary login | Matching-assurance recovery, independent checks, audit |
| SIM swap then change code-receiving number | Treating SMS receipt as account control | Verify via existing method, assess PSTN risk |
| Helpdesk tricked into resetting key | Social engineering in support workflow | Separation of duties, requester verification, approval, audit |
| TOTP QR or seed leaked during setup | Provisioning secret exposure | Short display scope, no logging, destroy unactivated seeds |
| Key deleted in UI yet RP still accepts it | Frontend-only removal or stale cache | Verifier-side revocation, multi-instance testing |
| Passkey deleted locally yet synced copy remains | Confusing local deletion with credential revocation | RP revokes credential ID; educate on sync scope |
| Concurrent final removal and new addition | Race/TOCTOU | Verify invariants in transaction or conditional update |
| Account created then granted sensitive access before MFA finishes | Incomplete enrollment prerequisite | Onboarding state, block privileges before ACTIVE |
| Secondary API allows adding factor without step-up | Policy placed only on main UI | Centralized server-side policy across all flows |
| Employee leaves company yet retains app tokens | Deleting credential without reviewing sessions/rights | Centralized revocation, IdP/RP coordination, audit |

### 14.1. Defense Is Not Merely "Sending a Notification Email"

Change notifications are very useful for detection yet **are not a substitute for reauthentication**. A notification can be missed or land in an already-compromised mailbox. The system must **block unauthorized actions prior to commit**, then use notifications and logs to detect, respond, and recover.

### 14.2. When Are Waiting Periods and Approvals Useful?

For high-privilege accounts or risky situations, policy may enforce a **cooling-off period**, require additional approval, or temporarily restrict sensitive transactions after factor changes. However:

- Waiting periods cannot replace **verifying the authorized subject**.
- When a key is already compromised, emergency revocation must not be unreasonably delayed.
- Notifications/dispute resolution must have a sufficiently trusted channel.
- Operational continuity and accessibility impacts must be clearly assessed.

## 15. Factor Lifecycle Test Matrix

The following cases apply to **authorized lab/staging accounts**, dummy data, and test authenticators. Test device-loss, recovery, and permission-change scenarios only in authorized environments; never collect real OTPs or biometrics belonging to others.

| Code | Scenario | Expected Result |
| --- | --- | --- |
| **E1** | Authorized user adds new credential | Binding becomes ACTIVE only after credential verification and commit |
| **E2** | Password-only session when policy requires step-up to add | Rejected or prompts for appropriate method |
| **E3** | Valid session but authentication too stale | Prompts for reauthentication prior to sensitive operation |
| **E4** | WebAuthn registration with invalid challenge/origin | Public key not saved as ACTIVE |
| **E5** | TOTP seed without valid confirmation code | Kept PENDING/cancelled on expiry; unusable for login |
| **E6** | Verification OTP for new method from wrong account or wrong purpose | Not bound to active account |
| **E7** | Expired or reused enrollment request | No new binding created |
| **E8** | Two concurrent requests adding duplicate credential | No unauthorized duplicates; consistent state |
| **R1** | Replacing factor while old device remains | Can add/test new then revoke old without losing access |
| **R2** | Revoking lost device | Verifier rejects old credential for new logins |
| **R3** | User loses all authenticators | Protected recovery; no one-click automatic MFA disable |
| **R4** | Test recovery code already used | Rejected on second attempt |
| **D1** | Removing one authenticator while policy-compliant method remains | Removed only after reauthentication and exact account check |
| **D2** | Removing final authenticator when policy mandates MFA | Rejected in routine flow or routed to special workflow |
| **D3** | Near-simultaneous add and remove requests | Post-commit invariants remain intact |
| **D4** | Removed in UI yet assertion sent with revoked credential | Backend rejects |
| **S1** | Lost device with active session/refresh tokens | Revoke or re-evaluate sessions per risk policy |
| **S2** | Adding factor via API/mobile/SSO | Consistent backend assurance and authorization policy |
| **N1** | Factor addition/removal finishes | Audit and notification properly issued without leaking secrets |
| **N2** | Method change with severe risk alert | Additional controls/hold/deny per policy; no auto-approve |

**How to score PASS:** check **API/response output**, **actual ACTIVE credential set**, **challenge state**, **whether sessions remain usable**, **audit events**, and notifications. Seeing "Removed" in the UI is not proof the verifier truly rejects the key.

### 15.1. Test Evidence to Retain

- Policy version, test account, and permissions at test time.
- Authenticator type, masked credential identifier, before/after states.
- Reauthentication method and timestamp, verified assurance level.
- Enrollment request ID, challenge check result, and account binding.
- Post-change session/token state; whether exceptions/approvals occurred.
- Notification/audit outcomes and any state-concurrency errors.

**Never store** live OTPs, recovery codes, TOTP seeds, private keys, PINs, biometric templates, or session cookies in plaintext.

## 16. Operations, Monitoring, and Incident Response

### 16.1. Events Worth Monitoring

| Signal | Potential Risk | Response |
| --- | --- | --- |
| Repeated attempts to add authenticator after unfamiliar login | Possible password/session compromise | Step-up, rate limit, verify activity |
| Adding a new method then removing all old methods | Possible unauthorized account transfer | High-severity alert, inspect binding and account owner |
| Changing recovery email/phone then re-enrolling factors | Possible recovery abuse | Increase protection, review event sequence |
| Repeated or off-hours helpdesk MFA resets | Insider abuse or social engineering | Audit, verify approvals and legitimacy |
| Revoked credential still succeeds | Revocation/verifier sync failure | Isolate, revoke sessions, fix consistency |
| Many users locked out after phone-change flow | Flawed UX or sequence logic | Review add-first/remove-later flow and recovery |
| Spike in TOTP/passkey enrollment failures | Client bug, time skew, compatibility, or policy config | Investigate environment, guide users |

### 16.2. When Unauthorized Authenticator Enrollment Is Suspected

1. **Contain** the account, new credential, enrollment requests, and related sessions.
2. **Prevent further access** by suspending or revoking the suspicious credential; restrict other changes per policy.
3. **Verify the account owner** via a trusted method or approved recovery.
4. **Evaluate sessions/tokens** issued using the suspicious credential and revoke if necessary.
5. **Audit history** of factor changes, recovery changes, token issuance, and sensitive actions performed.
6. **Restore** a valid authenticator set; establish an appropriate backup method.
7. **Fix root cause:** missing reauthentication, weak helpdesk channel, API bypass, or race condition.
8. **Notify and monitor** per policy, without exposing details sufficient to spoof recovery.

**Changing the password alone is insufficient** if the unauthorized credential remains ACTIVE or previously issued sessions remain valid. Investigation must inspect **credential store, session store, and related privileges**.

## 17. Scenario Exercises

### Exercise 1 — Adding a Key via Stale Session

An application lets a user with a 30-day session cookie add a new passkey without reauthentication. Identify the dangerous trust assumption and fix the flow in two steps: **verifying authority to add** and **verifying the new credential**.

### Exercise 2 — Switching Phones While Old Device Works

A user has TOTP on an old phone and wants to use a new phone. Design the sequence of add/verify/test/revoke. Explain why the old seed should not be deleted before testing the new device, unless seed exposure is suspected.

### Exercise 3 — Losing All Authenticators

A user loses both security keys and has no recovery codes. Design a workflow helping them regain the account **without relying solely on date of birth or an email request**. Explain which privileges of the recovery session should be restricted.

### Exercise 4 — Removing the Final Factor

A privileged account mandates MFA yet receives a request to remove its sole key. State the unacceptable conditions, how to create a backup or transition to recovery, and which events must be logged.

### Exercise 5 — Synced Passkey

Someone deletes a passkey on phone A, yet the passkey remains on device B. The RP still allows login. Is this a revocation failure? Distinguish **local deletion**, **credential sync**, and **RP-side revocation**.

### Exercise 6 — SIM Swap and New Channel

Someone newly controlling a phone number asks to use an SMS code sent to that number to delete an old FIDO key. Explain why verifying the new number **does not prove authority to manage the existing account**.

### Exercise 7 — Race Condition in Factor Management

Two concurrent requests: one removes the last key, one adds a new key. Both read stale state and commit independently. Propose the invariants to preserve and how to verify them within a transaction/conditional update.

### Exercise 8 — SSO and Revocation

An employee account has its credential revoked at the IdP after device loss, yet an RP application still has an active session. Describe the coordination mechanisms and verification questions needed to avoid assuming "deleting key = signed out everywhere."

### Self-Assessment Questions

1. Why can changing an authenticator be as dangerous as signing in?
2. What are the two distinct conditions when **adding a new method**?
3. Why might a valid yet very old session be insufficient to delete a factor?
4. Distinguish **initial enrollment** from **adding an authenticator to an existing account**.
5. Why does receiving an SMS code at a new number not prove ownership of the old account?
6. When should a recovery workflow be used instead of normal reauthentication?
7. Why should old methods not be deleted before verifying the new one?
8. Does removing a passkey from one device revoke authentication rights at the RP?
9. In what scenario can all MFA be lost despite "still having a TOTP app"?
10. Why must post-commit state be verified when concurrent add/remove requests occur?
11. Does revoking a credential automatically terminate old sessions/refresh tokens?
12. Can a consumed recovery code be accepted a second time?

## 18. Suggested Answers and Evaluation Criteria

**Exercise 1:** A 30-day cookie can be stolen and does not prove recent authentication at the right level. Require reauthentication/step-up with an existing method before issuing the enrollment request, then verify WebAuthn registration/challenge and bind to the exact account.

**Exercise 2:** Reauthenticate with old TOTP -> issue new seed in protected flow -> enter code from new app to verify -> test sign-in -> revoke old seed -> notify/audit. If the old seed was exposed, prioritize revocation and recovery rather than keeping it active.

**Exercise 3:** This is **account recovery**, not routine enrollment. The organization must check per approved methods and risk level, potentially combining owner verification and support/approval workflows; the recovery session should only allow re-binding authenticators within a short window.

**Exercise 4:** Disallow routine operations that drop an admin account below policy. Require enrolling a replacement method or controlled recovery/exception; log reauthentication, approvals if applicable, removed credential, and session handling.

**Exercise 5:** Not necessarily a bug, because deleting on A does not revoke the credential at the RP and a synced copy may exist on B. If the goal is to **block sign-in with that credential**, revoke it at the RP.

**Exercise 6:** The SMS code proves receipt on **the new number**, not authority to replace factors on **the existing account**. Prior to replacing, verify the account holder via a trusted method or protected recovery.

**Exercise 7:** Ensure every ACTIVE credential is bound to the exact account and the remaining set satisfies policy; prevent two transactions from reading stale data and committing rule-breaking state. Use appropriate transactions/conditional updates and verify final state.

**Exercise 8:** IdP credentials and RP sessions are distinct objects. Evaluate revocation/logout mechanisms, session lifetimes, live tokens, step-up, and application permissions. Never assume deleting an authenticator revokes all existing rights.

**A passing response** must identify *the authorized subject, sufficiently strong evidence, old and new factor states, commit timing, session status, and recovery*. Saying merely "send an OTP and done" is insufficient to protect MFA method changes.

## 19. Conclusion

MFA lifecycle management is not merely letting users click **Add**, **Replace**, or **Remove** in settings. Every action alters **who can prove account access in the future**. Therefore, the system must separate **reauthenticating an authorized subject** from **proving control of the new method**, while protecting every revocation action with appropriate policy.

When the user still has an old method, the safe flow is typically **reauthenticate -> add and test new method -> revoke old method -> verify post-state**. When the user loses all factors, apply **purpose-built recovery** rather than downgrading MFA with a weak link or question. For lost or suspected-compromised devices, revoke the credential and **evaluate sessions/tokens as well**.

Three things to uphold throughout: **binding to the right person**, **no fallback paths weaker than policy**, and **truly effective revocation**. That is the foundation enabling MFA both to resist account takeover and to remain recoverable for legitimate users.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator management, binding, recovery, assurance levels.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): authenticator types, local activation, and verifier requirements.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL and corresponding authentication requirements.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): managing/changing MFA methods, recovery, and bypass prevention.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication and account management.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): secure recovery principles, code and channel controls.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session management, timeouts, rotation, and revocation.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): registering and verifying WebAuthn credentials.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys, credential protection, and multi-device experiences.
