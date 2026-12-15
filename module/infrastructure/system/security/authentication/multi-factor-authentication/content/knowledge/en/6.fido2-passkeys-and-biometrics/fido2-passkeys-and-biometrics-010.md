# Security Key Lifecycle, Key Revocation on Device Loss, and Synced Passkey Boundaries

A user registers a security key to sign in with FIDO2, and later loses that key. Another person registers a passkey on their phone, then notices the passkey also works on a tablet thanks to syncing. In both scenarios, the key question is not merely **"how do I log back in?"** but also **"which authentication evidence does the service still accept, who can use remaining key copies, and where does a revocation action actually take effect?"**

Security keys and passkeys use public-key cryptography to reduce password reliance and resist many forms of phishing. Yet **registration, usage, replacement, loss, revocation, recovery, and decommissioning** all carry risks. Specifically, **deleting a passkey from a phone**, **removing a credential from a service account**, **revoking active login sessions**, and **locking a sync account** are distinct actions; never treat them as automatically substituting for one another.

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter in the multi-factor authentication module. The content covers general information security principles, independent of any programming language or vendor.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the lifecycles of **authenticator**, **WebAuthn credential**, and **login session**, without confusing the three entities.
2. Explain how passkeys/security keys use a **private key to sign** and a **public key at the relying party to verify**, along with the roles of **user presence (UP)** and **user verification (UV)**.
3. Distinguish **hardware security keys**, **device-bound passkeys**, and **syncable passkeys**, without inferring solely from device form factor.
4. Define revocation boundaries: deleting credentials at the service, deleting key copies on devices, managing sync accounts, and revoking existing sessions.
5. Build a runbook for device loss across risk tiers: merely misplaced, stolen, lost while unlocked, or suspected sync-account compromise.
6. Design **backup enrollment, device replacement, recovery, governance, and auditing** workflows avoiding MFA bypass paths.
7. Analyze **backup eligibility (BE)**, **backup state (BS)**, attestation, and signature counter signals without attributing capabilities beyond what they actually prove.
8. Construct verifiable revocation tests covering synced credentials and previously issued login sessions.

## 2. First: What Does "Security Key" Refer To?

In MFA discussions, the word *key* can refer to two things:

- **Security key device (*security key/authenticator*):** a physical item or environment providing authentication capability, e.g., a USB/NFC FIDO2 device or a phone's built-in authenticator.
- **Credential cryptographic key:** the **private key/public key** pair generated to authenticate to a given service.

With WebAuthn, the authenticating service (*relying party – RP*) normally stores the **credential ID**, **public key**, account linkage info, and needed metadata. The **private key** is held and used by the authenticator or corresponding passkey-management ecosystem.

~~~text
       User / authenticator                         Service (RP)
                |                                        |
      Create credential for RP                           |
      private key + public key                           |
                |--- public key, credential ID --------->|
                |                                        | Store registration info
                |                                        |
    At sign-in: sign challenge                           |
                |<---------- fresh challenge ------------|
                |----------- signed assertion ---------->|
                |                                        | Verify public key,
                |                                        | challenge, RP, origin,
                |                                        | flags, and policies
~~~

**Note:** multiple distinct credentials can exist inside **one** authenticator, and one service account can register **multiple** authenticators. With synced passkeys, **the same credential** can have usable copies across multiple devices. This differs from registering multiple independent credentials.

### 2.1. Easily Confused Terms

| Term | Meaning | Not Synonymous With |
| --- | --- | --- |
| **Authenticator** | Tool storing/using credentials and creating evidence | A user account |
| **Credential ID** | Credential identifier for RP to look up right public key | Definitive serial number of a physical device |
| **Private key** | Cryptographic component to protect and use for signing | Password or OTP issued by RP |
| **Public key** | Component RP uses to verify signatures | Secret that must be hidden like a private key |
| **Passkey** | Login credential built on FIDO/WebAuthn in a supporting ecosystem | Automatically non-syncable key |
| **UP** | Presence/interaction occurred per authenticator mechanism | PIN/biometrics verified |
| **UV** | Authenticator verified user locally per supported mechanism | Device has no malware or user cannot be tricked |
| **Session/token** | Access grant issued after authentication | Existing WebAuthn credential |
| **Revocation at RP** | Refusing to accept a credential when authenticating that account | Deleting private keys across all devices |

## 3. Lifecycles Must Be Managed at Three Layers

In practice there are **three related yet non-overlapping lifecycles**:

1. **Device/authenticator:** procure or issue → initialize → use → transfer ownership/lose/damage → decommission.
2. **Credential at service:** register → activate → use → monitor → replace/revoke → no longer accepted.
3. **Access session:** login succeeds → issue session/token → use/step-up → expire or revoke.

~~~text
Device / authenticator
  Provision -> Initialize -> Active -> Lost/Damaged/Replaced -> Destroy/Return
                  |            |
                  v            v
Credential at relying party
  Create & bind -> Active -> Suspended? -> Revoked/Removed
                       |
                       v
Login session
  Verified -> Session issued -> Active -> Expired/Revoked
~~~

**Consequence:** revoking a credential **does not automatically prove** previously issued sessions/tokens were terminated. Likewise, deleting a passkey from one device **does not automatically prove** the RP rejected that credential or that other synced devices deleted their copies.

### 3.1. Responsibility Assignment Table

| Asset | Who Normally Manages It? | Primary Tasks |
| --- | --- | --- |
| Account and WebAuthn credentials allowed to sign in | RP/service | Register, bind, verify, disable/remove credentials |
| Hardware-bound private key | Authenticator/device or device management team | Protect key, lock device, reset/dispose physically when appropriate |
| Synced passkey | Authenticator and sync ecosystem provider | Distribute/recover credential copies per provider mechanisms |
| Session, refresh token, trusted device state | RP, session management system | Expire, revoke, verify sensitive operations |
| Organization-owned devices | Device management/IT team | Issue, inventory, report loss, remote lock/wipe if available |

**There is no universal "revoke all" action across all ecosystems.** Runbooks must specify each layer and what was verified.

## 4. Registration Phase: Creating the Right Credential and Binding the Right Account

Secure WebAuthn registration typically follows these conceptual steps:

1. User visits service via a **valid origin** and is sufficiently authenticated to add a new authenticator.
2. RP issues a **fresh, random challenge**, used only for this registration and bound to the specific account/workflow.
3. Authenticator generates a credential matching the **RP ID** and returns registration data, public key, and protocol info.
4. RP checks challenge, origin, RP ID, and registration data per WebAuthn/policy; checks **UV** or **attestation** requirements if any.
5. RP stores **credential ID, public key, and required metadata**, bound to the exact account.
6. System sends new-authenticator alert, logs audit record, and updates backup method inventory.

**Never add a new credential solely because a user submitted an arbitrary public key.** Enrollment must verify exact protocol compliance, request origin, and registrant authority.

### 4.1. Adding a New Key Is a Sensitive Operation

If an attacker already hijacked a session, they might try **registering their own key**. Therefore, the RP should consider:

- Re-authenticating/stepping up with a sufficiently strong method before **adding or replacing an authenticator**.
- Clearly stating **account, action type, and credential being added** in confirmation flows.
- Notifying registered channels, detecting unusual devices/locations.
- Limiting helpdesk permissions and recovery paths; requiring additional approvals for privileged accounts.
- Never letting the credential-addition mechanism become a way to **downgrade MFA**.

### 4.2. Register Backup Keys Before an Incident Happens

A practical design lets users register **at least one strong, suitably independent backup method**, such as:

- A second hardware security key stored in a protected location.
- Another passkey or authenticator registered to the same account after proper verification.
- An approved, audited recovery workflow when no authenticator remains.

**Do not assume** a passkey on the same account synced across three devices equals three independent credentials. It may be **one credential with multiple usable copies**. If the goal is redundancy against sync-account incidents, look at **shared dependencies** rather than merely counting devices.

## 5. Three Models to Distinguish: Roaming Key, Device-Bound Passkey, Synced Passkey

| Property | Roaming Security Key | Device-Bound Credential | Synced Passkey |
| --- | --- | --- | --- |
| **Usage form example** | USB/NFC/BLE security key | Platform authenticator or managed hardware | Passkey manager / sync ecosystem |
| **Private key** | Usually protected on the roaming key | Bound to corresponding device/authenticator | Can be distributed/recovered per provider policy |
| **When changing machines** | Can continue using roaming key if compatible | Usually needs registering new credential or supported transfer flow | Can appear on new machine after sync |
| **When losing one device** | Identify credentials registered on that key | Revoke affected credential | Assess other copies and sync account as well |
| **Revoking one device individually** | Usually feasible by revoking independent credentials registered on that key | Depends on RP managing separate credentials | Cannot by default revoke a single copy of the same credential from RP alone |
| **Advantages** | Physically separable from login machine, supports physical control | Can tie clearly to device controls | Convenient and recovers smoothly on device loss |
| **Risks to examine** | Key loss, PIN, backup, provisioning governance | Device compromise, key-use permissions, recovery | Sync account, adding devices, recovery, multiple key copies |

This is an **analytical model**, not an absolute classification by form factor. A *platform authenticator* does not automatically sync; a physical key does not automatically meet all UV policies; and a syncable passkey does not mean the private key is exposed publicly.

### 5.1. Two Concepts Easily Confused

**Synced passkey:** the same credential can be used across multiple devices via the credential ecosystem's mechanism.

**Cross-device authentication:** a computer signing in asks a phone/other device to **perform remote authentication for that session**. This mechanism may use QR codes, proximity confirmation, and platform-protected connections; it **is not synonymous** with copying private keys onto the computer.

~~~text
A. Credential syncing
 Phone [credential K] <--- sync provider ---> Tablet [K]

B. Cross-device authentication
 Computer [starts login] <--- auth flow ---> Phone [holds K and signs]
 Computer does not necessarily receive a private key copy
~~~

A user may experience "using a phone passkey on a computer" in both cases, yet **key storage and revocation boundaries differ**.

## 6. Backup Eligibility and Backup State Signals: Use Meaning Accurately

WebAuthn includes flags related to **backup eligibility (BE)** and **backup state (BS)** in authenticator data per specification. Conceptually:

- **BE:** whether the credential **belongs to a type eligible to be backed up/synced** per authenticator-reported info.
- **BS:** whether the authenticator reports the credential **is currently backed up** at the reflected moment.

These signals help the RP understand credential properties better, yet **cannot be treated as a list of devices holding private keys**.

| Observation | May Suggest | Does Not Prove |
|---|---|---|
| BE = 0 | Credential reported ineligible for backup under that mechanism | Whole system/device immune to all attacks |
| BE = 1 | Credential reported capable of backup | Copies actually exist on another device |
| BS = 1 | Authenticator reports backed-up state | Exact number of copies or which devices hold them |
| BS = 0 | Not currently reported in backed-up state | Credential will never be backed up |

Valid values and BE/BS relationships must be interpreted per specification; check consistency when processing assertions and never accept arbitrary client-declared data. Systems may apply risk policies based on credential type, yet **these two flags alone are insufficient to confirm "the key sits on exactly one company-managed device."**

### 6.1. What Can Attestation Support?

In contexts requiring authenticator governance, **attestation** can help the RP inspect authenticator attributes or types when valid evidence and trust chains exist. However:

- Attestation is not enabled or supported by default across all browser/device policies.
- **AAGUID** usually identifies authenticator type/model, **not a unique serial number of each individual device**.
- Attestation does not prove the account owner is the person holding the device in every session.
- Collecting device fingerprints/attestation must weigh privacy, availability, and organizational policy.

For policies mandating non-syncable keys or managed devices, one must **combine** allowed authenticator types, suitable attestation mechanisms, device management, and enrollment policies; avoid over-attributing device-control power to a single metadata field.

## 7. During Use: Verify Assertions, Not Just "Sign-In Succeeded"

An RP implementing WebAuthn must verify assertions per protocol and policy, covering core elements:

1. **Credential ID** linked to the account or valid account-resolution process.
2. **Fresh challenge** issued by RP, matching session/request, unexpired, and never reused.
3. **RP ID hash** and **origin** matching the permitted service.
4. **Signature** valid under registered public key, covering exact protected data.
5. **User presence (UP)** and **user verification (UV)** when required by policy.
6. Supplemental fields like **user handle**, backup flags, signature counter, and other credential policies when applicable.
7. Credential state at the RP remains **active/permitted**.

**Do not rewrite cryptographic protocols from scratch just from diagrams.** Production products should use vetted WebAuthn verification libraries implementing conditions per active specs/policies.

### 7.1. Biometrics Unlock Credentials Without Replacing Public Keys

In many passkey deployments, fingerprint/face or PIN is the **local user verification (UV)** mechanism authorizing the authenticator to use the private key. The RP typically checks protocol/UV evidence and **does not need raw fingerprint samples or facial photos** to verify WebAuthn.

Two separate issues:

- **UP** indicates appropriate presence/interaction, not that PIN/biometrics were checked.
- **UV** indicates the authenticator verified the user locally, yet does not prove the device is malware-free or post-login sessions are unhijacked.

### 7.2. Signature Counters and Synced Passkeys

Some authenticators use a **signature counter** to help detect cloned credentials or inconsistent usage. However, with syncable passkeys or authenticators setting counters to 0/static values, counter values may **not reliably distinguish which device signed**.

Therefore:

- Do not claim "counter did not increment = key definitely stolen."
- Do not claim "counter increments steadily = definitely only one private key copy."
- When anomalies occur, combine authentication history, credential attributes, and risk signals.
- Never use signature counters as a **per-copy revocation mechanism for synced passkeys**.

## 8. Inventory: Which Credentials Does the Account Have?

Security management UIs should let users or authorized admins see:

| Suggested Field | Utility Value | Limitation |
| --- | --- | --- |
| User-chosen friendly name | "Backup key in safe," "Personal phone" | Can be inaccurate or outdated after device swaps |
| Registration date | Cross-reference with enrollment event | Does not prove where device currently is |
| Last used date | Helps spot unused credentials | For synced copies, cannot tell which physical copy |
| Authenticator type/attributes per proper metadata | Match against policy | Does not imply device uniqueness |
| BE/BS when available | Shows backup/sync signal | Does not list number of copies/devices |
| Credential status | Active, revoked, removed | Differs from current session status |
| Backup methods | Prevents lockout on key loss | Recovery paths must remain controlled |

Never need—and never should—display **private keys**. Credential IDs or technical identifiers put into logs/UI must follow personal data and security policies.

### 8.1. Do Not Over-Trust Device Names

A user may name a credential "USB Key A" and later sync it across multiple machines. The display name is merely a **management label**. A sign-in with a synced passkey may not give the RP enough evidence to know **which physical device** used the private key.

## 9. Device Loss: Classify the Situation Before Acting

Not all "lost key" scenarios carry equal risk:

| Situation | Primary Risk | Priority Action |
|---|---|---|
| Misplaced roaming security key with PIN/UV | Finder has device, though may not be able to use it | Assess protection level, revoke credential at RP, and replace |
| Lost roaming key without UV or with weak fallback | Potential key use if needed access exists | Revoke early, check combined/dependent methods |
| Lost phone that is locked, sync account not suspected exposed | Physical access risk and device-bound credentials | Lock/manage device if possible, assess revocation per threat model |
| Lost phone while unlocked or suspected compromised | Authenticator and sessions may be abused | Revoke sessions, inventory credentials, revoke/recover urgently |
| Passkey sync account suspected compromised | Credential copies may exist on other authorized devices | Secure sync account, revoke credentials at affected RPs |
| Lost one machine in sync ecosystem, other copies safe | Can still sign in from other machines | Check lost machine state and sync permissions, decide whether to revoke credential |
| Lost all registered authenticators | Risk of losing access or recovery abuse | Approved identity recovery workflow, never skip checks |

**Do not claim absolute safety just because a phone has a passcode**, nor assume anyone finding a machine can immediately use private keys. Evaluation must weigh whether the device is locked or open, UV conditions, key protection, active sessions, and signs of intrusion.

## 10. Runbook When a Security Key or Passkey Device Is Lost

### Phase A — Confirm and Scope

1. **Identify account, RPs/services, lost device, and timestamp.** For a key used across multiple services, list all affected RPs.
2. Classify the incident: misplaced with unknown holder, theft, unlocked machine, suspected malware, or suspected sync-account compromise.
3. Use a **remaining trusted device and channel** to manage accounts; if the lost device is suspected compromised, stop using it to enter new secrets.
4. Inspect recent login activity, newly added authenticators, and critical account changes.

### Phase B — Block Unwanted Authentication Access

5. Open sign-in method management at **each RP** and identify the exact affected credential.
6. **Disable or remove the affected credential** using RP-provided controls. For a roaming key holding credentials across multiple RPs, process **every affected RP**; never assume deleting it on service A revokes access on service B.
7. If the account has **synced passkeys**, understand that revoking a credential at one RP stops **all copies sharing that credential** from signing in to that RP; yet it does not necessarily delete copies from devices or the sync provider.
8. When needed, **revoke previously issued sessions/tokens and trusted devices**; audit sensitive operations after the suspected loss time.
9. If sync-account intrusion is suspected, secure/recover that account itself and audit newly added devices. **Securing the sync account and revoking credentials at RPs are complementary flows.**

### Phase C — Restore Legitimate Access

10. Sign in with a **registered backup authenticator**, if present and permitted.
11. If no authenticators remain, use a **risk-commensurate verified recovery workflow**, rather than relying on an uncontrolled email/support agent to disable MFA.
12. Create and register **new credentials** after verifying the user. For device-bound, this is usually a new credential; for sync ecosystems, re-check copy management and authorized devices.
13. Test a legitimate sign-in, confirm the old credential **is no longer accepted by the RP**, and check sessions and account privileges.
14. Log audit records, incident notifications, and update backup method inventories.

**Distinguish clearly:** "clicked Remove" is not enough proof that all risks are resolved. Verify the **RP rejects the revoked credential**, while reviewing sessions that existed prior to revocation.

### 10.1. Why Not Just Change the Password?

A FIDO/WebAuthn credential is verified by the RP via **public key**, independent of whether the user just changed their password on the same service. If the old credential remains active, **changing the password does not automatically revoke that credential's login right**. Conversely, revoking the credential alone does not necessarily kill **previously issued sessions**.

## 11. Revocation Boundaries: RP Blocks Credentials, Yet Cannot Delete Every Key Copy

This is the most important distinction between managing passkeys in applications and managing devices:

~~~text
       RP: Service A
       ┌─────────────────────────────┐
       │ Credential ID = C           │
       │ Public key = P              │
       │ Status = REVOKED            │
       └─────────────────────────────┘
                  |
                  | Any assertion using C is no longer
                  | accepted by Service A
                  v
    Device 1 [private key C]       Device 2 [synced copy C]
        (may still store)              (may still store)
                  \                       /
                   \___ Sync provider ___/
                     has its own lifecycle
~~~

**Revocation at the RP** is a decision **not to accept a credential** when authenticating to that service. It generally cannot force all software, hardware keys, or sync systems to **immediately wipe private keys** across all devices.

### 11.1. When Passkeys Sync, Can One Copy Be Revoked Individually?

Suppose the same passkey **C** synced to phone A and tablet B. If both generate valid assertions based on **the same credential C**, the RP usually **lacks a distinct cryptographic identifier for each physical copy** to say "reject A yet keep trusting C on B."

Therefore:

- **Revoke C at RP** → no copy of C can sign in to that RP anymore.
- **Delete C from A** → does not prove copies on B or in the sync service were deleted.
- **Remove A from sync account** → does not automatically mean the RP revoked credential C.
- **To keep login access only on B** → usually requires registering a **new independent credential** via an appropriate flow, then revoking old credential C; do not assume you can "revoke one copy of C" if the RP lacks a mechanism to distinguish copies.

Some providers offer device/copy management on their ecosystem side, yet that is **provider-side governance**, not arbitrary per-copy revocation any RP can invoke via WebAuthn.

### 11.2. One Physical Key Can Serve Multiple Services

If a hardware key registered distinct credentials at three services, revoking the credential at **service A does not remove access at B and C**. When the key is lost:

- List services holding credentials on that key if an inventory record exists.
- Revoke or mitigate risk at **each service** per policy.
- Check active accounts/sessions separately.
- If organization-owned, update physical inventory and loss-reporting status.

This is why you should inventory **device – account – RP – credential relationships**, not merely record "USB key 01."

## 12. Deleting Passkeys on Device, at RP, and Deleting Sync Accounts

| Action | What It Can Achieve | What **Must Not Be Assumed** |
| --- | --- | --- |
| Delete passkey from one device | Removes local copy/usability on that device per provider mechanism | That all synced copies were deleted; that RP rejects the credential |
| Delete passkey from sync manager | Handles credential within corresponding manager service scope | That RP automatically deleted public key/credential ID or sessions |
| Remove/Revoke credential at RP | RP stops accepting that credential per enforcement state | That private key vanished from all devices |
| Revoke sessions/tokens | Terminates rights to use corresponding sessions/tokens | That WebAuthn credentials can no longer be used for new logins |
| Lock sync account | Reduces passkey distribution/recovery paths in that ecosystem | That all external RPs canceled credentials and sessions |
| Remote lock/wipe device via MDM if available | Reduces access risk on a lost device | That all devices can be wiped, or wipe succeeds while offline |

**Note on offline devices:** remote lock/wipe commands may execute only when the device comes online and meets platform conditions. Never mark an incident "resolved" merely because an admin **queued the command**.

## 13. Protecting the Sync Account: A New Trust Boundary

Synced passkeys improve usability upon device loss or replacement, yet add the **sync account and service** to the threat model.

Core questions:

1. **Who can sign in to the sync account?** Does that account have sufficiently strong MFA?
2. **How are new devices added?** Are re-authentication, device controls, and anomaly alerts enforced?
3. **How are credentials protected during sync and at rest?** Encryption, recovery keys, and access controls depend on the provider.
4. **If the sync account is compromised, can new passkey copies appear?** Examine how the ecosystem grants access.
5. **Can users view, revoke devices, and inspect security events?**
6. **Is the sync account's recovery path** weaker than the passkeys used at RPs themselves?

Do not conclude **"synced passkeys = insecure."** Many models use strong encryption and user verification. Yet syncing **differs** from strict binding to a single device; assurance policies must reflect that.

### 13.1. Synced Copies Can Retain Phishing Resistance

WebAuthn verifies signatures and bindings to challenge/RP/origin. A synced credential **can still generate assertions resisting many phishing types** when the protocol is executed properly. Phishing resistance **does not mean** the RP can pinpoint the physical device, and **sync capability does not automatically erase** the security value of cryptographic authentication.

### 13.2. Mandating Non-Synced Devices for High-Risk Groups

Some organizations may require **device-bound authenticators** for especially high-risk accounts or operations. That requires processes to:

- Select permitted authenticator types based on evidence and policy.
- Govern enrollment, replacement, and loss.
- Use attestation and BE/BS signals **within their true limits** alongside device management when needed.
- Ensure fallbacks or recovery **do not bypass requirements** via weaker methods.
- Test against exact deployed browsers/OSes/authenticators.

Never blindly enforce "disable all synced passkeys" for every account; decisions should rest on assurance level, accessibility, risk, and organizational feasibility.

## 14. Safe Revocation Must Pair with Session Management

A user who lost their phone had already signed in to apps earlier. Even though the RP rejects the old passkey on the **next WebAuthn login**, previously issued **session cookies, access tokens, refresh tokens, or other app sessions** may remain valid depending on design.

~~~text
     Before device loss
             |
        WebAuthn succeeds
             |
        RP issues session S
             |
   Device lost / suspected compromised
             |
       Revoke credential C
             |
     C cannot make new logins
             |
      YET session S remains?
             |
     Must check/revoke separately
~~~

Controls to check:

- Does the service support **signing out all devices** or revoking sessions per account/device?
- Are refresh tokens revoked or rotation states updated?
- Are there any sessions or trusted-device cookies that **skip MFA** on next use?
- Should sensitive actions be temporarily locked until re-enrollment completes?
- Should successful logins occurring after the time of loss be investigated?

**Never report "access revoked" when only a credential was deleted without knowing session status.**

## 15. Recovery When All Keys Are Lost: Do Not Turn Fallback Into the Weakest Path

Users will not always have a backup key available. A recovery workflow must balance **account recoverability** and **preventing attackers from swapping authenticators without authorization**.

### 15.1. Mechanisms to Consider

- **Pre-registered backup authenticator:** usually lower risk when properly protected.
- **Recovery codes:** recovery secrets must be sufficiently strong, safely stored, usage-limited, and revoked upon use; do not assume they are an independent possession factor.
- **Supplemental identity proofing:** may be needed for sensitive accounts under organization-approved methods.
- **Helpdesk/support staff:** must have request verification procedures, privilege limits, audit logs, and monitoring.
- **Waiting periods or alerts to old channels:** can help detect fraudulent recovery in suitable contexts, though never replace identity proofing.

Never recover solely via an **unprotected email** if that email also serves as a path to delete all strong factors. Avoid putting seeds, private keys, backup codes, or sensitive info into support tickets.

### 15.2. Reference Recovery Sequence

~~~text
  No valid authenticator remains
                 |
                 v
     Pause high-risk requests
                 |
                 v
 Verify requester per policy
                 |
         Meets criteria?
            /      \
          No        Yes
          |          |
          v          v
       Reject    Revoke credentials
       and log   suspected lost/exposed
                     |
                     v
            Secure new enrollment
                     |
                     v
            Verify login and
          post-recovery sessions
                     |
                     v
              Alert + audit
~~~

Verification strength must be commensurate with risk; never treat recovery as merely "flipping an MFA flag in the database."

## 16. User Messaging: The Word "Delete" Can Mislead

In management UIs, buttons like **"Delete passkey," "Remove device,"** and **"Sign out"** are easily misunderstood as doing the exact same thing. Phrase them to reflect **exact scope of effect**.

| Action Button | Message to Clarify |
| --- | --- |
| **Stop allowing this passkey with service** | Service will no longer accept this credential for new logins; local device copies may need separate deletion |
| **Delete passkey copy on device** | Operates within device/ecosystem scope; does not replace revocation at the service |
| **Sign out all sessions** | Terminates session access per system capability; does not necessarily delete passkeys |
| **Remove device from sync account** | Controls sync participation; does not automatically remove credentials from all RPs |
| **Revoke lost corporate device** | May include device lock, inventory handling, credential and session revocation across each service |

Good UIs should:

1. Show the user **which credential** is being disabled and **which account** is affected.
2. Warn if this is the **last sign-in method** and no suitable recovery remains.
3. Explain the impact on synced passkeys: **all copies of a credential revoked by the RP** will stop logging in to that service.
4. Provide next-step guidance to remove unwanted copies on devices/providers if desired.
5. Enforce re-authentication, alerts, and auditing for sensitive actions rather than a single tap from a risky session.

## 17. Three Practical Scenarios

### 17.1. Losing a USB Key Used Across Multiple Services

An employee had a USB security key registered with work email, VPN, and an admin portal. They lost the key on the commute.

**Proper handling:** identify the three-RP scope, evaluate PIN/UV and risk of unauthorized use, revoke related credentials at **each service**, check sessions/trusted devices, use backup key to register new credentials, and update device inventory.

**Mistake to avoid:** removing the key from the email system's list and concluding VPN and admin portal are safe too.

### 17.2. Losing a Phone While Passkey Remains on Tablet

A user has synced passkey **C** still working on their tablet. The phone is lost, lock state unknown.

Two paths depending on risk assessment:

- If merely misplaced while locked, no signs of sync compromise, and policy allows, ops can focus on **locking/removing the lost device from the ecosystem**, checking sessions and monitoring, then deciding whether C needs revocation at the RP.
- If private key or session misuse is a risk, **revoke C at the RP**, secure the sync account, handle sessions, and **register a new credential** from a trusted device.

**Key point:** never assume the RP can "block copy C on the lost phone while trusting the same C on the tablet" if both copies share one credential and the RP has no verified way to tell them apart.

### 17.3. Suspected Passkey Sync Account Compromise

A user spots an unfamiliar device added to their sync ecosystem and anomalous login activity across several services.

**Proper handling:** secure the sync account from a trusted channel, revoke anomalous devices/sessions per provider capability; **at each affected RP**, review credentials, revoke at-risk credentials, register new ones as needed, and revoke service sessions. Inspect recovery settings on both the sync account and RPs.

**Mistake to avoid:** changing the sync account password and claiming previously synced passkeys can no longer be used at RPs.

## 18. Revocation and Recovery Testing Matrix

Test on **authorized lab accounts, devices, and services**; never try deleting or using someone else's credentials.

| ID | Test Scenario | Outcome to Verify |
| --- | --- | --- |
| **T1** | Register first authenticator | Credential bound to right account/RP, with challenge and needed checks |
| **T2** | Register backup authenticator | Two independent credentials managed separately when design requires |
| **T3** | Attempt assertion from credential revoked by RP | RP rejects even though device still holds private key |
| **T4** | Delete one passkey copy on a synced device | Do not assume all sync copies/RP credential were deleted; verify actual validity |
| **T5** | Revoke synced credential used across two devices | Both copies using same credential rejected by RP |
| **T6** | Revoke credential while leaving session active in lab | Clearly verify whether session remains or was revoked per policy |
| **T7** | Revoke both credential and session | No new logins with old credential, old sessions also lose access |
| **T8** | Lost roaming key holding credentials at multiple RPs | Verify revocation independently at each RP |
| **T9** | Account recovery after losing all authenticators | Requester verified strongly enough; audit, alert, and new credential present |
| **T10** | Attempt adding new passkey from session lacking step-up | Rejected per enrollment policy |
| **T11** | Attempt passkey missing UV when policy requires it | RP rejects assertion failing UV |
| **T12** | BE/BS changes per lab authenticator support | RP handles consistently; does not infer physical copies from flags |
| **T13** | Signature counter equals 0 or non-incrementing on synced credential | Does not falsely lock account without reasonable evidence/policy |
| **T14** | Remote wipe command sent to offline device | Accurately records "sent/unconfirmed" state; does not claim wipe finished |
| **T15** | Attempt recovery via email-only failing policy | Cannot bypass required verification mechanisms |
| **T16** | Attempt reusing response for stale challenge | Verifier rejects replay per WebAuthn checks |

### 18.1. Evidence to Retain

- **Change/incident ID**, timestamp, and scope of affected accounts/RPs.
- **Masked credential identifier or safe internal reference**, before/after status at RP.
- Authenticator type and verified required attributes, without recording private keys.
- Post-revocation **session/token** status.
- Test result of old credential at RP: must be rejected if revoked.
- Handling status of lost device and **sync account** if relevant.
- Recovery result, executor/approver, and notifications sent to account owner.

Never store raw biometric data, private keys, recovery codes, or live tokens inside incident records.

## 19. Operational Policies by Risk Level

| Account Group | Key / Recovery Management Approach |
| --- | --- |
| **General** | Prioritize ease of use, support multiple passkeys/devices and protected recovery |
| **Holding personal/financial data** | Backup enrollment, alerts on authenticator change, step-up for sensitive actions |
| **Organizational employees** | Device lifecycle management, revocation on offboarding/loss, credential and session inventory |
| **Admin / high privilege** | Policy-strong authenticators, enrollment/recovery controls, device-type evidence if needed |
| **Break-glass / emergency** | Audited administrative backup options, physical/org protection, periodic drills |

Do not infer assurance solely from the word "passkey" or "security key." Policies must specify **authenticator type, UV requirements, copy management, recovery, session controls, and acceptable risk**. When mapping to AAL or specific standards, use the **exact applicable requirement version**, never assigning a level based solely on a BE/BS flag.

## 20. Common Mistakes

1. **"Changing the password disables old FIDO keys."** Not automatically; active credentials can still sign in.
2. **"Deleting a passkey from the phone revokes it at the service."** Must not be assumed.
3. **"Revoking at the RP deletes private keys everywhere."** Wrong scope; the RP primarily controls credential acceptance.
4. **"A passkey synced across three devices equals three independent credentials."** May be just one credential with multiple usable copies.
5. **"The RP can always revoke a single synced copy on one machine."** Usually lacks a trustworthy per-copy identifier to block one copy while accepting the same credential elsewhere.
6. **"Cross-device authentication means the computer received the private key."** Not necessarily; the phone can retain and use the key.
7. **"BE/BS tell you exactly which devices hold the key."** Flags do not provide a list of copies.
8. **"A stagnant signature counter proves the key was cloned."** False for many cases, especially synced credentials.
9. **"Having UP means biometrics were verified."** UP does not replace UV.
10. **"Revoking the credential is enough, no need to check sessions."** Existing sessions have their own lifecycle.
11. **"Removing a key on email removes it across all other services."** Each RP manages credential state separately.
12. **"Login MFA is strong so weak email recovery is harmless."** Recovery can become an important bypass path.
13. **"Having attestation means knowing exactly who holds the key."** Attestation is not identical to authenticating the holder at every turn.
14. **"Device marked wiped means wipe definitely succeeded."** For offline devices or restricted policies, verify actual status.

## 21. Applied Exercises

### Exercise 1 — Diagramming Lifecycles

Draw three separate flows for **device**, **credential**, and **session**. Identify which steps trigger when a logged-in phone is lost, and why revoking only one flow is insufficient.

### Exercise 2 — Synced Passkey

One credential is synced across phone A and tablet B. Phone A is lost while unlocked. State:

- Why the RP usually cannot identify phone A's private key copy from WebAuthn alone.
- What happens when the RP revokes the shared credential.
- What must be done with **sessions**, **sync account**, and the **remaining copy on B**.
- How to maintain legitimate sign-in capability with a new credential post-recovery.

### Exercise 3 — Roaming Key Used Across Multiple RPs

A FIDO key is registered at three services. Design an inventory table containing **RP, account, reference credential ID, registration date, authenticator type, status, management authority, and recovery path**. Draft a revocation runbook if the key is lost.

### Exercise 4 — Reading Signals Accurately

Given four statements:

1. "BE=1 means private keys are definitely on at least two machines."
2. "BS=0 means the key will never sync."
3. "UV=1 proves the authenticator verified the user locally via its mechanism."
4. "Counter equals 0 proves the device was stolen."

Determine which statement best aligns with protocol semantics and what conditions must be added to the others.

### Exercise 5 — Drafting a Recovery Policy

Design a workflow for an admin account that lost both security keys. Specify **requester verification evidence, approval authority, audit, revocation timing, issuing new keys, session handling, and emergency recovery options**. Never default to "send an email and disable all MFA."

### Exercise 6 — Incident Record

Write a hypothetical incident record containing:

| Field | Example Content |
| --- | --- |
| Event | Lost phone containing passkey, active work sessions |
| Scope | Two RPs, one sync account |
| Risk | Device unlocked or lock state unknown |
| Actions | Revoke credentials at RPs per risk, lock device, handle sync, revoke sessions |
| Verification | Old credentials rejected; old sessions lose access; new credential works |
| Remaining risk | Unidentified services or device wipe not yet confirmed |

## 22. Self-Check Questions

**Q:** When using FIDO2, does the service hold the private key or public key?

**A:** The RP typically stores the **public key** and credential binding info. Private keys are managed by the authenticator/corresponding ecosystem; RPs verify assertions with public keys.

**Q:** Does deleting a passkey from one phone automatically stop other synced copies from working?

**A:** Must not be assumed. That depends on management/sync mechanisms. To stop the service from accepting the credential, **revoke the credential at the RP**.

**Q:** If a passkey has copies on two devices, can the RP always block one specific device while keeping the credential intact?

**A:** No. When copies share one credential, the RP usually lacks separate evidence to identify and revoke individual physical copies via WebAuthn alone. You may need to create a new credential and revoke the shared one.

**Q:** Does revoking a WebAuthn credential automatically terminate all issued login sessions?

**A:** Not necessarily. Credentials and sessions have separate lifecycles. During an incident, check and revoke sessions/tokens per policy.

**Q:** Do BE and BS tell you exactly which machines a passkey currently resides on?

**A:** No. These are protocol signals regarding backup capability/status of the credential, **not a list of copy-holding devices**.

**Q:** Can a synced passkey still resist phishing?

**A:** Potentially yes. When WebAuthn verifies properly, evidence binds to RP/origin/challenge. Syncing changes the key-protection and recovery model, without automatically erasing service binding properties.

**Q:** When losing a USB key registered across multiple services, is removing it from one service enough?

**A:** No. Each RP manages which credentials it accepts. Check and process every relevant service.

**Q:** Is a fingerprint data that the RP must receive to verify passkeys?

**A:** Typically no. Biometrics or PINs are used locally by the authenticator for **user verification**; the RP checks protocol evidence and enforces UV requirements per policy.

**Q:** Why can recovery weaken a system even when login uses strong keys?

**A:** Because if an attacker adds a new authenticator or removes old keys via a weak recovery path, they avoid having to defeat the original key. Enrollment/recovery must have commensurate controls.

## 23. Summary

To operate **security keys and passkeys** safely, track **three distinct entities**: **device**, **credential**, and **access session**. Specifically:

1. **Registration:** create credentials for the right service/account, verify the requester, and protect authenticator-addition operations.
2. **Usage:** verify signature, challenge, RP/origin, and UP/UV per policy.
3. **Backup and recovery:** maintain strong usable backup methods on device loss, without creating weak bypass paths.
4. **Revocation:** stop accepting credentials at **each RP**, handle **sessions/tokens** and devices/sync accounts per actual scope.
5. **Synced passkeys:** the same credential can exist on multiple devices; **RPs cannot by default manage or revoke individual physical copies**.
6. **Verification:** declare completion only when old credentials are rejected, related sessions handled, legitimate access restored, and auditing complete.

**Key takeaway:** **Revoking a credential at a service does not mean deleting private keys across all devices; deleting a passkey copy on a device does not mean the service blocked login; and neither automatically revokes previously issued sessions.** For synced passkeys, the key boundaries are **shared credential – sync account – independent RPs**. Clearly understanding these boundaries is foundational to handling device loss and maintaining MFA assurance throughout the entire authentication lifecycle.
