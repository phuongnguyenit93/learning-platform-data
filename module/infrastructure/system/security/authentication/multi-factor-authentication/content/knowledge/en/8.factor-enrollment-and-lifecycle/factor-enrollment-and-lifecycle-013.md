# Rotating Secrets, Keys, and Enrollment Data Upon Suspected Exposure

## 1. Why Can't You Just "Change the Password" When MFA Has an Incident?

A user suspects their TOTP code generator app's data was copied, or their phone holding a passkey was just lost. They change their account password and resume work. Yet if **the TOTP secret was exposed**, someone else can still generate valid future codes; if **the FIDO2 credential or sign-in session** was compromised, changing the password does not necessarily invalidate them.

This is the problem of **authenticator rotation and revocation** upon suspected exposure. It is not just generating a new secret, but **transitioning authentication authority from an untrusted state to a verified new factor**, while protecting the account owner from takeover via recovery paths.

This lesson sits in the **Factor Enrollment and Lifecycle** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. The principles below apply to **general system security**, independent of programming languages or specific products.

> **Core principle:** When a factor is suspected exposed, evaluate **which secrets/keys are no longer trustworthy**, **who currently controls the account**, **which factors and sessions must be revoked**, and **how to bind the new factor to the right person**. Replacing cryptographic material while leaving weak recovery paths or hijacked sessions intact does not resolve the incident.

## 2. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish **rotation**, **replacement**, **revocation**, **re-enrollment**, **recovery**, and **session invalidation**.
2. Identify when to rotate **TOTP/HOTP secrets**, replace **FIDO2/passkey credentials**, refresh **push app keys**, or update **phone numbers and recovery codes**.
3. Evaluate differences between **evidence exposure**, **lost device**, **sync account compromise**, and **anomalous alerts alone**.
4. Design the sequence **detect -> contain -> verify identity -> issue new -> verify -> revoke -> post-check**.
5. Avoid using the suspected-compromised factor itself as **sole proof** to issue a new factor.
6. Understand why **changing a TOTP secret** differs from **generating a new TOTP code**, and **replacing a passkey** is not merely editing a server-side public key.
7. Handle **existing sessions/tokens**, backup methods, synced devices, and independent notifications.
8. Build a test checklist proving old factors are truly invalidated rather than just displaying "Removed."

## 3. Operation Glossary: Change What, and For What Purpose?

| Operation | Meaning | Example |
|---|---|---|
| **Rotation** | Generate a new secret/key replacing the old secret/key | Replacing a TOTP seed with a new secret |
| **Replacement** | Enroll a new factor and end permission to use the old factor | Adding a new FIDO2 security key then revoking the lost key |
| **Revocation** | Make the verifier reject old authentication material | Disabling a suspected-exposed credential ID |
| **Re-enrollment** | Perform the ceremony binding a factor to an account | Creating a new WebAuthn credential against a challenge |
| **Recovery** | Prove account ownership when no trusted sign-in factors remain | Support workflow checking identity and approving re-issuance |
| **Session invalidation** | Revoke/require reauthentication for active sessions or tokens | Signing out unfamiliar devices and revoking refresh tokens |
| **Reset** | Generic term; **does not specify which security action** | A "Reset MFA" button must be defined concretely |

**Do not confuse material with evidence:**

- **TOTP secret:** long-term secret generating many OTPs over time. When the secret leaks, waiting for one six-digit code to expire **does not** resolve the risk.
- **Current OTP:** short-lived code; waiting for the next code is not TOTP secret rotation.
- **HOTP secret/counter:** long-term secret and counter; incrementing or syncing the counter **does not** fix an exposed secret.
- **Passkey/FIDO2 credential:** association of **credential ID – public key at RP – private key used by authenticator**. Replacing a credential usually requires **creating a new key pair/credential**, rather than editing the public key string in a profile.
- **Recovery phone/email:** contact address and challenge routing method, not inherently a cryptographic key; changing them **alters access/recovery paths** and remains a critical security event.
- **Recovery codes:** single-use or policy-backed backup secrets requiring revocation/regeneration upon copying risk.

## 4. Incident Detection: Suspected Exposure Does Not Always Mean Confirmed Takeover

The signals below should trigger **risk evaluation**, though they do not always prove an attacker succeeded.

| Signal | Hypothesis to Check | Initial Response |
|---|---|---|
| TOTP setup QR screenshot appears in uncontrolled location | TOTP secret may have been copied | Suspend old secret, require verification, issue another secret |
| Phone holding passkey lost | Device, sessions, or synced keys may be abused | Protect device, sessions, credentials, and sync account |
| Security key lost | Someone else may physically hold the authenticator | Evaluate UP/UV/PIN, revoke affected credentials per risk |
| Passkey sync account reports unfamiliar sign-in | New device may have been added or key copy exposed | Secure sync account and audit credentials/devices |
| "Add MFA" request denied by account owner | Attacker may have hijacked session or recovery | Lock enrollment flow, inspect all factors and sessions |
| Phone suddenly loses signal alongside SIM-change alert | Possible SIM swap/port-out, or carrier outage | Verify via official carrier channel and secure SMS-dependent accounts |
| Recovery codes placed in documents / shared improperly | May have been copied | Revoke code set and issue another via trusted workflow |
| Repeated wrong OTPs or unfamiliar pushes | Phishing, guessing, MFA fatigue; not necessarily leaked secret | Rate-limit, alert, inspect logs and context |

### When Is Immediate Containment Needed?

Prioritize **immediate revocation/blocking** when trustworthy evidence shows a usable factor is controlled by someone else, or account privileges are very high and misuse impact exceeds tolerance. For unclear signals, still **protect sessions and sensitive actions** while verifying.

Never keep trusting a **confirmed-exposed** secret out of fear of locking users out. Conversely, never treat every legitimate phone upgrade as an attacker and lock users out permanently with no resolution path.

## 5. Threat Model and Inventory Scope

~~~mermaid
flowchart TD
    A["Suspected exposure event"] --> B{"Which objects may no longer be trusted?"}
    B --> C["TOTP/HOTP secrets, recovery codes"]
    B --> D["Key/passkey or device"]
    B --> E["OTP/push-receiving number/app"]
    B --> F["Sessions/tokens or account recovery"]
    C --> G["Block old authenticator + issue new material"]
    D --> G
    E --> G
    F --> H["Revoke sessions/tokens + protect recovery channels"]
    G --> I["Verify account owner + control new binding"]
    H --> I
    I --> J["Test new factor, confirm old rejected"]
    J --> K["Audit, notify, monitor"]
~~~

**Trust boundaries:**

- **User <-> factor issuance system:** verify the person requesting an authenticator change genuinely holds account management rights.
- **Device/authenticator <-> verifier:** prove control of **new material** prior to activation.
- **IdP <-> applications/RPs:** revoking MFA at the IdP **does not automatically** revoke every session or token at applications.
- **Service <-> sync account / carrier:** one system does not directly control every passkey copy or phone-number reassignment elsewhere.
- **Helpdesk <-> user:** support can become a bypass if asking only easy-to-find info or sending codes to newly self-declared addresses.

Investigation scope must cover **four object groups**: (1) account and privileges, (2) enrolled authenticators, (3) active sessions/tokens, and (4) recovery channels and details.

## 6. General Workflow: Contain First, Bind New with Verification

~~~mermaid
stateDiagram-v2
    [*] --> Suspected: Receive suspected exposure alert
    Suspected --> Contained: Block or restrict per risk
    Contained --> IdentityVerified: Verify right account owner
    IdentityVerified --> NewPending: Create pending replacement factor
    NewPending --> NewVerified: Prove control of new factor
    NewVerified --> OldRevoked: Activate new / revoke old per policy
    OldRevoked --> Audited: Check sessions, privileges, and post-check
    Audited --> [*]
    NewPending --> Cancelled: Expired / proof failed
    Cancelled --> Contained
~~~

This is a **business state diagram**, not imposing one rigid sequence on every incident.

**Critical exception:** if the old authenticator is **confirmed exposed**, **revoke or block its use immediately upon detection**, even before a replacement factor exists. "Add new then delete old" suits only situations where the old factor **remains trustworthy** or transition risk is explicitly accepted. Never let an implicit "overlap period" drag on just to avoid friction.

### Execution Steps

1. **Intake and triage:** record timestamp, account, factor type, signal source, risk level, and owner.
2. **Contain:** suspend the suspected factor; restrict sensitive operations; terminate suspicious sessions/tokens; lock the account until verified if needed.
3. **Re-verify authorized owner:** use **another still-trusted factor**; if none remain, apply controlled account recovery—never use the suspected factor as sole proof.
4. **Issue new material in a trusted environment:** generate protected new secret/credential; never reuse old seeds or clone suspected credentials.
5. **Prove control of new factor:** valid TOTP/HOTP code from new seed, valid WebAuthn challenge, OOB device binding code, or channel check per factor type.
6. **Safe state transition:** activate only if request matches exact account, is unexpired, unused, authorized, and within attempt limits.
7. **Revoke/reconcile:** inspect all old factor records, copies, and backup paths. Never treat "UI delete" as verifier-side revocation proof.
8. **Post-check and notify:** negative-test old factor, test new login, check sessions/tokens, send independent notification, and monitor anomalies.

During an active incident, some steps must run **in parallel** (e.g., contacting the carrier, locking the account, and revoking sessions); list numbers do not imply waiting for the prior step to finish before starting emergency protective measures.

## 7. Rotating TOTP: Replace the Seed, Not Wait for the Code to Change

**TOTP** is computed from a **long-term shared secret** and time step per RFC 6238. Codes change quickly; however, if the seed leaks, anyone holding the seed **can compute future codes**.

### When QR or Seed Exposure Is Suspected

1. **Flag the old TOTP authenticator as suspected compromised.** If strong signs exist or the account is sensitive, block immediately per policy.
2. **Verify the requester** using an independent still-trusted factor or approved recovery.
3. **Generate a completely new TOTP seed** from a cryptographic random source; never reuse the old secret or treat "the current six-digit code" as a seed.
4. Display/deliver the seed over a protected enrollment channel; **never put QR or seed into logs, emails, analytics, or support notes**.
5. Place the new record in `pending` state; require the user to enter a TOTP code **generated from the new seed**.
6. Verifier validates the code, finite clock-skew window, enrollment expiry, attempt limit, and unused status.
7. **Activate the new one and ensure the old seed is no longer accepted**. If the old seed was exposed, block the old one early rather than waiting while risk persists.
8. Revoke suspicious sessions, inspect other authenticators, and send an independent notification.

~~~text
Before incident:
  Account A -> TOTP-S1 (active, suspected exposed)
After containment:
  TOTP-S1 -> revoked or blocked
Replacement enrollment:
  TOTP-S2 (new random seed, pending)
  User enters code from S2 -> verifier checks -> verified
After confirmation:
  TOTP-S2 -> active
  TOTP-S1 -> remains revoked, strictly never restored
~~~

**Mistakes to avoid:**

- Waiting 30 seconds for another OTP and claiming the "key was changed."
- Generating a new seed while still accepting the old seed due to server sync gaps.
- Allowing **one successfully accepted TOTP code** to be reused within the time window.
- Adding a new seed to **the same hijacked session** without reauthenticating.
- Merely removing the QR from screen: anyone who copied the seed can keep using it if the verifier still accepts it.

**Decisive test:** post-revocation, codes generated from `S1` must **fail to sign in**; codes from `S2` work only after successful enrollment and still obey single-use/attempt-limit policies.

## 8. HOTP: Changing Secrets vs. Synchronizing Counters

HOTP uses a **shared secret** and a **counter** per RFC 4226. When a device advances codes out of sync, the verifier may need to resynchronize the counter within a finite window.

**However, if the HOTP secret is suspected exposed:**

- **Incrementing or resynchronizing the counter is not rotation**; anyone holding the secret can still compute values for matching counters.
- **Revoke the old secret/credential**, generate and bind a new seed through a trusted workflow.
- Verify the first code from the new seed/counter, managing finite sync bounds and rate limiting.
- Ensure old counters cannot validate codes from the revoked authenticator.
- For hardware lacking secure re-seeding, you may need to **replace the entire token**; never force manual secret entry over unprotected channels.

Distinguish **counter drift** (operational issue fixable via sync) from **secret exposure** (trust issue requiring secret/device replacement). Both show failing code symptoms yet demand completely different actions.

## 9. Passkey/FIDO2: Create a New Credential, Revoke the Old Credential

With WebAuthn, the RP typically holds **credential ID and public key**, while the authenticator uses its **private key** to sign login challenges. When a device is lost or key compromise is suspected, the standard action is **enrolling a new credential/key pair and revoking the affected credential at the RP**.

### Passkey / Security Key Replacement Workflow

1. Identify **which credential is affected**: credential ID, authenticator type, enrollment date, and devices/copies if authorized data exists.
2. If unauthorized use is possible, **block logins using the suspected credential** or restrict the account without waiting for a replacement key.
3. Verify the account owner using another trusted authenticator or account recovery.
4. Run a **new WebAuthn registration ceremony**: fresh challenge, valid origin/RP ID, validate registration output, and User Verification (UV) flag per policy.
5. Save the **new credential ID and public key** to the right account; never "rename" the old credential's public key into the new one.
6. Optionally require a **test authentication** with the new credential before treating it as ready, especially during controlled replacement.
7. Revoke the old credential at the RP, verifying that an authentication assertion signed by the old key **is rejected**, even when cryptographically valid.
8. Review pre-incident sessions/tokens, devices, and recovery paths, then send notifications.

**There is no universal concept of "updating the private key at the RP."** The RP does not own the private key to rotate directly; new passkeys are normally created via a fresh registration ceremony.

### Device-Bound vs. Synced Passkeys

| Credential Type | Risk on Device Loss | Handling Direction |
|---|---|---|
| **Device-bound** | Key may reside on lost device/security key | Revoke corresponding credential at RP; enroll new credential with trusted device |
| **Synced passkey** | One credential may be backed up/synced across devices | Inspect **sync account**, authorized devices, RP credentials, and recovery flows |
| **Credential on shared device** | Others may control session, PIN, or activation environment | Evaluate UP/UV, sign out/revoke; never keep personal passkeys on shared profiles |

**Warning:** for synced passkeys, the RP may see only **one credential** and cannot revoke **solely the copy on the lost device** while keeping other copies of that credential working. When a copy is suspected compromised, you may have to **revoke that entire credential at the RP** and enroll a fresh credential. Platform "delete passkey from one device" features do not substitute for service-side revocation.

### Public Keys Are Not Secrets

Exposing a **public key** stored at the RP, without unauthorized profile tampering or private key exposure, **does not equal** credential compromise. Do not automatically revoke every passkey just because a log contains a public key: first determine whether private keys, enrollment privileges, sessions, or other sensitive data were actually exposed.

If the RP's credential store was tampered with, investigate **fraudulent public key addition/swapping**, not merely private key theft.

## 10. Biometrics, PINs, and Device Theft: What Should Be "Rotated"?

In standard WebAuthn/passkeys, **PINs or biometrics are checked locally** to unlock signing; the RP receives the signature/result and UV flag, **never raw fingerprint/face templates**.

When a device is lost, distinguish:

- **Device lost without PIN/UV exposed:** risk may be mitigated by user verification, yet credential revocation per policy, session protection, and sync account protection remain necessary.
- **Device lost and PIN shoulder-surfed:** whoever holds the device can pass UV with the PIN; urgency is higher.
- **Device deeply tampered with:** keys or sessions may be abused per real device capabilities; evaluate further instead of just changing PIN.
- **Biometric template leaked:** you cannot "change your face/fingerprint" like a password. Prioritize assessing where templates leaked, strengthen authenticator protection, and switch methods when needed.

**Changing a PIN does not automatically create a new WebAuthn credential**; **re-enrolling a fingerprint does not automatically revoke RP sessions**. When key/passkey abuse is suspected, handle credentials at the service per risk model.

For privileged accounts, UV requirements, hardware key protection, synced/device-bound assessment, and revocation policies must match access privileges.

## 11. Push/OOB Apps: Replacing Devices and Locking Side Channels

A push MFA app may bind to a device via dedicated keys or credentials. When a phone is suspected compromised, **sending a test push** does not prove the old device is safe.

Sound workflow:

1. Revoke or suspend the **suspected-exposed device's push enrollment**; block pending requests.
2. Verify the account owner using **another trusted factor** or recovery.
3. Enroll the app on the new device via a **pairing/binding workflow** with a short-lived challenge, protected channel, and proof of using the new key.
4. Never accept only "Device received push" or an `Approve` button to finish enrollment.
5. Verify the **new key/credential** and bind it to the exact account, device, and request.
6. Revoke the old key/endpoint and verify pushes to that endpoint cannot finish sign-in.
7. Throttle consecutive pushes to prevent MFA fatigue; alert new factor enrollment via an independent channel.

**Unlike TOTP:** push apps may hold device keys, notification tokens, and app sessions. Rotating a notification delivery token **does not necessarily** replace the device-bound authentication credential. Identify which component actually decides whether the verifier trusts a push reply.

## 12. SMS/Voice and Email: Changing Channels Is Not Rotating Cryptographic Keys

When SIM swap/port-out or recovery email compromise is suspected:

- **Changing SMS/voice number** updates enrollment details for that method; it is not rotating a cryptographic key equivalent to a passkey.
- **Receiving an OTP at the new number** proves only message receipt at that number, **not ownership of the existing account**.
- Changing the registered OOB number must be treated as **binding a new authenticator** with matching binding controls.
- When number hijacking is suspected, never route all alerts/recovery paths **solely to the potentially hijacked number**.
- For compromised email, secure the email account and its sessions; never use email links from a suspected-compromised mailbox as sole proof to bind new MFA.
- **Email codes are not accepted by NIST SP 800-63B-4 as OOB authentication**; email checks and certain recovery actions serve different purposes and do not qualify as compliant MFA.

Prioritize **PSTN-independent methods** and, where risk demands, **phishing-resistant** cryptographic authentication. SMS/voice helps more users than passwords alone, yet carries porting and phishing risks and is classified by NIST as a **restricted authenticator**.

### Legitimate Number Porting Scenarios

Users swapping SIM/eSIM or porting numbers can emit signals resembling fraud. Never assume every change is an attack. Verify events with providers via official channels, demand independent authentication when needed, and maintain clear support paths.

## 13. Recovery Codes: Replace the Entire Set Upon Suspected Copying

Backup code sets are normally issued to recover when primary devices are unavailable.

When set exposure is suspected:

1. Restrict or **revoke old codes** according to urgency.
2. Verify requester authority using another trusted factor or controlled recovery.
3. Generate a **new code set** via cryptographic randomness; never reuse old codes.
4. Deliver over a protected session/channel; avoid plaintext codes in emails or support logs.
5. Store codes securely and enforce **single-use per code**.
6. Invalidate **all old codes** when the new set replaces them; log audit and send independent notice.
7. Guide secure storage of the new set, avoiding a single copy on an easily lost device.

**Do not confuse backup codes with live login OTPs.** "Refreshing TOTP codes" does not revoke previously issued recovery codes; inventory them **separately**.

If a recovery code was used during the suspected-exposure window, investigate whether new authenticators, new passwords, or sessions were established via that path.

## 14. Sessions/Tokens: Rotating Factors Does Not Automatically End Old Access

Objects requiring separate attention:

| Object | What to Do When Factor Exposure Is Suspected? | Limitation |
|---|---|---|
| **IdP session** | Inventory, terminate, or force reauthentication of suspicious sessions | RPs may manage sessions independently |
| **App/RP session** | Revoke/logout via app mechanism; review timeouts and privileges | Locking IdP may not terminate RP sessions |
| **Access token** | Check lifetime, scope, and revocation mechanism | Self-contained tokens may survive until expiry if RP skips revocation checks |
| **Refresh token** | Revoke and inspect issued tokens | While valid, can keep minting access tokens |
| **Personal/API tokens** | Audit account-issued tokens; revoke if affected | May bypass MFA on each request |
| **Remembered / "trusted" devices** | Remove or re-evaluate trust state per risk | Distinct from passkey credentials |
| **Other backup factors** | Check if altered or newly enrolled | "Changing one MFA" does not audit all factors |

Example: an attacker uses a leaked TOTP to sign into an app and receives a long-lived cookie. Later the owner rotates the TOTP seed. If the app still honors the old cookie, the attacker can continue accessing **without entering an OTP**. That is why **factor rotation must pair with session containment**.

Data already exfiltrated before the incident cannot be retrieved solely by changing factors; coordinate access controls, device protection, access monitoring, and data-incident procedures.

## 15. When Can Transition Include an Overlap Period?

During **routine scheduled rotation with no exposure signs**, a brief overlap between old and new factors can keep users from locking themselves out, provided:

- Each factor has a distinct identifier/state and defined scope.
- Clear **expiration**, approver, and validity monitoring exist.
- Each factor is enrolled/verified through the proper workflow.
- The old factor is revoked after successfully testing the new factor.
- Notifications are sent and logins with the revoked factor are checked.

**During genuine suspected exposure**, the model differs: never leave the old factor active just to avoid inconvenience. If risk is high or evidence of exposure exists, **block the old one immediately**, accepting temporary lockout and controlled recovery. Where signals are unconfirmed, apply extra restrictions while investigating and deciding per policy.

| Case | Old Factor | New Factor | Safety Latch |
|---|---|---|---|
| Planned rotation; old factor still trusted | Bounded transition possible | Pending -> verified -> active | Ensure overlap never exceeds time limit |
| Clear TOTP seed leak | **Block/revoke early** | Issue new after verifying owner | Never reuse S1 even if codes still match |
| Security key lost, protected by PIN/UV | Evaluate then revoke per risk | Enroll another key/credential | Verify old logins are rejected |
| Passkey sync account hijacked | Secure sync account, block credential if affected | Create clean credential | Audit all copies and recovery |
| No trusted factor remains | Lock suspected path | Must go through account recovery | Never use suspected factor as sole verification |

## 16. Binding New Material: Never Let Attackers "Rotate MFA" for the Victim

**Replacing a factor** is a form of **enrolling a new authenticator**. The person making the replacement must prove both authority to do so and control of the new factor.

### Two Mandatory Gates

**Gate A – Authority Over the Account:**

- Reauthenticated at an appropriate level and recency?
- Is there an enrolled authenticator **not suspected exposed** to serve as proof?
- Otherwise, is there an **identity verification / recovery** workflow with accountable approval and auditing?
- Verified the true account owner, not just a newly self-declared email or phone number?

**Gate B – Verification of the New Factor:**

- TOTP/HOTP: code generated **from the new seed**?
- FIDO2: valid WebAuthn registration result and, when needed, a test assertion against a fresh challenge?
- Push: pairing and proof from **the new key**, matching the request?
- SMS/voice: verified receipt at the number, yet **never substituting that for Gate A**?
- Recovery codes: issued and single-use consumption managed per policy?

While `pending`, the new authenticator **must not be usable to sign in or change other factors**. Evidence is accepted only when matching the exact account and challenge, unexpired, unused, within attempt limits, and **atomically** marked complete.

### Independent Alerts

After binding a new authenticator, notify via a **mechanism independent of the binding transaction** per NIST guidance. Never alert solely to **the newly added number/app**, as that may be an attacker-controlled channel.

## 17. Losing All Factors: Cannot "Rotate" Before Verifying the Account Owner

If a user loses their primary key, backup phone, and recovery codes, the system has no trustworthy old factor for reauthentication. That is **account recovery**, not simply clicking "Change MFA."

Controls to consider:

1. **Identify the subject** commensurate with risk via vetted sources and official support channels.
2. **Never use easily found data** like birth date, employee ID, security questions, or a newly self-declared number as sole proof.
3. **Support authorization:** intake agent, approver, decision deadline, auditing, and alerts; privileged accounts may need dual approval.
4. **Scoped temporary path:** permits only actions required to enroll a new authenticator, time-limited and blocking privilege escalation.
5. **Verify the new factor** like a fresh enrollment, never attaching straight through without challenges.
6. **Revoke old factors** that were lost/suspected exposed; handle sessions and tokens per incident scope.
7. **Notify and post-check** so users spot unauthorized factor additions or account access.

Never let recovery convenience **lower the strength of all MFA**. If reliable verification is unavailable, **freeze changes** and escalate to a controlled workflow rather than immediately granting access to a potential impersonator.

## 18. Three Real-World Scenarios

### Scenario A — TOTP QR Photo Exposed During a Meeting

**Facts:** employee A had TOTP enabled; a publicly shared screen recording captured the QR image used to set up the authenticator.

**Analysis:** setup QRs can hold the **long-term secret**. If the QR belongs to the active factor, outsiders can generate future codes. Do not just delete the recording or wait 30 seconds for the OTP to change.

**Handling:** restrict account access and revoke the suspected-exposed TOTP; verify A via another method, issue a new seed, enter code from the new seed, enable the new factor, revoke everywhere the old seed was accepted; check unfamiliar logins/sessions, revoke if needed, notify, and preserve exposure evidence.

### Scenario B — Losing a Phone Containing a Synced Passkey

**Facts:** B loses their phone yet still has a laptop with the synced passkey. The sync account also shows an unfamiliar login alert.

**Analysis:** risk extends beyond the physical phone. Assess **lost device, sync account, credential copies, RP sessions, and recovery details**. One passkey sharing a credential across machines cannot always be revoked solely on the phone copy at the RP.

**Handling:** secure/lock device, verify sync account activity, revoke unfamiliar devices/sessions, consider revoking affected credentials at each RP, use a still-trusted device to enroll a new passkey, audit backups/recovery and anomalous actions.

### Scenario C — Helpdesk Spoofed to "Swap MFA"

**Facts:** C is an administrator using a FIDO2 key. Someone calls support claiming a lost key and asks to switch to a new SMS number.

**Analysis:** the caller can control the new number and pass SMS checks, yet that **does not prove they are C**. Helpdesk risks becoming a FIDO2 bypass.

**Handling:** never use the new number as sole proof; apply approved high-privilege account recovery, record audits/approvals, issue a new authenticator with appropriate UV and assurance, send independent alerts, revoke the suspected old key, and review sessions/tokens.

## 19. Auditing, Notifications, and Data Protection During Rotation

A rotation/recovery event needs enough trail to answer **who requested it, which conditions passed, what the system blocked, and whether the new factor actually works**.

| Event | Data Worth Storing | Never Store |
|---|---|---|
| Exposure report | Account ID, factor type, source/timestamp, risk level | OTPs, secrets, raw biometric data |
| Block/revoke decision | Credential/factor reference, timestamp, authorized actor | Private keys, TOTP seeds, or recovery codes |
| Reauthentication/recovery | Method, outcome, assurance level, approver | Single-use codes, unnecessary ID photos |
| New enrollment | Enrollment reference, factor type, time, status | TOTP QRs or private key material |
| Successful verification | New factor active, challenge expiry, and outcome | Full plaintext secret challenges |
| Session/token revocation | Type, scope, and revocation result | Raw access/refresh tokens |
| Independent notification | Channel, send time, reference ID | Unlimited reset links or secrets |
| Post-check | Old/new factor test results, exceptions, handler | Auth data unneeded for auditing |

**Never equate "alert sent" with "user received and confirmed."** For high-risk events, maintain policies for non-response tracking and proper notification channels without leaking account details to unauthorized parties.

Logs are also sensitive data: restrict viewers, enforce retention, and protect against unauthorized modification/deletion.

## 20. Security Acceptance Test Suite

Test only on **authorized accounts, devices, and systems**. Never send fake reset requests or guess MFA on others' real accounts.

| Test | Mandatory Outcome |
|---|---|
| Sign in with **revoked** TOTP seed | **Rejected**, even if code computes accurately |
| TOTP code from new seed while enrollment still `pending` | **Sign-in rejected** |
| Valid new TOTP code during unexpired enrollment | Transitions to `verified/active` once all conditions pass |
| Just-accepted TOTP code replayed | **Replay rejected** |
| Incrementing HOTP counter without changing exposed seed | **Never considered safe rotation** |
| Valid WebAuthn assertion signed by **revoked credential** | **Rejected** even though signature matches old key |
| WebAuthn registration from wrong origin/RP ID | Rejected |
| Policy mandates UV yet new credential lacks it | Must not activate per policy |
| Synced passkey revoked at RP | All copies of **that credential** rejected by RP |
| Hijacked session with no trusted factor left | Cannot self-add new MFA via cookie alone |
| New factor proves control yet requester lacks edit authority | Does not activate |
| User swaps numbers via OTP sent to new number | Never skips verifying authority over account |
| Old recovery codes after re-issuance | All revoked codes rejected |
| Expired or reused binding request | Cannot activate |
| Two concurrent responses for one binding request | At most one valid completion |
| Factor revoked yet suspicious RP session kept alive | Must be handled per incident policy; not marked done |
| After binding new factor | Notification sent via **independent channel**, not solely to new factor |
| Exported logs/audits | Contain no secrets, private keys, QRs, or backup codes |
| Legitimate user loses all factors | Trustworthy recovery exists; no unsupervised bypass |

**Incident closure criteria:** suspected factor **can no longer authenticate**, new factor **is verified and bound to the right owner**, sessions/tokens have been evaluated/handled, recovery paths suffered no assurance downgrade, and post-check evidence exists.

## 21. Exercises and Self-Assessment Questions

### Exercise 1 — Changing Codes vs. Changing Secrets?

Someone says: "TOTP changes codes every 30 seconds, so after a QR screenshot leaks you only need to wait one minute." Analyze why that claim is false; list the steps required for safe TOTP rotation.

### Exercise 2 — Revoking a Synced Passkey

An account has a passkey synced across three devices. One device is lost and the sync account looks suspicious. Distinguish **deleting the passkey locally**, **revoking the credential at the RP**, and **securing the sync account**. Propose a handling order.

### Exercise 3 — Weak Recovery Path

An employee has a strong security key yet helpdesk lets them reset MFA with a code sent to a newly self-declared number. Design two gates—**authority to modify account** and **control of new number**—and add auditing and notification controls.

### Exercise 4 — Session Surviving Rotation

After a user rotates a TOTP seed, the app still accepts a cookie issued during the suspected compromise window. Why doesn't rotation clear cookies automatically? Which session/token types must security inspect?

### Exercise 5 — Planned vs. Incident Rotation

Compare when old and new factors may coexist in parallel versus when **blocking the old one first** is required. Point out the risk of "always keeping the old one for 7 days for convenience."

### Exercise 6 — Proving Complete Remediation

You receive a report: "MFA reset completed successfully." Write at least six verification questions: were old secrets/credentials truly revoked, who received the new one, what happened to sessions/tokens, did recovery weaken, and do logs hold secrets?

### Review Questions

1. How does rotation differ from revocation?
2. Why doesn't TOTP code rotation make an exposed seed safe?
3. Does incrementing an HOTP counter substitute for changing the secret?
4. Does an RP own the private key to "edit a passkey"?
5. How do synced passkeys differ from device-bound ones in revocation workflows?
6. Does changing a device PIN automatically revoke WebAuthn credentials?
7. What right does receiving an OTP at a new number prove, and what does it fail to prove?
8. Why must recovery codes be inventoried separately?
9. Why must `pending` factors not be usable for login?
10. When an old factor is clearly exposed, should you always wait to issue a new one before revoking the old?
11. Why must a suspected-hijacked cookie never be sole proof to add MFA?
12. Does factor rotation terminate previously issued RP sessions/tokens?
13. Why must notifications go via an independent channel after adding a factor?
14. Which test proves an old credential is genuinely rejected?
15. What workflow is needed when all factors are lost instead of a simple reset?

**Suggested answers:** (1) generating replacement material vs. invalidating old material; (2) secret still generates future codes; (3) no; (4) no, RP only uses public key; (5) one credential may have multiple copies and sync account must be reviewed; (6) no; (7) receiving current messages, not proving prior account owner; (8) independent backup path; (9) insufficient proof; (10) no; (11) session hijacker could bind their own factor; (12) not automatically; (13) detect unauthorized enrollment; (14) using old evidence in test environment must be rejected; (15) account recovery with identity verification and approval.

## 22. Misconceptions to Avoid

| Claim | Reality |
|---|---|
| "TOTP changes codes automatically so no need to change the seed." | Exposed seeds can generate future codes |
| "Deleting the QR from email suffices to revoke TOTP." | Secret may have been copied; must revoke at verifier |
| "Incrementing the HOTP counter is rotation." | Counters do not replace secrets |
| "Changing password revokes all MFA factors." | Authenticators and sessions/tokens have separate lifecycles |
| "Changing public key in profile replaces a passkey." | Requires new credential and trusted binding ceremony |
| "Deleting passkey on phone invalidates all synced copies." | Depends on sync, RP credentials, and other copies |
| "If biometrics leak, just re-enroll the same fingerprint." | Biometrics cannot be rotated like passwords |
| "New number received valid SMS so that person owns the account." | Proves only current channel control |
| "Enabling new factor and keeping old indefinitely is safe." | Old path can remain an entry vector |
| "Revoking old factor logs out every app at once." | Sessions/tokens need separate handling |
| "Recovery is a support action needing no strong verification." | It is a path altering long-term access rights |
| "Seeing 'revoked' status means the verifier truly rejects it." | Must run negative auth tests across all relevant paths |

## 23. Summary

When an MFA factor is suspected exposed, the priority is **restoring trust**, not refreshing a UI or resending an OTP:

- **TOTP/HOTP:** replace **the root secret** if the seed leaks; new codes/counters do not fix old secrets.
- **FIDO2/passkey:** enroll a **new credential** and revoke the affected credential at the service; inspect synced keys, devices, UV, and account recovery too.
- **Push, SMS, email, recovery codes:** identify exactly which key/channel/code set was affected and protect the replacement workflow.
- **Account authority:** only a sufficiently verified person can add a new factor; proving control of a new factor **does not replace** proving account ownership.
- **Sessions and privileges:** revoking an authenticator **does not automatically** revoke sessions, API tokens, or copied data.
- **Post-check:** confirm **old is rejected, new works properly, independent notifications were sent**, and no weak fallback paths remain unhandled.

**A rotation is complete** when the system no longer trusts suspected-exposed material, trusts only the new factor validly bound to the right account, and has concrete verification evidence supporting that state.

## Official References

- [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding, replacing, revoking authenticators; independent notifications and account recovery.
- [NIST SP 800-63B-4 – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP/OOB, passkeys, secret protection, devices, and lifecycle.
- [RFC 6238 – TOTP](https://www.rfc-editor.org/rfc/rfc6238): secret, time step, and TOTP code acceptance rules.
- [RFC 4226 – HOTP](https://www.rfc-editor.org/rfc/rfc4226): secret, counter, attempt limits, and synchronization.
- [W3C – Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): WebAuthn registration/authentication, credentials, origin/RP ID, and signature verification.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor replacement, recovery, anti-bypass, and change alerts.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): synced/device-bound passkeys, cryptographic keys, and recovery experiences.
