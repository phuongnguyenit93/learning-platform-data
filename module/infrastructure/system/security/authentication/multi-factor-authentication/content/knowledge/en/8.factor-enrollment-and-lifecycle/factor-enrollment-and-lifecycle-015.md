# Reauthentication When Adding, Replacing, or Removing Sensitive Authenticators

A user is signed into an MFA-protected account and opens **Manage Authentication Methods**. They want to add a passkey on a new phone, replace a TOTP code generator app, or remove an old security key. If the system checks only that the browser holds a sign-in session, an attacker who hijacked that session can **add their own authenticator**, **remove the owner's protections**, or **change recovery channels** to maintain long-term access.

Therefore, **adding, replacing, and removing sensitive authenticators must be treated as security operations affecting future sign-in rights**, not routine personal profile edits. The system needs **reauthentication or step-up authentication** at the right moment, verification of the exact change details, proof the new authenticator works, and safe management of pre- and post-change states.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter in the Multi-Factor Authentication module. Here, *sensitive authenticators* primarily refers to **authenticators and components capable of granting or recovering access**: security keys, passkeys, OTP apps, push approval devices, backup factors, recovery codes, recovery emails/phone numbers, and trusted devices. This is general information security knowledge, independent of programming languages or products.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **being signed in** is insufficient to authorize changing authentication methods.
2. Distinguish **reauthentication**, **step-up**, **factor-management authorization checks**, and **proving control of the new authenticator**.
3. Define varying control levels for **adding**, **replacing**, **removing**, **resetting**, or **changing recovery channels**.
4. Design secure flows both when the user **still has an old factor** and when **all factors are lost**.
5. Apply principles of **recent authentication**, **binding to the exact action/account**, **anti-reuse**, **auditing**, and **change notifications**.
6. Analyze risks across TOTP, passkeys/FIDO2, push devices, SMS/email, and synced passkeys.
7. Write a test matrix and incident response runbook when signs of unauthorized authenticator changes appear.

## 2. Why Are Factor-Management Operations High-Value Targets?

One unauthorized sign-in may end when the session expires. Yet if an attacker **enrolls an additional authenticator of their own**, they can return even after the password changes. If they **remove strong factors** or **change recovery channels**, the account's assurance can be permanently downgraded.

| Operation | Direct Impact | Risk If Relying Only on Session |
| --- | --- | --- |
| **Add passkey/FIDO2 key** | Grants an additional new sign-in path | Session hijacker installs their own key |
| **Add TOTP app** | Grants ability to generate OTPs from new seed | Secret copied or bound to wrong account |
| **Replace push device** | Moves MFA approval endpoint | Attacker receives approval prompts on their own device |
| **Remove authenticator** | Eliminates a protection mechanism | Removes sole factor or phishing-resistant method |
| **Change recovery email/phone** | Redirects account recovery path | Bypasses MFA via recovery workflow |
| **Generate/view backup codes** | Issues replacement secrets for lost factors | Copied recovery codes abused later |
| **Enable "trust this device"** | May reduce auth prompts on subsequent visits | Unfamiliar session/device remembered improperly |

These operations **do not carry identical risk**, yet all can shift trust boundaries. Policy should weigh both **account sensitivity** and **the privileges created or removed by the change**.

## 3. Distinguishing Reauthentication, Step-Up, and Verifying the New Authenticator

| Activity | Security Question | Example |
| --- | --- | --- |
| **Reauthentication** | Can the requester re-prove control of a trusted existing authenticator? | Requiring existing passkey before deleting an old key |
| **Step-up** | Does current evidence reach the higher level this operation demands? | Upgrading from password-only session to UV-verified FIDO2 key |
| **Authorization** | Does this person hold rights to alter factors on **this account/tenant**? | Users cannot remove another account's MFA |
| **New-authenticator proof** | Is the authenticator being added genuinely set up and usable? | Entering TOTP test code; completing WebAuthn registration |
| **Change confirmation** | Did the user intentionally accept **this exact operation**? | Confirming "Remove key A," not merely "Continue" |
| **Recovery verification** | When no old factors remain, is there a sufficiently strong alternative trust source? | Approved and audited recovery workflow |

These steps **do not replace one another**. Completing a new passkey registration proves only protocol-level control of the new key; **it does not prove the actor is authorized to add a key to the account**. Conversely, re-entering a password verifies a known secret yet may fall short of authorizing removal of a phishing-resistant factor on an admin account.

### 3.1. What Does "Recent Authentication" Mean?

A session might have been established with MFA hours earlier. **Recent authentication** requires re-verifying close enough to the sensitive action within a **policy-defined time window**, based on risk level and session attributes.

The system must inspect:

- **Actual authentication timestamp** and method used, not just the latest request time.
- Whether that evidence **meets the assurance level** required by the action.
- Whether the user recently **changed devices, locations/contexts, or triggered anomalous behavior**.
- Whether a **fresh verification step** is required right at the change, or a sufficiently recent policy-compliant authentication qualifies.

Never use cookie lifetime to infer the user authenticated recently. Never assume one fixed minute count is a universal standard for all account types.

## 4. Core Principle: Reauthenticate Before New Privileges Take Effect

~~~text
User holds active session
          |
          v
Requests ADD / REPLACE / REMOVE authenticator
          |
          v
Identify account, tenant, action, target,
policy, state, and risk
          |
          v
Sufficiently strong recent auth proof exists?
         / \
       No   Yes
        |    |
        v    |
  Reauth/step-up
        |    |
        +----+
          |
          v
Check authorization, action/request binding,
and prove new authenticator if needed
          |
          v
Confirm exact change
          |
          v
Commit consistent state + audit
          |
          v
Notify, handle sessions, and verify outcome
~~~

**Mandatory rule:** failing any check must **halt the change**. Never let a system error, reauthentication timeout, or mid-flow cancellation turn into a successful change.

### 4.1. Binding Reauthentication to Exact Intent

One step-up performed for **"Add backup key A"** must never silently authorize **"Remove primary key B."** Services should bind change authorization to:

- Exact **account and tenant**.
- **Operation type**: add, replace, remove, or change recovery.
- **Target object**: credential ID / device / channel being changed.
- **Timestamp, request ID/nonce, unused state**.
- Conditions on **authentication level, role, risk**, and user confirmation.

Accepting client-submitted `reauthenticated=true` or allowing all MFA management actions for an extended period after one reauthentication is insufficient.

## 5. Policy Matrix by Change Type

| Operation | Pre-Change Evidence | Specific Check Needed | Post-Change Decision |
| --- | --- | --- | --- |
| **Add backup authenticator** | Reauth via trusted factor at sufficient level | Prove new authenticator, right account | Bind new; notify, save audit |
| **Replace authenticator while old remains** | Reauth with existing factor | Enroll/test new before revoking old | Controlled transition |
| **Remove authenticator while backup remains** | Sufficient reauth and removal rights | Identify exact credential to remove | Revoke credential, check remaining options |
| **Remove final factor** | High-assurance proof per policy | Evaluate lockout/downgrade consequences | May block or require enrolling replacement first |
| **Change recovery email/phone** | Strong appropriate reauth | Verify new channel, control old channel | Notify and manage endpoint-change risk |
| **Reset due to losing all factors** | Cannot demand lost factor | Independent recovery verification, special controls | Revoke old, enroll new, review sessions |
| **Replace admin key** | Sufficiently assured step-up and approved authority | May need second-person/device-management approval | Audit and block weak fallbacks |

This matrix is a **design framework**. Exact requirements must follow risk policies, applicable authentication standards, and practical recoverability—do not treat this table as mandatory rules for every service.

## 6. Adding an Authenticator: Do Not Verify Only the New Device

Suppose a user has a password and TOTP, and wants to add a passkey.

**Safe workflow:**

1. Identify the account and recognize the **"Add passkey"** request.
2. Require **reauthentication with an existing sufficiently strong method** if the session does not meet policy.
3. Issue an enrollment request with a **fresh challenge, expiry, and account binding**.
4. Authenticator creates the credential; RP validates registration data per WebAuthn including challenge, RP ID/origin, UP/UV, and matching policy.
5. Only when both **authority to enroll** and **new credential proof** pass, write the credential as active.
6. Notify pre-registered channels, write audit, and display updated authenticator list.

~~~text
Reauthentication succeeds
          |
          v
New enrollment request (pending)
          |
          v
Authenticator generates proof
          |
          v
Verifier checks and binds exact account
          |
          +-- FAIL --> Cancel/close pending; grant no access
          |
          +-- PASS --> Active; audit + notify
~~~

**Never treat a "Passkey created" UI screen as final proof** if the server has not confirmed the new credential was properly bound. Even an attacker's key can produce valid signatures; prior reauthentication helps confirm **authority to add the key**.

### 6.1. With TOTP, the Seed Is a Secret Requiring Protection

When adding a TOTP app:

- Generate a **new seed** per enrollment request; protect setup QR/URI.
- Issue seeds only inside **valid enrollment sessions**, never into logs or support tools.
- Require a verification code from the seed before enabling active state.
- Enforce attempt limits, expire pending requests, and never reuse suspected-exposed seeds.
- When multiple TOTP authenticators exist, manage **per-authenticator bindings and states**, preventing A's code from activating B.

A valid TOTP code proves ability to generate/receive codes from the seed, **not that only one physical device holds the seed**.

## 7. Replacing an Authenticator While the Old Method Remains

Device replacement is recommended to follow **"verify requester -> enroll new -> test new -> revoke old"** whenever circumstances allow.

~~~text
Auth A is active
        |
        v
Reauth with A or another sufficiently strong method
        |
        v
Enroll Auth B in pending state
        |
        v
Verify B actually works
       / \
    FAIL PASS
     |    |
     v    v
  Keep A  Activate B
             |
             v
       Revoke A per request
       and transition policy
             |
             v
       Verify final state
~~~

This sequence reduces the risk of **accidentally locking out the user** when the new authenticator does not yet work.

### 7.1. Exception: Old Factor May Be Compromised

If signs show Auth A's seed leaked or it was lost and untrusted, do not keep using it for reauthentication solely "by the book." Follow an appropriate **incident/recovery workflow**: use another enrolled method or verify the account owner via an independent mechanism, then revoke A and handle sessions.

**No single order fits every incident.** For routine device upgrades, test B before deleting A; for compromised factors, **prioritize stopping unauthorized use of A** alongside controlled recovery.

### 7.2. Verifying the Target Being Replaced

If a user has three security keys, the UI must help distinguish which key is being replaced using labels, enrollment dates, and trustworthy metadata when available. User-assigned names are **management labels**, not unique hardware proof.

A "Replace key A with B" request must pinpoint **credential A**, avoiding accidentally revoking key C because two keys share similar names.

## 8. Removing an Authenticator: Protecting Sign-In-Reducing Actions

Removing a factor may be:

- Cleaning up a lost device.
- Retiring an unused method.
- Migrating from typed OTPs to stronger passkeys.
- Downgrading an account by removing a mandatory method.
- An attacker stripping away defense layers.

Hence, **the "Delete" button is a checkpoint for reauth, authorization, and impact**.

### 8.1. Safe Removal Workflow

1. Identify the exact **account/tenant** and target credential.
2. Confirm the requester **is authorized to manage** that credential.
3. Require sufficient reauth/step-up, avoiding verification solely via the suspected-compromised method itself.
4. Clearly display: **"You are about to remove security key X from account Y."**
5. Check **minimum policy**: after removal, do valid sign-in/recovery methods remain?
6. Invalidate the credential consistently, blocking new logins with the removed credential.
7. Notify, audit, and evaluate issued sessions/trusted devices.

**Deleting a device label in the UI is insufficient** if the verifier still accepts assertions from the old credential.

### 8.2. Removing the Final Factor

Removing **the final authenticator** requires special safeguards. Systems must avoid two extremes:

- **Allowing unrestricted deletion:** the account downgrades to password-only or weak recovery outside policy.
- **Permanent lockout:** users losing a device have no valid recovery path.

Appropriate designs may require **enrolling a replacement method prior to removal**, or routing to **managed recovery** with strong proof when the user can no longer use the old factor.

Never turn an "Are you sure you want to delete?" prompt into **the sole security barrier**.

## 9. Changing Email, Phone Number, and Recovery Codes Also Requires Reauthentication

Email or phone numbers may serve only as **contact channels**, not independent MFA factors. Yet if used for password resets, backup codes, or re-issuing authenticators, **altering them can equal granting future access**.

Example: an attacker hijacks a session, swaps the recovery email to their own, and waits to use "Forgot Password." The user keeps signing in via MFA normally today, yet the attacker created a **future account takeover path**.

To mitigate risk:

- Reauth/step-up prior to changing recovery details at the required assurance level.
- Verify control of **the new destination** through a proper flow.
- Alert **the old channel** if still trusted; never use a newly entered email as sole verification proof.
- Consider keeping a **pending** state or extra controls for high-risk changes.
- Provide a way to report changes not performed by the account owner and roll back/respond per policy.

**Viewing backup codes** or **issuing a new recovery code set** are also sensitive operations; if codes were viewed or copied illicitly, users cannot protect them merely by changing their password.

## 10. Losing All Factors: Reauthentication Cannot Rely on What Was Lost

Demanding "reauthenticate with the lost key" is a dead end. When no trusted old method remains, separate into a **recovery workflow** with sufficient assurance rather than silently skipping checks.

~~~text
User has no authenticator left
               |
               v
Recovery request logged with risk
               |
               v
Verify requester via independent trust
source and matching policy
          /            \
       Fail            Pass
         |               |
         v               v
   Deny / log      Approve recovery
                         |
                         v
                   Revoke old factors
                   if lost/leaked/suspected
                         |
                         v
                   Enroll new factor
                         |
                         v
                   Test + handle
                   sessions + audit
~~~

### 10.1. Alternative Trust Sources Must Match Risk

A low-risk pseudonymous service may use **backup authenticators or pre-issued recovery codes**. Enterprise systems may use **vetted identity sources, authorized managers, or key re-issuance workflows**. Privileged admin accounts may need **multi-person controls** or extra verification.

Never treat knowing **birth date, department name, or public email** as sufficient proof to remove strong MFA. At the same time, do not force legal ID documents on every account; verification levels must follow service requirements and applicable rules.

### 10.2. Helpdesk Must Not Be the Easiest Bypass

When support staff hold MFA-reset rights, require:

1. Defining **staff authority** and which accounts they may handle.
2. **Requester verification** workflows not relying solely on lookup-able details.
3. Recording **reason, approver, timestamp, revoked target, and new credential**.
4. Notifications via pre-registered channels and fraud reporting options.
5. Limits or monitoring on **repeated resets** and privileged accounts.

Recovery is **granting new sign-in rights**, not a customer service action free of security consequences.

## 11. Selecting Reauthentication Level Based on Risk

A consistent policy should evaluate at least:

| Signal | Example | Impact on Decision |
| --- | --- | --- |
| **Account sensitivity** | General account vs. administrator | May demand stronger authenticator / extra approval |
| **Change type** | Adding backup key vs. removing final MFA | Removal/recovery changes usually carry greater impact |
| **Most recent auth method** | Password, TOTP, UV-enabled security key | Accept or require step-up |
| **Session age** | Just authenticated vs. long-lived session | Whether a fresh verification step is required |
| **Device/session state** | Familiar, anomalous, or suspected-hijacked device | Escalate controls, suspend, or investigate |
| **Remaining recovery paths** | Backup key exists? Email trustworthy? | Prevent lockout or assurance downgrade |
| **Change source** | Official owner UI, API, helpdesk, IdP | Enforce corresponding permissions and proofs |

### 11.1. Never Infer AAL from Button Counts

Authentication frameworks such as NIST Digital Identity Guidelines distinguish multiple **Authentication Assurance Levels (AAL)**. Satisfying a level depends on **authenticator, protocol, secret protection, session, recovery, and processes**; high assurance cannot be claimed merely because a user typed an OTP or tapped push.

For policies requiring **phishing resistance**, typed OTPs and number-matching push **are not inherently equivalent** to properly verified WebAuthn/FIDO2. Yet using WebAuthn for reauth also **does not automatically bind a factor-change transaction**, unless the RP designs and checks request/operation binding properly.

## 12. Technical Security Flow: Preserving State and Preventing Cross-Changes

Consider "Remove credential A from account U":

~~~text
REQUEST_CREATED
      |
      v
POLICY_EVALUATED
      |
      v
REAUTH_REQUIRED / ALREADY_SATISFIED
      |
      v
REAUTH_VERIFIED FOR U + ACTION + TARGET A
      |
      v
USER_CONFIRMED EXACT CHANGE
      |
      v
COMMIT: REVOKE CREDENTIAL A
      |
      v
VERIFY + AUDIT + NOTIFY
~~~

If the user cancels, the challenge expires, or credential A changes state via another session, the operation must not complete solely due to a **reauthenticated flag**.

### 12.1. Verifier-Side Conditions

- Requests hold **unpredictable IDs, lifetimes, and non-reusable states**.
- Policy, account/tenant, action, and target credential are resolved **server-side**.
- Reauth/step-up presents proof **meeting policy and bound to the right request**, never a client-declared string.
- **CSRF, API authorization, and session checks** apply to every change endpoint, not just the main UI.
- Concurrency handling guarantees **no binding overwrites, no accidental deletions**, and one approval cannot authorize two requests.
- Report "complete" only once backend state is durably persisted and verifiable.

### 12.2. State Example — Not a Standard API

~~~yaml
change_request:
  id: "change-example-018"
  account_id: "<verified-account>"
  tenant: "<authorized-tenant>"
  action: "remove_authenticator"
  target_credential_ref: "<internal-credential-id>"
  policy: "strong-reauth-required"
  reauth_state: "pending"
  change_state: "not_committed"
  expires_at: "<server-timestamp>"
~~~

This is an **illustrative data model**. Never store session tokens, live OTPs, seeds, or private keys in freely accessible records. The verifier must enforce conditions itself without trusting client-sent fields as authority.

## 13. Risks with Passkeys, FIDO2, and Synced Credentials

With passkeys/WebAuthn, RPs typically store **credential ID, public key, and status**. Authenticators hold or manage private keys and sign challenges.

**When adding a passkey:**

- Verify **authority to add** via sufficiently strong reauth/step-up.
- Validate WebAuthn registration with exact challenge, RP ID/origin, and required UP/UV flags.
- Bind credential to **exact account/tenant**; prevent another admin session from altering bindings.

**When removing a passkey:**

- Reauth and verify the exact **target credential**.
- RP must **stop accepting the revoked credential** for new sign-ins.
- Consider revoking related sessions/tokens per risk scenario.

### 13.1. With Synced Passkeys, Where Do You Delete?

One passkey can sync across multiple devices under **the same credential**. Therefore:

| Action | Usual Effect | Must Not Assume |
| --- | --- | --- |
| **RP revokes credential** | All copies sharing that credential can no longer sign into that RP | Private key vanished from every device |
| **Delete passkey on one device** | Removes local copy / usability within that scope | RP deleted binding or other synced copies vanished |
| **Remove device from sync account** | Reduces/manages sync participation per provider | RP automatically revoked credentials |
| **Logout / revoke session** | Ends session rights per service mechanism | Credential can no longer perform fresh authentication |

If the goal is **removing a lost phone while keeping access on a tablet sharing that synced credential**, the RP usually lacks separate cryptographic proof to **revoke only one copy** while trusting the same credential on the other device. You may need to **enroll a new independent credential** and revoke the shared old credential.

## 14. TOTP, SMS, and Push During Factor Replacement

### 14.1. TOTP

When moving an OTP app to a new device, two scenarios arise:

- **Reusing/restoring old seed:** convenient, yet old devices or backups can still generate codes; cannot claim the old device is revoked while the seed works.
- **Enrolling new seed:** after verifying authority, generate new seed, verify code, then revoke old seed per policy. This cleanly separates the old device's rights in risk cases.

If the old seed is **suspected exposed**, handle as an incident; never use that seed as sole proof for factor-replacement authority.

### 14.2. SMS/Voice and Changing Numbers

Changing phone numbers is not just editing a data field. If the number receives OTPs or recovery codes, changing the destination can **transfer code-receiving control**. Require reauth, verify control of the new number, and assess SIM swap/hijacking risk—never treat phone numbers as legal identity proof.

### 14.3. Push

When replacing a push approval app:

1. Reauthenticate authority to change devices.
2. Enroll the **new push credential/device** via a suitable proof-of-control mechanism.
3. Test approving a request bound to the exact account/context.
4. Revoke the old device's binding as needed.

**Push tokens** only deliver notifications; they do not prove the user owns an enrolled authenticator. Delivered notifications or "Approve" buttons must never replace verifier-side protected response checks.

## 15. Notifications, Waiting Periods, and Responding to Anomalous Changes

Factor changes need **traceability and fraud detection**, not just UI gates.

| Event | What Notifications Should Clarify |
| --- | --- |
| Add new method | Account, method type, timestamp, how to report if not account owner |
| Remove credential | Which method was removed, which sign-in paths are affected |
| Change recovery channel | Appropriately masked old/new channels and steps if unintended |
| MFA reset via support | Which recovery request, time, official contact to dispute |
| Unauthorized change detected | Alert, lock/revoke status, guidance from a trusted device |

**Notifying channels known prior to the change** helps, especially when attackers control the new email/number. However, notifications **do not prove the user read them** and are not the sole protection mechanism.

High-risk changes may warrant **waiting periods or elevated approvals** per policy. No universal waiting period suits every action; balance fraud prevention against emergency recovery needs.

## 16. Post-Change Session Management

After reauthentication and factor changes, decide how to handle **previously issued sessions**.

~~~text
Previously issued Session S
              |
              v
      Add/remove/replace factor
              |
              v
      Signs of compromise?
        /             \
      No               Yes
       |                |
       v                v
  Apply suitable    Revoke sessions/tokens,
  session policy    review devices and
                    related privileges
~~~

Consider:

- During routine authenticator replacement, should **certain sessions reauthenticate** for sensitive actions?
- When account takeover is suspected, should **all sessions log out** and refresh tokens revoke?
- Do **trusted-device cookies** let users skip MFA after a strong method was removed?
- Do **admin accounts, API tokens, or federated app sessions** need separate handling?

**Revoking credentials != revoking sessions.** Deleting a passkey from the login list may not immediately affect prior cookies unless the service actively applies session management policies.

## 17. Evidence and Auditing: Record Enough to Investigate Without Leaking Secrets

An authenticator management event should carry reference fields:

| Info | Reason to Log | Security Boundary |
| --- | --- | --- |
| Account/tenant, actor, and permissions | Identify who managed whose factors | Restrict viewing of identity data |
| Change type and credential reference | Track which object was added, replaced, or removed | Never store private keys or seeds |
| Timestamp, request ID, status | Investigate replays and concurrent operations | Never store reusable tokens |
| Reauth/step-up method satisfied | Prove pre-change safeguards passed | Never log live OTPs, passwords, raw biometrics |
| New-method check outcome | Prove enrollment finished | Store outcome and reference only |
| Actions on sessions/trusted devices | Know if old rights remain | Never print session tokens |
| Notifications and recovery handling | Traceability/response | Store purpose-limited data only |

**Never log merely "MFA changed = success."** Record **which factor**, **why allowed**, **proven how**, **which account**, and **current access status**.

## 18. Analysis Scenarios

### Scenario A — Session Hijacked to Add Passkey

A user signed in the day before. An attacker uses the session cookie to open security settings and add a passkey. The service checks only for an active session and allows it.

**Weakness:** missing recent-auth/step-up for creating a **persistent login path**.

**Remediation:** require strong reauth before enrollment; bind challenges to account/action; send change alerts; provide mechanisms to revoke new credentials and sessions on anomaly.

### Scenario B — Changing TOTP Phone While Leaving Old Seed Active

A user registers the same TOTP seed on a new phone and deletes the app on the old phone. The service cannot distinguish the two seed copies.

**Weakness:** deleting the app on the old device **does not guarantee** copies of the seed disappeared everywhere.

**Remediation:** to revoke the old device's capability, use a **new seed**, verify the new device, and revoke the old seed; treat suspected leaks per runbook.

### Scenario C — Removing Final Factor Downgrades Security

An admin account requires a FIDO2 key. The user clicks "Remove final key," the system asks only for the password, and switches the account to password-only login.

**Weakness:** the new setup **no longer satisfies account policy**, despite an extra prompt.

**Remediation:** require a policy-compliant replacement key prior to removal, or approved/audited privileged recovery. Never let a password alone downgrade mandatory rules.

### Scenario D — Changing Recovery Email Before Account Takeover

An attacker uses a stolen session to swap the recovery email and waits to trigger password/MFA reset. The owner keeps signing in normally and does not notice immediately.

**Weakness:** the system treated recovery email as low-sensitivity profile data.

**Remediation:** strong reauth, new-address verification, alerts to old channel, anomaly detection, and risk-based effective timing.

## 19. Test Matrix in Authorized Environments

Tests use **authorized lab accounts, devices, and services**, never trying to alter someone else's factors.

| ID | Scenario | Outcome to Verify |
| --- | --- | --- |
| **T1** | Adding authenticator from stale session failing recent-auth | Prompted for reauth or denied |
| **T2** | Reauth passed yet new device unproven | New credential remains pending; cannot sign in |
| **T3** | New authenticator proven yet lacks account-edit rights | No binding created |
| **T4** | Reauth for adding A reused to delete B | Mismatched action/target approval rejected |
| **T5** | Enrolling new TOTP with wrong/expired code | Not active; attempt limits enforced |
| **T6** | WebAuthn registration with wrong challenge or RP/origin | Rejected and credential not saved |
| **T7** | Attempting to remove final factor below policy | Blocked or requires approved replacement/recovery |
| **T8** | Removing one credential while another strong method remains | Only target credential revoked; others preserved |
| **T9** | Two concurrent MFA-change requests | Reauth not shared unconditionally; no corrupted state |
| **T10** | Reusing consumed/expired reauth request | Rejected |
| **T11** | Changing recovery phone/email without step-up | Destination unchanged |
| **T12** | Valid recovery channel change | New channel verified; old channel appropriately alerted |
| **T13** | User loses all factors | Enters only approved recovery, audited |
| **T14** | Under-privileged helpdesk attempts resetting admin MFA | Reset denied |
| **T15** | Passkey revoked at RP post-reauth | RP rejects old credential even if copy stays on device |
| **T16** | Synced passkey deleted on one device | Does not assume RP or other copies were revoked |
| **T17** | Suspected hijacked session after removing unfamiliar authenticator | Related sessions/tokens checked and revoked |
| **T18** | Client calls MFA management API directly bypassing UI | API still enforces permissions, reauth, and binding |
| **T19** | Cancelled mid-way after reauth | Incomplete sensitive change not committed |
| **T20** | Testing permissions across same email in two tenants | Cannot add/remove factors cross-tenant |

### 19.1. Invariants to Uphold

- **Insufficient reauth proof per policy** -> no factor change.
- **No account/tenant management rights** -> no add, replace, or remove.
- **New device not yet proven working** -> credential not moved to active.
- **Reauth for operation A** -> never automatically authorizes operation B.
- **Removing a factor** -> verifier genuinely rejects revoked credential.
- **No mandatory method remaining** -> never auto-downgrade below policy.
- **Recovery path** -> never an unverified, unaudited bypass.
- **Credential handled** -> still evaluate sessions/tokens separately.

## 20. Checklist for Designers and Operators

### Before Change

- [ ] Classify action: add, replace, remove, change recovery, or reset due to lost factors.
- [ ] Identify account/tenant, operation rights, and **target authenticator**.
- [ ] Assess risk, latest auth strength, and reauth/step-up needs.
- [ ] Never use a factor **suspected compromised** as sole proof.
- [ ] Maintain managed recovery paths if users cannot use old factors.

### During Change

- [ ] Bind reauth proof to account/action/target/request and expiry.
- [ ] Verifier checks server-side; never trust client-declared success flags.
- [ ] New method is **tested and proven** prior to activation.
- [ ] Concurrency, replay, CSRF, and mid-flow cancellation are safely handled.
- [ ] Never remove final factor or lower MFA requirements accidentally.

### After Change

- [ ] Confirm new/old credential state accurately at verifier.
- [ ] Update method inventory and alert account owner.
- [ ] Evaluate session/trusted-device revocation when risk demands.
- [ ] Write audit sufficient for investigation without secrets, keys, OTPs, or tokens.
- [ ] Handle cases when the owner reports **"Not me."**

## 21. Applied Exercises

**Exercise 1 — Change analysis:** For an account with two FIDO2 keys, design a flow removing one key, including reauthentication, choosing the right credential, confirming a backup key remains, and post-removal verification.

**Exercise 2 — Replacing TOTP:** A user still has their old phone and wants to move to a new phone. Build a workflow for rotating seeds, verifying codes on the new phone, revoking the old seed, and reviewing active sessions.

**Exercise 3 — Recovery when all factors are lost:** Describe options for general accounts and admin accounts; explain why an unprotected email request cannot serve as a universal approach.

**Exercise 4 — Step-up boundaries:** Valid reauth for "Add passkey A" is replayed to try "Change recovery email B." Identify the binding attributes and states that must make that attempt fail.

**Exercise 5 — Final removal conditions:** An account requires at least one phishing-resistant authenticator. A user wants to delete the last credential. Propose UX messaging, block/replace policy, and valid recovery paths.

**Exercise 6 — Multi-tenant testing:** One person has two accounts with the same email across two organizations. Write a test case ensuring adding a key in organization X does not affect credentials in organization Y.

**Exercise 7 — Incident record:** Draft a hypothetical record when an unfamiliar passkey is added from a hijacked session, covering evidence, credential scope, sessions/tokens, revocation, alerts, and closure criteria.

## 22. Self-Check Questions

**Q:** A user already signed in with MFA; why must they still reauthenticate when adding a new key?

**A:** The session may be stale or hijacked. Adding a key grants future login rights, so sufficiently strong and recent authentication proof per policy is required.

**Q:** Does valid new passkey registration automatically prove the enrollee owns the account?

**A:** No. It proves protocol-level creation/control of the new credential; the system must still verify **authority to bind** that credential to the right account.

**Q:** Can one reauth authorize all factor-management actions for many hours?

**A:** Do not allow by default. Enforce expiration and **account/action/target binding** per risk, preventing approval for operation A from covering operation B.

**Q:** When an old key is lost, is demanding reauth with that exact key reasonable?

**A:** No. A backup authenticator or independent recovery workflow with requester verification and auditing must exist.

**Q:** Why is changing the password alone insufficient once an unfamiliar passkey was enrolled?

**A:** The WebAuthn credential can keep signing in via the RP-accepted public key. You must **revoke the unfamiliar credential**, handle sessions, and investigate the unauthorized enrollment path.

**Q:** Does deleting a passkey from a phone mean the service stops accepting it?

**A:** Not by default. Deleting a local copy on one device differs from **revoking the credential at the RP**; synced passkeys may still work on other devices.

**Q:** Should changing a recovery email be protected nearly as strongly as changing a sign-in factor?

**A:** Equivalent protection may be needed depending on risk, as that email can be used to **re-issue factors or reset access**. Require reauth, verify the new email, and alert the old channel properly.

**Q:** Does revoking a credential guarantee old sessions have expired?

**A:** No. Credentials and sessions have separate lifecycles. During incidents or high-risk changes, evaluate and revoke sessions/tokens per policy.

**Q:** If the UI re-prompts for a password, is deleting an admin's final FIDO2 key safe?

**A:** No if deletion leaves the account **no longer satisfying mandatory authentication policy**. Require a sufficiently strong replacement authenticator or controlled special recovery/approval.

## 23. Summary

Adding, replacing, and removing sensitive authenticators must be protected as **actions altering future access rights**. A complete workflow includes:

1. **Identify exact action and target:** account/tenant, change type, credential, or recovery channel.
2. **Risk-based reauthentication/step-up:** grounded in method, most recent auth time, and session state.
3. **Protect bindings:** approvals scoped to exact request/action/target, unexpired, and non-reusable.
4. **Verify new methods** prior to activation; never carelessly revoke old methods before a valid path continues.
5. **No assurance downgrade below policy** when removing final factors or recovering accounts.
6. **Verify final outcome**, manage sessions/tokens, send alerts, and record secret-free evidence.

**Remember:** **A signed-in session is not a permanent license to change MFA.** Reauthentication proves the requester's authority; verifying the new authenticator proves the new method works; action confirmation and binding prevent misbinding or abuse. When old factors are lost, use **managed recovery** rather than silently dropping verification. Consider a change complete only when **credential state, authentication policy, sessions, and auditing** are all properly handled.
