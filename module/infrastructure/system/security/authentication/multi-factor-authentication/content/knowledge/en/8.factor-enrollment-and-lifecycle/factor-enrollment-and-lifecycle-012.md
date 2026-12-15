# Switching OTP Apps, Changing Phone Numbers, and Replacing Devices

> **Chapter:** Factor Enrollment and Lifecycle  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication (MFA), its factors, and how to preserve their trustworthiness throughout the account lifecycle. This is **general security knowledge**, unbound to any specific programming language or device ecosystem.

## 1. Scenario: Changing Phones Is Not Just Transferring Data

A user buys a new phone. They copy their TOTP authenticator app to the new phone and delete the app on the old phone. Another user switches mobile carriers and changes the phone number receiving SMS OTPs. Both assume "MFA has been migrated." However:

- In the TOTP case, **the same seed may still exist on both phones**, or remain stored in a backup/sync. Deleting the app icon does not automatically revoke a copied seed.
- In the SMS case, **the new number is a different delivery endpoint**. Proving the requester can read SMS at the new number does not prove they are authorized to replace the authenticator protecting the account.
- If the old phone is lost, the user no longer has a sufficiently strong authentication method to change factors themselves. This is **account recovery**, not a shortcut to "disable MFA and re-enroll."

Small UI actions—*Change authenticator*, *Change phone number*, *Replace device*—are actually **altering the account's chain of control**. If an attacker holding a leaked password or stolen session cookie is allowed to replace MFA themselves, the defense designed against account takeover gets dismantled from within its own management feature.

**Guiding principle throughout this lesson:**

> **Authenticate strongly enough before changing -> bind and verify the new method -> only then revoke the old method -> notify and record evidence.**  
> If the old method is lost or suspected compromised, go through a **dedicated, controlled recovery workflow**, never bypassing MFA by default.

### Learning Objectives

After this lesson, learners can:

1. Distinguish *transferring data/seed*, *binding a new authenticator*, *replacing a device*, and *account recovery*.
2. Explain how TOTP/HOTP binds to an account and the risk of lingering seeds after app migration.
3. Design safe OTP app migration sequences both **with** and **without** the old device.
4. Explain why changing SMS/voice OTP phone numbers constitutes changing an authenticator under NIST SP 800-63B-4.
5. Handle SIM swap, number porting, number recycling, lost phones, and synced passkeys.
6. Define controls needed for users, support teams, and authentication systems.
7. Write acceptance, audit, and incident response requirements without creating password-only bypasses.
8. Evaluate usability and backup options commensurate with required assurance levels.

## 2. Understanding "Authenticator" Properly in the MFA Lifecycle

An **authenticator** is a mechanism or secret bound to an account to prove control of a factor during authentication. Linking it is called **binding/enrollment**; stopping acceptance is called **revocation/unbinding**.

| Method | Object to Manage | Primary Risk When Moving Elsewhere |
|---|---|---|
| **TOTP in app** | Shared secret (*seed*), time/algorithm config, enrollment state | Seed copied; old phone can still generate codes |
| **HOTP on token/app** | Shared secret and synchronized counter | Copied seed / counter drift; old codes remain valid unexpectedly |
| **SMS/voice OTP** | Registered number and control of device/PSTN channel | SIM swap, porting, call forwarding, recycled numbers |
| **Push authentication** | Credential/key and app device bound to verifier | Old push token or device remains permitted to approve |
| **Passkey/WebAuthn** | Credential ID, public key at service, private key in authenticator | Misunderstanding difference between device-bound and synced credentials |
| **Standalone security key** | Credential tied to specific key and activation mechanism | Lost token; re-issuing without revoking old credential |
| **Recovery codes** | Single-use backup secrets, consumed state | Copied codes or using recovery to bypass binding workflows |

**Do not conflate phone numbers, devices, and authenticators.** One phone can hold multiple TOTP seeds, passkeys, and push apps; one phone number can move to another SIM/device; one passkey can sync across multiple devices. Each type carries distinct enrollment and revocation policies.

### 2.1. Lifecycle Diagram

~~~mermaid
flowchart LR
    A["Initial enrollment"] --> B["Bind and verify authenticator"]
    B --> C["Routine use"]
    C --> D{"Change occurs?"}
    D -->|"Switch app/device/number"| E["Sufficient authentication + risk check"]
    E --> F["Bind new method"]
    F --> G["Verify new login succeeds"]
    G --> H["Revoke old method"]
    H --> I["Notify + audit + review sessions"]
    I --> C
    D -->|"Lost or compromised"| R["Dedicated recovery / incident response"]
    R --> F
~~~

This diagram is a reference sequence. **Do not try to use the old device for confirmation once it has been stolen or compromised**; in that case, emergency recovery and revocation workflows may trigger before the user re-enrolls.

### 2.2. Differences Between Actions

- **Migration:** moving an active method to another app or device. May mean *copying the same secret* or *enrolling a new secret/credential*.
- **Replacement:** replacing a bound authenticator with another; requires proving authority to change and managing revocation timing.
- **Additional binding:** enrolling another independent authenticator as backup, without necessarily deleting the old one.
- **Account recovery:** recovering when the user no longer controls enough authenticators to meet the desired assurance level.
- **Compromise response:** handling suspected seed exposure, lost SIM, stolen key, or unauthorized binding; prioritizes protecting the account and investigating.

Changing phones **is not automatically recovery** if the user still holds another sufficiently strong authenticator to authenticate and bind the new device normally.

## 3. Migrating TOTP Apps: Three Paths with Different Risk Levels

TOTP (RFC 6238) computes short-lived codes from a **shared secret** and time. Authenticator apps can operate offline; the server holds information enabling code verification. Three common "app migration" styles exist:

| Migration Method | What Is Transferred? | Can Old Phone Still Generate Codes? | Security Conclusion |
|---|---|---|---|
| **Export/import or scanning app transfer code** | Usually **the same TOTP seed** | **Possibly yes** if copies persist | Not secret rotation; must manage all copies |
| **Restoring from OTP app cloud backup/sync** | Secrets or credentials in sync system | **Possibly**, depending on sync and revocation | Must assess sync account protection and recovery points |
| **Re-enrolling TOTP at each service** | **New seed** issued by each service via new binding | Old seed must be invalidated post-switch | True revocation possible once verifier stops accepting old seed |

**Crucial point:** the OTP app is not where a service decides a factor has been revoked. **Each service's verifier** knows which seed/credential is permitted for use.

### 3.1. Option A — Keeping the Same Seed via App Transfer

Some apps support OTP data export or protected sync. Users move data to the new phone, after which both new and old phones may display **the exact same TOTP codes** simultaneously.

Pros: avoids re-enrolling at every service; handy when upgrading devices while still controlling the old device.

Risks and conditions:

- Export files/QRs can contain **multiple long-term seeds**, not just one six-digit code.
- QR copies or screenshots can create an unknown third device.
- Copies in cloud backups or password vaults persist after uninstalling the phone app.
- If seed exposure is suspected, **never treat importing as safe recovery**; rotate/re-enroll at each service.
- Post-transfer, verify the new app generates valid codes, its clock is accurate, and all entries transferred completely.

**Never place export QRs or seeds into emails, tickets, chats, shared drives, or study screenshots.** Six-digit codes expire fast; provisioning/export QRs can generate future codes.

### 3.2. Option B — Re-Binding TOTP with a New Seed at the Service

When a service supports **replacing a TOTP authenticator**, the safer option regarding revocation is generating a new seed:

1. Navigate to the exact official address/app; reauthenticate with an enrolled method meeting policy.
2. Select replace or add authenticator; service checks authorization, risk, and auth recency.
3. Service generates a **random new seed**, delivered only through a protected workflow.
4. User scans the QR **on the new device**, checking account/service names.
5. Service requires entering a **verification code generated from the new seed** to prove provisioning succeeded.
6. Service records the new binding and sends an alert via an independent channel.
7. Once the new sign-in path is verified, the old seed/credential is **revoked at the verifier**.
8. Verify the old method is rejected; update device inventory and recovery codes if policy requires.

If a service allows only **one** TOTP authenticator, the UI may replace the old seed right when configuring the new seed. In that case, the system needs an **atomic state-transition workflow with error handling**: never leave the account missing both methods before the user verifies the new seed, nor leave the old seed active indefinitely.

**No OS-level "transfer all TOTP" button can remotely force every service to revoke old secrets.** Each service has its own binding model.

### 3.3. Option C — Switching to Another Authenticator Type

Users may wish to replace TOTP with passkeys, FIDO2 keys, or a phishing-resistant method. This is **enrolling a different factor**, not copying a TOTP seed.

For sensitive accounts, this can be an opportunity to upgrade protection against phishing relays. Still, ensure:

- The new method meets the resource's AAL and policy.
- Verify the verifier accepted the new credential and sign-in works.
- Revoke the old TOTP only without losing necessary recovery capability.
- Verify no weaker old login path remains with equivalent privileges against policy.

### 3.4. Short Checklist for Users Who Still Have the Old Phone

~~~text
[ ] Sign into the real service using a currently valid method.
[ ] Check OTP add or replace options supported by the service.
[ ] Install and secure the new device/app before acting.
[ ] Never screenshot/share QRs or seeds exported from the app.
[ ] Confirm codes on the new device validate via the verifier.
[ ] Verify the account has an appropriate backup authenticator.
[ ] Revoke old seeds/devices at each service as needed.
[ ] Test signing in with the new method and verify the old method is rejected.
[ ] Check change notifications and device inventory.
[ ] Only then securely wipe data from the old phone.
~~~

For **lost or stolen** devices, skip steps using the old phone; proceed to recovery/incident handling in Sections 7 and 8.

## 4. HOTP and Non-Time-Based OTP Apps

HOTP (RFC 4226) differs from TOTP via an **event counter**. If two copies of an HOTP app hold the same seed with diverging counters, each can drift ahead or behind the verifier, causing sync errors and widening acceptance windows.

Therefore, when migrating an HOTP authenticator:

- Never assume copying the seed suffices; **counter state** must also be managed.
- Use official resynchronization mechanisms with bounds and brute-force defenses.
- Where supported, **issuing a new authenticator with an independent secret** is more auditable than cloning tokens.
- The verifier must ensure accepted codes/counters cannot be reused and update state atomically.

**TOTP and HOTP differ in operational algorithms**, yet share one risk: secret copies on an old device can keep producing valid codes if the verifier still trusts that secret.

## 5. Changing SMS/Voice Phone Numbers Is a New Binding

A user may change numbers due to moving, switching carriers, losing a SIM, or adopting a work number. Under **NIST SP 800-63B-4**, setting or changing a **registered phone number** used for PSTN out-of-band authentication counts as **binding a new authenticator**, not merely updating a contact field.

**Receiving an OTP at the new number proves only that someone controls the new channel at that moment**; it does not prove they have authority to replace the factor protecting the account.

### 5.1. Number-Change Sequence When User Still Has a Valid Authenticator

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Service / CSP
    participant N as New Number
    participant O as Independent Notification Channel
    U->>S: Request to change OTP phone number
    S->>U: Require sufficient reauthentication
    U-->>S: Proof from bound authenticator
    S->>S: Check permissions + risk signals
    S->>N: Send verification code to new number
    N-->>U: Code via SMS/voice
    U->>S: Enter unexpired code
    S->>S: Verify + consume code, bind new number
    S->>O: Notify authenticator change
    S->>S: Revoke old number per policy
~~~

Governance steps to protect:

1. **Distinguish contact numbers from OTP numbers.** Users may update a notification number without automatically altering their authentication number if policy separates the two fields.
2. **Reauthenticate before changing** using a bound authenticator at the required level; never rely solely on an old session cookie.
3. **Run risk checks:** unfamiliar device, anomalous behavior, SIM swap, number porting, rapid number changes, session hijacking signs.
4. **Verify new endpoint:** send time-limited, attempt-limited, single-use codes.
5. **Notify via an independent channel** registered beforehand, not solely to the new number just entered by the requester.
6. **Manage state transition:** avoid accepting both old and new numbers indefinitely; verify final config and record audit.
7. **Apply extra controls** to high-risk transactions post-number-change per policy, such as hardware-key step-up or transaction re-evaluation.

Delaying certain sensitive actions after a number change can be an **internal risk management measure**, not a universal mandatory waiting period imposed by NIST across all services.

### 5.2. Easily Confused Scenarios

| Scenario | Nature of Change | How to Evaluate |
|---|---|---|
| **New phone keeping same SIM and number** | Receiving endpoint/device may change; number stays same | Check device ownership, binding state, and risk |
| **Carrier switch keeping same number** | Routing and carrier relationship change | Inspect *number porting* signals; never assume always safe |
| **Switching to a brand-new number** | **Binding a new OTP-receiving number** | Requires sufficient authentication and verifying new number |
| **eSIM transferred to another device** | Control of number may shift to new endpoint | Monitor SIM/device changes; assess account takeover |
| **Lost old number** | Registered SMS/voice method gone | Use another authenticator or recovery; never just OTP to new number |
| **Old number recycled by carrier** | Someone else can receive old account's codes | Revoke old binding and investigate unauthorized access risk |
| **PBX / VoIP forwarding numbers** | Multiple people/endpoints can answer calls | Assess suitability as a personal possession authenticator |

**SMS/voice over PSTN is a restricted authenticator** under NIST SP 800-63B-4; providers must meet applicable conditions and offer an alternative authenticator type. Before sending PSTN OOB, verifiers **should** evaluate SIM swap, device change, number porting, or anomalous behavior signals.

### 5.3. Why Not Use SMS Sent to the New Number to Confirm Changing Numbers?

If only a password and an OTP at **a new number entered by the requester** were required, anyone holding a leaked password could enter **their own number**, receive the code, and hijack the account. Proving the new number works is a **necessary yet insufficient step**.

If the user no longer holds an old authenticator, route to a **pre-designed account recovery workflow** with appropriate proof rather than substituting an OTP at an unfamiliar number.

## 6. Device Replacement: Same Phone, Multiple Different Key Types

Switching devices impacts each method differently:

| Authenticator on Old Device | Usually Needed on New Device | What to Do with Old Device |
|---|---|---|
| **TOTP app** | Transfer seed securely **or** enroll new secret per service | Delete copy after verifying; revoke old seed at verifier if rotated |
| **Push MFA** | Re-bind device/app and push credential with verifier | Unregister old device; verify old push token/registration is rejected |
| **SMS/voice** | Transfer SIM/eSIM/number, yet evaluate control risks | Deactivate old SIM when needed; monitor porting/SIM swap |
| **Synced passkey** | Recoverable via authorized passkey ecosystem | Manage trusted devices, revoke old device, check sessions |
| **Device-bound passkey** | Enroll new credential with service | Revoke old device's credential when no longer used |
| **Physical security key** | Use enrolled key on new device or enroll a new key | If key is lost/stolen, revoke related credentials |
| **Recovery codes** | Access previously supplied secure backup | Never store alongside all lost credentials |

### 6.1. Synced Passkeys Are Not Copying TOTP Seeds

Passkeys/WebAuthn use **public-key cryptography**; the service keeps the public key and credential ID while the authenticator or passkey ecosystem manages the private key. When passkeys sync, switching devices may not require creating a new credential at each service, depending on the provider's mechanism.

However, **cloud recovery is a separate trust boundary**. Evaluate the sync provider account, recovery steps, device list, and revocability. NIST SP 800-63B-4 permits **syncable authenticators at AAL2** under conditions, whereas AAL3 requires non-exportable keys per applicable clauses. Never treat "passkey works on new device" as proof the key is always hardware-bound.

### 6.2. Push Methods Often Depend on Device Enrollment

Do not assume signing into the same app account on a new phone automatically transfers push MFA bindings. Depending on architecture, the verifier may bind a device credential, cryptographic key, or separate enrollment. Check **the authenticator list bound at the service**, not merely installed app names.

An old device might still be permitted to **approve pushes** even though the user no longer holds it. When loss of control is suspected, revoke the old binding; merely turning off notifications on the device is insufficient.

## 7. When Losing a Phone or All Old Factors: Use Account Recovery

When users **no longer control the authenticators needed** to meet the desired AAL, **account recovery** is required. NIST SP 800-63B-4 separates recovery from normal authentication because evidence, workflows, and risks differ.

### 7.1. Recovery Is Not a "Skip MFA" Button

Recovery method categories recognized by NIST include:

- **Saved recovery codes:** pre-issued codes stored safely by the user beforehand.
- **Issued recovery codes:** codes issued under defined verification and delivery workflows.
- **Recovery contacts:** trusted contacts linked under a recovery workflow.
- **Repeated identity proofing:** re-performing applicable identity vetting when appropriate.
- Other bespoke methods acceptable to an organization **based on risk assessment and documentation**.

Never infer that **one email or one SMS code sent to a new number** always suffices to recover every account. Required combinations of recovery evidence **depend on AAL and proofing history** and must align with specific standard clauses and system policies.

### 7.2. Governable Recovery Workflow

~~~mermaid
flowchart TD
    A["User lacks sufficient-level authenticators"] --> B["Initiate recovery via official channel"]
    B --> C["Apply account / AAL recovery policy"]
    C --> D{"Valid evidence and risk check pass?"}
    D -->|No| E["Reject or escalate to supervised review"]
    D -->|Yes| F["Allow scoped binding of new authenticator"]
    F --> G["Verify new method + revoke lost method"]
    G --> H["Independent alert, audit, session review"]
~~~

Upon successful recovery, the system must treat it as a **risky event**, log it, and notify. Never automatically elevate old sessions to high assurance just because the account completed recovery.

### 7.3. Support Staff Must Not "Re-Issue MFA" from Easily Known Details

Names, birth dates, addresses, employee IDs, or security questions can leak or be guessed. Support agents can fall victim to **social engineering** to strip MFA and let attackers enroll their own TOTP.

Necessary measures:

- Approved recovery workflows rather than ad-hoc discretion.
- Staff authorization tiers and extra approval for sensitive accounts.
- Sufficiently trustworthy verification channels, never relying solely on an already-compromised channel.
- Alerts on authenticator changes, auditing, and ability to investigate/undo wrong bindings.
- Time and scope limits on credentials/sessions issued during recovery.
- Never expose old OTP secrets or provisioning QRs to support staff.

## 8. Lost, Stolen, or Suspected-Exposed Devices: Different Order from Normal Migration

**If the device remains under user control**, add and test the new authenticator before revoking the old one. **If the device is stolen or the seed exposed**, prioritize cutting off attacker usage.

### 8.1. Response Steps

1. **Report incident via official channel**, assessing which devices and services may be affected.
2. **Protect account/sessions:** revoke suspicious sessions, review password changes if exposure is possible, check email/phone/recovery changes.
3. **Revoke lost/compromised authenticators at relevant verifiers.** Remote device wipes can help yet **never replace service-side revocation**.
4. **Contact carrier** for SIM/eSIM or SMS/voice numbers; handle SIM swap / number porting.
5. **Use backup authenticators or valid recovery** to bind a new method.
6. **Audit review:** unfamiliar sign-ins, factor changes, added recovery contacts, devices, and transactions.
7. **Notify and monitor** per incident workflow; update backup plans to prevent recurrence.

If **TOTP seed cloning** is suspected, merely switching devices or deleting the old app **is insufficient**. Generate a new seed/credential at the service and ensure the old seed is rejected by the verifier.

### 8.2. Difference Between Two Types of Loss

| Scenario | Priority Direction |
|---|---|
| Old phone broken with no sign of secret exposure | Use backup/recovery, bind new, revoke old once verified |
| Old phone stolen with risk of being unlocked | Revoke device/credentials and suspicious sessions early; investigate |
| TOTP export QR photographed | Treat seed as potentially copied; rotate at each service |
| Unresolved SIM swap | Stop sending OTPs to potentially hijacked number; use independent channel |
| Passkey sync account compromised | Secure sync account, trusted devices, and RP credentials; not just phone PIN |
| Hardware security key lost | Revoke key's credentials at RPs; enroll replacement key per policy |

## 9. Requirements for Systems and Operations Teams

A friendly UI is not enough; services must protect **authenticator-modification privileges** and auditability.

### 9.1. Sample Policy Rules

~~~text
INPUTS:
  account
  requested_change_type
  authentication_evidence
  requested_AAL
  device_and_session_risk
  recovery_state

RULES:
  1. Identify operation: add, replace, revoke, change number, recover.
  2. Require sufficient authentication before new binding.
  3. Check session, device, SIM/porting, and change-history risks.
  4. Issue new seed/credential only over a protected channel.
  5. Verify the new authenticator actually works.
  6. Record new binding; revoke old per transition state.
  7. Send independent alert and save audit.
  8. If no sufficient-level authenticator remains:
       USE policy recovery, NEVER drop MFA automatically.
~~~

Under NIST SP 800-63B-4, when **binding an additional authenticator post-enrollment**, the CSP shall require authentication at **the lesser of the account's highest current AAL and the highest AAL at which the new authenticator will be used**. This avoids demanding AAL2 from an account currently capable only of AAL1 when adding its first AAL2 method. Organizational policies may add risk-based controls; never turn an AAL1 session into AAL2 evidence.

### 9.2. Ensuring Consistency During Changes

An MFA change involves multiple steps and can fail midway. Examples:

- Service issues new seed yet app fails to scan.
- User verifies new code yet backend fails to persist binding.
- New number verifies yet security notification fails to send.
- Old seed deleted while new enrollment session expired.
- Two concurrent MFA-change requests overwrite each other.

Design must **manage state transitions clearly**: pending -> verified -> active -> revoked, with timeouts, attempt limits, race protection, rollback handling, or safe assistance on failure. Never let two parallel sessions modify credentials without conflict detection.

### 9.3. Evidence and Monitoring

| Event | Minimum Content to Track | Never Store |
|---|---|---|
| Change initiated | Account, timestamp, operation type, existing auth level | Passwords/PINs/raw seeds |
| New binding | Authenticator ID, method, verification result | Provisioning QRs, private keys |
| Number change | Verification status, SIM/porting signals, policy outcome | SMS/voice OTPs and full numbers in public logs |
| Revocation | Which authenticator disabled, actor, reason | Secrets sufficient to recreate authenticator |
| Recovery | Recovery method, approval status, notification | Plaintext recovery codes |
| Anomaly alerts | Unfamiliar device, rapid sequential changes, suspicious channel | Unnecessary identifying PII |

Restrict log viewers, apply retention policies, and maintain incident workflows when unauthorized binding is detected. **New codes and long-term seeds are secrets**, not "debug" data permitted in tickets.

## 10. Common Design Mistakes

| Mistake | Why Dangerous | Fix |
|---|---|---|
| **Allowing MFA change via current logged-in session** | Stolen cookie suffices to hijack authenticators | Sufficient reauthentication/step-up and risk checks |
| **Sending code only to new number to prove number change** | Attacker with password enters their own number | Authenticate account owner first, then verify new endpoint |
| **Deleting old app completes migration** | Seed may remain in backups, other devices, QR photos | Rotate/revoke at verifier to cut off old access |
| **Scanning export QR over email/chat** | Exposes long-term secrets across multiple accounts | Transfer via protected mechanism without arbitrary copies |
| **Enrolling new first yet skipping test step** | Users locked out if new seed/credential fails | Verify new authenticator via verifier |
| **Keeping old and new numbers active indefinitely** | Leaves an unmanaged code-interception channel | Time-bound state transition; revoke per policy |
| **Letting helpdesk remove MFA upon knowing birth date** | Social engineering and exposed personal info | Verified/approved recovery, auditing |
| **Using email OTP as default replacement MFA** | Not an NIST sign-in OOB authenticator | Distinguish contact/recovery verification from MFA |
| **Not notifying when adding authenticators** | Account owner misses hijacks | Independent notification outside binding transaction |
| **Syncing OTP app without checking cloud recovery** | Sync account becomes seed-takeover path | Evaluate encryption, sync/recovery security, trusted devices |
| **Assuming push on new phone auto-binds** | Old device credential may still be trusted | Inspect binding list, revoke old one |
| **Placing backup method on the same lost device** | Both primary and backup lost in one incident | Enroll backup with genuine independence |

## 11. Guidance for Users and Helpdesk by Scenario

### 11.1. User Still Has Old Device, Wants to Switch OTP App

- Confirm operating **inside the official service**.
- Check what data transfer the new app supports and risks of seed copying.
- If the service supports TOTP rotation, enroll a new seed and verify codes from the new phone.
- Confirm an independent backup method exists without the same single point of failure.
- Revoke the old authenticator at the service when needed, then wipe data on the old phone.

**Helpdesk should ask:** "Do you still have your old device and can you authenticate sufficiently?" Never ask users to send QR images, live OTPs, or seeds.

### 11.2. User Changes Phone Number While Holding Another Authenticator

- Use the bound authenticator to reauthenticate.
- Request number change via the official feature; verify new number and risk alerts.
- Receive number-change notice on an independent channel.
- Confirm the old number stopped receiving codes for the account and unfamiliar devices.
- If suspicious SIM swap/porting signals appear, resolve prior to high-value transactions.

**Helpdesk must never** accept solely a code at the new number or public personal info as proof of authority to change MFA.

### 11.3. User Loses Device or Number

- Block usage of the lost method when takeover risk exists.
- Use a bound backup authenticator or service-provided recovery workflow.
- Once verified, enroll a new method and revoke the old one.
- Review sessions, permission changes, and contact details around loss time.
- Reissue/evaluate recovery codes per policy if possibly exposed.

### 11.4. User Migrating Multiple Accounts

**Never treat one service's working code as proof every other service has migrated.** Each provider maintains independent seeds/credentials. Keep a **tracking list of service names, migration status, and sign-in test results**, never writing seeds, QR codes, or recovery codes into the tracking sheet.

## 12. Accessibility and Privacy

A secure device-replacement workflow must work in real life:

- Users without a phone or cellular signal need **suitable recovery paths**, never forced to receive SMS on a lost number.
- Users with disabilities need screen-reader-friendly UIs, clear text, adequate time, and methods not dependent solely on biometrics.
- Users without smartphones need fitting options such as security keys, compatible tokens, or other methods meeting required assurance.
- Phone numbers, device history, and authenticator-change behavior are **personal data**; limit collection, access rights, and retention.
- Change notifications must be recognizable yet **never expose seeds, recovery codes, or full sensitive details** over unprotected channels.
- Users have the right to inspect and manage bound authenticators within policy; never make account deletion/revocation so hard that users abandon old devices unmanaged.

**Usability and security are not mutually exclusive.** Good backup mechanisms help legitimate users keep accounts without creating easy factor-swap paths for attackers.

## 13. MFA Lifecycle Acceptance Test Matrix

| Code | Test Scenario | Required Result |
|---|---|---|
| T01 | User with valid old TOTP enrolls new seed | Requires sufficient authentication; new seed must be proven functional |
| T02 | New TOTP enrolled yet code unverified | Does not finish activation or revoke old seed prematurely |
| T03 | Old seed revoked post-switch | Codes from old seed rejected |
| T04 | Export/import same TOTP seed across two devices | Recognized as **two copies of one secret**, not two independent factors |
| T05 | Export QR screenshot leaked in lab | Handled as seed-exposure risk; rotated/revoked appropriately |
| T06 | Migrated HOTP with counter drift | Rejects unbounded windows; handles resync cleanly |
| T07 | User changes SMS number while holding strong method | Reauthenticates prior to binding; verifies new number |
| T08 | Knows only password and new number, tries changing MFA | Denied automatic authority to replace protecting authenticator |
| T09 | Number change shows SIM swap or unusual porting signal | Escalates risk controls or halts per policy |
| T10 | Old number revoked; test code triggered toward old number | Old number no longer treated as valid authenticator |
| T11 | User switches phone, installs push app unlinked | New device cannot approve before binding |
| T12 | Old push device revoked | Cannot continue approving requests |
| T13 | Synced passkey used on new device | Evaluates credential/UV state and AAL policy; never assumes AAL3 |
| T14 | Old device-bound passkey lost | Old credential revoked at RP; new credential via binding/recovery |
| T15 | User loses all authenticators | Routed strictly via policy recovery; no default password-only bypass |
| T16 | Helpdesk tries removing MFA using guessable info | Denied and logged |
| T17 | Stolen session attempts adding attacker's TOTP | Reauthentication/risk controls block takeover path |
| T18 | Two concurrent authenticator-change requests | State not illegally overwritten; changes cleanly audited |
| T19 | Authenticator replaced successfully | Account owner receives **notification independent** of transaction |
| T20 | Lost device with evidence of compromise | Revoke credentials, audit sessions, investigate before marking resolved |
| T21 | User lacks smartphone or cannot use biometrics | Suitable alternative workflow exists meeting required assurance |
| T22 | Support staff views OTP migration logs | Zero plaintext seeds, QRs, OTPs, or recovery codes found |

**Test only in authorized environments**, using dummy accounts, test numbers, and fake secrets. Never submit real codes or others' authentication data into bug trackers/tickets.

### 13.1. Evidence Required at Acceptance

1. Policy specifying required AAL when **adding/replacing/removing authenticators**.
2. Diagrams and state machine for pending/verified/active/revoked.
3. Proof of reauthentication, risk evaluation, and new-method verification results.
4. Proof old devices/seeds are disallowed once revoked.
5. Independent notification logs and responses when users report unauthorized changes.
6. Recovery cases, approvers, and evidence meeting policy.
7. Privacy constraints, log viewing permissions, data retention, and incident handling.
8. Usability testing of accessibility and actual backup methods.

## 14. Practice Scenarios

### Scenario A — "I Deleted the App on My Old Phone"

A user moves TOTP to a new phone via export/import. Codes on the new phone work. The user deletes the app on the old phone, then sells the phone.

**Analysis:** if the same seed was copied, the verifier still accepts codes from that secret. Deleting the app on the old phone reduces risk if wiped safely, yet does not prove the seed is absent from backups/QR photos. To revoke the old phone's capability or if exposure is suspected, **rotate secrets at each service**, verify the new seed, and revoke the old seed.

### Scenario B — "I Changed Numbers, Send the Code to My New Number"

A requester supplies the account password and a new phone number, asking to send a code to the new number to "verify identity," claiming the old number is lost.

**Analysis:** a code sent to the new number proves receipt only at the new endpoint; it does not prove authority to change the account's authenticator. Require **policy recovery** or authentication with another bound authenticator. Never automatically turn into password + new SMS.

### Scenario C — Losing a Phone Holding Both Push App and TOTP

The same phone holds push MFA and a TOTP app; the user has no backup authenticator.

**Analysis:** despite two apps, **the single point of failure is one device**. Valid recovery, account takeover review, and re-enrolling both bindings are needed. Prevention: enroll a backup method independent of the same device before loss occurs.

### Scenario D — SIM Swap Without Number Change Yet Unfamiliar Login

An SMS OTP user notices sudden signal loss and an unfamiliar login session. The carrier confirms a SIM was just reissued.

**Analysis:** this may be a **SIM swap**; do not merely "resend OTP" or wait for the old code to expire. Handle account/sessions, contact carrier, revoke or suspend the at-risk SMS channel, switch to an independent authenticator, and audit number/transaction changes.

### Scenario E — Support Staff Swaps MFA as a "Quick Favor"

Someone claiming to be a manager calls helpdesk asking to remove an employee's MFA, supplying employee ID, address, and department name.

**Analysis:** details can be leaked; claimed job titles are not authentication proof. Support must use **verified approval/recovery workflows**, save audit trails, and alert the relevant account. Never grant ad-hoc exceptions.

## 15. Summary and Official References

**Replacing a device does not equal replacing an authenticator; transferring a TOTP app may only copy the seed; changing an OTP phone number is actually binding a new receiving endpoint.** Above all, the service must answer:

- Who proved authority to change?
- Has the new authenticator been verified to work?
- Is the old authenticator still accepted by the verifier or revoked?
- Are any copies of seeds/credentials outside control?
- If the old method is lost, does recovery provide sufficient assurance?
- Did the user receive an independent alert and can they report incidents?

A sound workflow **authenticates first, binds new safely, tests operation, revokes on time, notifies, and audits**. When compromise is suspected, prioritize revocation and investigation over forcing a normal migration to finish.

**Official references:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding, renewal, compromise, loss, revocation, and account recovery.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB, and PSTN rules for changing code-receiving numbers.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL requirements and suitable authentication methods.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): synced credentials, key protection, and AAL limitations.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based TOTP mechanism and shared secrets.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based HOTP mechanism, synchronization, and anti-guessing.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recommendations on replacing MFA factors, recovery, and notifications.
