# Options for Users Without Smartphones or Network Connectivity

## 1. The Problem: MFA Should Not Mean "Must Own a Smartphone"

An organization requires employees to enable multi-factor authentication (**MFA**) before accessing systems. The default sign-in flow sends approval prompts to a smartphone app. Yet some employees have only a basic feature phone, some own no phone at all, and others work in areas with no cellular coverage; factory operators may even use devices inside networks isolated from the Internet.

If the only option is "open the app on your smartphone," legitimate users can be locked out. If support solves this by **disabling MFA for that group**, the organization creates a weaker access path precisely for the users who face the most operational constraints.

The solution is to **design multiple sufficiently assured authentication methods** compatible with device and connectivity realities, instead of treating a smartphone as mandatory. Options include **USB FIDO2 security keys**, **smartcards with PINs**, **hardware OTP tokens with displays**, or **platform authenticators built into computers**; for truly air-gapped systems, a dedicated local authentication model must be designed.

This lesson belongs to the **User Experience and Accessibility** chapter, module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the fundamentals of multi-factor authentication and related factors**. The content covers **general authentication security**, independent of programming language, framework, or specific vendor.

**By the end of this lesson, you will be able to:**

1. Distinguish "no smartphone," "no mobile Internet," "no cellular signal," and "fully offline authentication service."
2. Evaluate FIDO2 security keys, platform authenticators, smartcards, and hardware TOTP/HOTP tokens in each context.
3. Identify which components still require **connectivity to a verifier** even when the authenticator works offline.
4. Select methods satisfying MFA, assurance level, and phishing-resistance requirements rather than mere convenience.
5. Design enrollment, distribution, usage, backup, and recovery independent of smartphones.
6. Build accessibility for keyboard users, assistive tech, and visual/motor limitations into sign-in flows.
7. Establish policies for connectivity loss without defaulting to **bypassing MFA**.
8. Test real flows including broken devices, weak networks, loss of all methods, and backup sign-in paths.

> **Principle:** "Offline on the authenticator" **differs from** "no connection to the verification service." A TOTP token generates codes without Internet, but the server still must check the code. A FIDO2 key needs no SIM or separate Internet, but standard web sign-in still requires the client to exchange a challenge and assertion with the Relying Party (RP).

## 2. Diagnose the Exact Device and Connectivity Gap

Do not ask vaguely "is the user online?"; identify **where in the chain connectivity is missing**.

| Circumstance | What still works | Appropriate solution direction |
|---|---|---|
| **No smartphone**, but has a computer connected to the service | Browser, USB, keyboard, network to RP/IdP | USB FIDO2 key, smartcard, hardware OTP token, platform authenticator if present |
| **Has computer and Internet**, but phone has no mobile data | Browser to RP; possibly Wi-Fi or no phone used | FIDO2 key or code-displaying OTP token, independent of push |
| **Feature phone only**, with voice/SMS signal | Calls/SMS over cellular; service remains online | SMS/voice may be considered under restricted policy, though stronger methods are preferred if feasible |
| **No cellular signal**, but computer has internal network/Internet | Computer reaches auth system, no SMS/voice | FIDO2 key, smartcard, hardware OTP token |
| **User's computer temporarily lost Internet**, remote service still online | Authenticator can generate codes/sign locally, but machine cannot send proof | Cannot complete a **new online sign-in** until communication returns; consider valid existing sessions or an approved offline model |
| **Internal network with local auth service**, no Internet egress | Client reaches internal RP/IdP | FIDO2/smartcard/token can authenticate via internal verifier if implemented properly |
| **Completely isolated system, unable to reach central IdP** | Only local verifier, keys, state, and pre-staged policy if prepared | Requires a **dedicated offline authentication architecture**, local keys/PKI, scoped/time-bound privileges, revocation, and audit |
| **Cannot use a device/method due to disability or personal circumstance** | Keyboard, reader, assistive device, or alternative flow usable | Provide an equivalent-security, accessible option; do not force a single face scan or button press |

### 2.1. Four Diagnostic Questions to Ask First

1. **What endpoint device does the user have?** Personal PC, shared workstation, kiosk, basic phone, or specialized terminal?
2. **Where can that endpoint connect?** Public Internet, IdP over VPN, internal RP on LAN, or no network path at all?
3. **What does the authenticator require?** USB-A/USB-C port, NFC reader, smartcard reader, screen for typing codes, PIN, or assistive tech?
4. **What assurance does the resource require?** Basic viewing, sensitive data, administrative accounts, or critical systems?

Without answering all four, a method labeled "supports offline" in vendor documentation may **fail on actual hardware** or violate security policy.

## 3. Devices Are Just Carriers: MFA Still Relies on Factors and Proof

MFA requires verifying **at least two factor categories** using compliant methods and assurance levels. Common categories are:

| Factor category | Examples | Critical condition |
|---|---|---|
| **Knowledge — something you know** | Password, PIN verified by verifier/authenticator | Two independent passwords/PINs usually remain the same knowledge category |
| **Possession/control — something you have** | Security key holding private key, smartcard, registered OTP token | Must prove control of the authenticator, not merely know a serial number |
| **Biometric — something you are** | Fingerprint/face verified via appropriate procedure | In NIST's model, biometrics are used with a physical authenticator, not as a standalone authenticator |

**A smartphone is not a factor category.** It is merely a carrier that can host an authenticator, receive SMS, or run a push app. Lacking a smartphone **does not mean losing possession factors**: a USB key or smartcard still serves as a physical authenticator.

### 3.1. Configurations That Often Cause Confusion

- **Password + touch-only FIDO2 key:** can represent knowledge + possession if both proofs are properly verified.
- **FIDO2 key requiring local PIN, with User Verification (UV) checked by the verifier:** can serve as a *multi-factor cryptographic authenticator*; no smartphone is needed for this flow.
- **Password + code from a physical TOTP token:** can provide knowledge + possession MFA, though manually typed codes are **not inherently phishing-resistant**.
- **Two codes sent to the same mailbox:** do not establish two independent factor categories and depend on mailbox security.
- **Device certificate installed on a shared computer:** proves use of a device key per its actual mechanism, not that the **person sitting at the keyboard** completed MFA.

**Authentication Assurance Level (AAL)** also depends on authenticator type, key/secret protection, protocol, user verification, lifecycle management, and session policy. Never conclude "AAL2/AAL3 achieved" simply because a user carries a physical object or passes two UI screens.

## 4. Quick Selection Map by Circumstance

```mermaid
flowchart TD
    A["User needs MFA without smartphone or connectivity"] --> B{"Can client reach verifier/RP?"}
    B -- "Yes: Internet or internal LAN" --> C{"Compatible port/reader and authenticator?"}
    C -- "Compatible USB/NFC" --> D["Prefer FIDO2 key + PIN/UV or additional factor"]
    C -- "Smartcard reader" --> E["Smartcard / PKI + PIN and certificate policy"]
    C -- "No reader" --> F{"Can codes be entered on client?"}
    F -- "Yes" --> G["Hardware TOTP/HOTP; weigh phishing and sync"]
    F -- "No" --> H["Design accessible method/change client or support path"]
    B -- "Cannot reach verifier" --> I{"Designed local auth system available?"}
    I -- "Yes" --> J["Apply offline policy, local verifier/keys, expiry, and revocation"]
    I -- "No" --> K["Do not grant new access by skipping MFA; restore link or limited flow"]
```

This diagram **does not rank absolute assurance**. A FIDO2 key without UV and a smartcard without a PIN behave differently from versions enforcing UV/PIN. In every case, resource policy and real hardware determine validity.

## 5. FIDO2 Security Keys: Strong Phone-Free Authentication

A FIDO2/WebAuthn **roaming authenticator** is typically a USB or NFC key. The key manages private keys; the service stores registered public keys. At sign-in, the computer and RP exchange a **challenge**, the authenticator signs protocol data, and the RP verifies signature, origin, RP ID, and policy.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Computer / Browser
    participant K as FIDO2 Key
    participant R as RP / Verifier
    U->>C: Open service login page
    C->>R: Initiate sign-in
    R-->>C: Fresh challenge and RP context
    C->>K: Request credential use for RP
    U->>K: Touch, enter PIN if prompted
    K-->>C: Signed WebAuthn assertion
    C->>R: Submit assertion
    R->>R: Check challenge, origin, RP ID, signature, UP/UV, account
    R-->>C: Issue session only if policy passes
```

### 5.1. What Actually Works Offline?

**A FIDO2 key needs no SIM, smartphone app, or separate Internet connection.** It receives requests from the client over USB/NFC and uses local private keys. However, in **standard web login**, the computer still needs to talk to the **RP/verifier** to fetch challenges and submit responses.

Therefore:

- **No smartphone, PC has network:** works cleanly.
- **No cellular signal, PC reaches internal RP:** still works cleanly.
- **PC cannot reach any RP/IdP:** cannot complete a new online web sign-in solely by plugging in the key.

### 5.2. Touch, PIN, and Factor Count

A touch normally indicates **User Presence (UP)**; it does **not by default** mean the right user was verified. **User Verification (UV)** can be performed via a local PIN or biometric on a compliant authenticator. The verifier must inspect UV flags/attributes per policy rather than inferring verification from a client prompt.

For example, a FIDO2 key with **proper PIN and UV** can deliver multi-factor cryptographic authentication; if the key only requires touch, the system can require an **independent password** to achieve two factor categories where policy demands MFA.

### 5.3. Deployment and Accessibility Requirements

- Check key compatibility with **USB-A/USB-C**, browsers, OS, and RP protocols; if NFC-only, the **client must have an NFC reader**.
- Verify where the user enters the PIN, port accessibility, and operability with assistive devices.
- Avoid workflows relying solely on **scanning QR codes with a phone**; *cross-device* passkey flows require a phone and exclude some users.
- Register at least one **backup method** aligned with risk and user conditions.
- When keys protect privileged accounts, assess private-key protection, exportability, UV, and assurance requirements; never assume all key models qualify for AAL3.

**Key strength:** when WebAuthn is validated properly, assertions bind to the service, resisting phishing far better than manually typed OTPs. **Limitations:** requires client/RP compatibility, physical key logistics, lost-key/PIN handling, and preventing unauthorized key sharing.

## 6. Hardware TOTP/HOTP Tokens: Generating Codes Without Internet

A **hardware OTP token** with a display or button generates codes when a user lacks a smartphone but can **enter codes on a computer or terminal**.

| Method | Code generation | Aspects to handle |
|---|---|---|
| **TOTP** | Code derived from registered secret and time step | Token and verifier clocks must stay reasonably synchronized; codes accepted only within a bounded window |
| **HOTP** | Code derived from secret and counter | Counter can drift if pressed repeatedly; resynchronization must be secure |

### 6.1. Separating Token From Verifier

```text
Hardware TOTP/HOTP Token:
    Holds provisioned secret
    -> Computes code locally
    -> Needs no Internet or cellular signal

Computer / Login Portal:
    User enters code
    -> Must deliver code to an active verifier

Verifier:
    Validates code against secret and policy
    -> Enforces expiry, replay prevention, rate limits
    -> Marks possession factor satisfied only if valid
```

A token generates codes **offline**, yet a service **cannot verify codes remotely if the verifier is unreachable**. In isolated networks, TOTP/HOTP can still work if the organization **deploys a suitable verifier inside the internal network** and protects secrets/state.

### 6.2. Non-Negotiable Security Requirements

1. **Provisioning:** bind the right token/seed to the account; never distribute seeds via unprotected email or tickets.
2. **Verifier-side secret protection:** seeds verify codes, so restrict access, encrypt at rest, and never log them.
3. **Rate limiting:** short codes can be guessed online; throttle per authenticator/account, not just IP.
4. **Single-use:** an accepted code must not be reused within its validity window per policy; require atomic state across verifiers.
5. **Synchronization:** TOTP needs clock-drift control; HOTP needs bounded counter look-ahead without allowing unlimited guesses.
6. **Revocation:** upon token loss or suspected seed exposure, disable the method at the verifier and review active sessions.

**Manually entered TOTP/HOTP does not inherently resist phishing.** Attackers can trick users into entering codes on a fake site and relay them while valid. For sensitive administration, prefer cryptographically service-bound methods when feasible.

### 6.3. Display Token Accessibility

Small token screens create barriers for users with low vision, reduced dexterity, or difficulty reading codes quickly. Check digit size, contrast, button actuation, validity windows, and **equivalent-assurance alternatives**. Never force everyone to read six digits off an inaccessible display.

## 7. Smartcards/PIV and Certificates: Zero Smartphone Dependency

In enterprises, universities, or agencies managing endpoints, **smartcards** holding on-card private keys can participate in **PKI/certificate-based** authentication. Users insert the card into a reader and enter a **PIN verified within the appropriate card/authenticator architecture** before key use.

### 7.1. Proof Model

```text
User + Smartcard + PIN
   -> Endpoint requests private-key operation
   -> Card performs cryptographic/signing step per protocol
   -> Verifier checks certificate, trust chain, identity binding
   -> Checks revocation status, key usage, policy
   -> Grants access only if both assurance and authorization pass
```

Knowing a PIN **without the card** cannot use the private key. Holding the card **without passing PIN/activation** may be insufficient to unlock the key. When authenticator and policy criteria are met, this forms a basis for multi-factor cryptographic authentication.

### 7.2. Operational Conditions

- Endpoints need a **reader**, compatible drivers/middleware, and supported interfaces.
- Certificates must be issued by a **trusted CA** to the right account/subject, remain unexpired, and have appropriate key usage.
- Validate **certificate chain, relying-party/identity binding where applicable, revocation**, and authorization—never just signature math.
- On shared endpoints, enforce **card-removal screen lock**, PIN lifecycle rules, and bounded session lifetimes.
- Maintain protected workflows for **replacement, PIN unlock, re-issuance, and revocation**.

### 7.3. When Network Is Unavailable for Revocation Checks

A smartcard can still sign locally, but the system must decide **whether the certificate is still trusted**. Online revocation checks like OCSP may be unreachable; cached CRLs may be **stale**.

Offline design must specify: how revocation data is refreshed, maximum cache age, behavior upon expiry, and which privileges remain allowed. **Never silently skip revocation checks when offline**, especially for administrative privileges. Offline decisions may need strict scope and duration limits.

**Do not equate a machine certificate with user MFA.** An automatic laptop certificate may authenticate the device; assess whether it binds to the **right user** and enforces PIN/UV or an additional factor.

## 8. Built-In Platform Authenticators: No Separate Phone Needed

A computer may include a hardware-backed **platform authenticator** supporting cryptographic credentials via the OS/browser. Users unlock it with a **local PIN or biometric** and sign in with passkeys/credentials.

**Benefits:** no extra phone purchase or separate token to carry in many settings; can leverage OS keyboard, biometric, and accessibility features. **Limits:** depends on machine hardware, private-key protection, OS account security, and recovery design.

Questions to evaluate:

- Is the credential **device-bound** or **synced** across devices? Does syncing rely on cloud accounts and connectivity?
- Does the verifier actually enforce **UV** when policy demands it?
- Is the machine personal or a **kiosk/shared computer**? Are user profiles, credential stores, and session locks properly isolated?
- If the machine is lost, how is the credential revoked at the RP and which backup authenticator does the user have?
- Can the machine run locally offline, and meanwhile **which verifier does the service need to reach**?

Both **synced passkeys** and **device-bound passkeys** use public-key proof at authentication, yet exportability, availability across device replacements, and assurance levels require separate evaluation. Never assume "has a passkey" satisfies every AAL requirement.

## 9. Basic Phones, SMS, Voice Calls, and Email: Conditional Options

Users without smartphones **may still carry basic feature phones** receiving SMS or voice calls. However, lacking a smartphone **does not justify treating SMS/voice as equivalent in assurance** to cryptographic keys.

| Option | Requirements | Practical strengths | Risks/limits |
|---|---|---|---|
| **SMS OTP to feature phone** | Cellular signal, active SIM | Needs no mobile data or apps | SIM swap, porting, forwarding, phishing; PSTN OOB carries NIST restrictions |
| **Voice OTP to feature phone/landline** | Active voice connection | Works if SMS is unreadable on a device | Call forwarding, voicemail theft, social engineering; unsuitable for everyone |
| **Email OTP** | Access to mailbox/reading device | Can avoid smartphone if on PC | Mailbox compromise, requires Internet, not inherently an independent factor |
| **App push** | Smartphone/tablet with app, push connectivity | Convenient in supported setups | Unavailable without device/app/connectivity; MFA fatigue |

### 9.1. Distinguish No Internet From No Cellular Signal

- **No mobile Internet**, but phone has SMS/voice signal: SMS codes or calls **can work** if allowed by policy.
- **No cellular signal**, including SMS/voice: cellular codes **will not arrive**; do not keep telling users to retry.
- **Network on PC, no phone at all:** SMS/push cannot help; use hardware tokens or platform authenticators.

### 9.2. When PSTN Channels Must Be Used

NIST SP 800-63B classifies out-of-band authentication via **PSTN** as a **restricted** method. Where policy permits it, evaluate number changes, SIM swaps, channel hijacking, verified registered numbers, rate limits, and anti-flooding. Never use a **newly entered phone number** to self-authorize MFA changes on an existing account.

Especially for **privileged roles or phishing-resistant mandates**, issue FIDO2 keys, smartcards, or other approved methods; never let a weak channel become an **automatic fallback** bypassing stronger rules.

### 9.3. Never Turn Phone Support Into Fake Authentication

An agent saying "I recognize your voice on the phone" does not equal a standard-verified biometric factor. Caller ID, employee IDs, birth dates, and addresses are easily spoofed or harvested. If a user lacks usable methods, follow a **protected recovery workflow**, never disabling MFA on verbal assurance.

## 10. Three Levels of "Offline": Never Confuse Them

### Level 1 — Offline Authenticator, Online RP/Verifier

**Example:** User plugs in a FIDO2 key or reads a TOTP token; computer reaches the service online. This is the most common meaning of "MFA without phone Internet."

- FIDO2: key signs locally; client submits assertion to RP.
- TOTP: token computes code locally; verifier validates against secret.
- Smartcard: private key signs locally; system verifies proof per protocol.

**Conclusion:** strong MFA works **without a smartphone**.

### Level 2 — Internal RP/IdP Reachable on LAN, No Public Internet

**Example:** Factory workstations reach an internal IdP and internal apps, while the entire network blocks public Internet.

- **WebAuthn/FIDO2** can run if clients reach the RP served in an appropriate secure/protocol context (web deployments require trusted origins and HTTPS as specified).
- **Internal** TOTP/HOTP verifiers can hold secrets and single-use state authoritatively.
- Internal smartcard and PKI infrastructure can run alongside certificate/revocation checks.

**Conclusion:** lacking public Internet **does not mean the auth system is completely offline**; an internal verifier still operates and decides.

### Level 3 — Zero Communication Path to Any Authoritative Verifier

**Example:** Industrial terminals or remote stations lose contact with all central IdPs/RPs, with no internal server holding verification logic and state.

In this situation, you **cannot run the normal online login flow while simply "skipping the network check."** If new access is needed while isolated, the organization must pre-design **dedicated offline authentication/authorization**:

1. Identify which **local verifier or trusted hardware** can validate proof.
2. Securely pre-provision identities, public keys/certificates, or required secrets.
3. Define **least-privilege offline access**, device scope, conditions, and expiration.
4. Control clock integrity, session state, local lockouts, and proof replay limits.
5. Plan for **delayed revocation**, policy sync, and log upload upon reconnection.
6. Accept offline risk only under authorized sign-off; privileged actions may require **fail-closed** behavior.

Never store a **shared static unlock code**, shared offline admin account, or unprotected secret copy and call it MFA.

## 11. Designing Local Authentication for Truly Isolated Environments

### 11.1. Reference Architecture Model

```mermaid
flowchart LR
    U["User + approved smartcard / key"] --> L["Client or local verifier"]
    P["Policy/CA pre-issued before isolation"] -->|Signed, time-bound config bundle| L
    L --> V{"Check proof, identity, and local policy"}
    V -- "Fail / expired" --> D["Deny"]
    V -- "Pass, within scope" --> S["Local session with least privilege"]
    S --> A["Protected audit log"]
    A -. "Controlled sync when connected" .-> C["Central IAM / SOC"]
    C -. "Update keys, roles, revocations" .-> P
```

This is a **conceptual model**, not a claim that a USB security key can independently authenticate users on arbitrary hosts. There must be **verification software/protocols** suited to the authenticator type, protected and evaluated per policy.

### 11.2. Tradeoffs of Offline Mode

| Control | Online | Disconnected from central authority |
|---|---|---|
| **Signature / OTP check** | Verifier queries current state | Requires pre-provisioned local verifier or keys/secrets |
| **Credential revocation** | Checks live status | Cached revocation may be stale; bound trust duration |
| **Recently locked account** | Central system denies immediately | Offline machine may not know yet; limit privileges and policy age |
| **Attempt limits** | Counters shared across instances | Local counters must resist reset via reboot or tampering |
| **Audit** | Logs shipped centrally | Store protected local logs and sync when possible |
| **Step-up to IdP** | Can request fresh online proof | Unavailable without a corresponding local verifier |

### 11.3. Invariants That Must Hold

- Offline-created sessions must carry explicit **privilege scope, resources, expiration, and auth source**.
- Pre-staged data (public keys, policy, revocation lists) must undergo **integrity and freshness checks**; caches must never be valid forever.
- When clocks, state, or required keys are untrusted, enforce **fail-safe policy**, never granting blanket access.
- Separate **minimal operational access** from **admin/sensitive data export**; high-risk operations may be forbidden offline.
- Upon reconnection, re-evaluate offline sessions, reconcile revocation events, and transfer logs securely; never assume offline sessions remain valid indefinitely once connectivity returns.

There is no one-size-fits-all formula for achieving AAL in offline mode. Evaluate every factor, private-key/secret protection, verifier logic, replay prevention, sessions, and applicable standard requirements.

## 12. Accessibility: Providing Truly Usable Options

Simply "adding one more MFA method" does not create **equitable access** if that method cannot be operated via keyboard, has unreadable digits, requires fine motor dexterity, or forces personal phone ownership.

### 12.1. Flow Design Principles

| Real-world need | Appropriate design |
|---|---|
| **No personal smartphone** | Allow enrolling organization-supported FIDO2 keys/smartcards/hardware OTP tokens |
| **Cannot read tiny token screens** | Offer screen-reader-compatible methods or FIDO2 keys with PIN/keyboard |
| **Cannot press tiny hardware buttons or repeatedly plug USB** | Evaluate platform authenticators, readers/assistive tools, or reviewed alternatives |
| **Keyboard-only users** | Entire login, method picker, PIN/code entry, and recovery work via keyboard |
| **Screen reader users** | Semantic field labels and error announcements; clear code and timeout feedback |
| **Difficulty memorizing or copying codes** | Prefer copy-free methods; allow paste/password managers where appropriate |
| **Intermittent connectivity** | Stateful retries, clear challenge validity notices, avoid forcing pointless re-entry |
| **Cannot use biometrics** | Provide equivalent PIN/key options; biometrics are never the sole gate |

### 12.2. WCAG 2.2 and Accessible Authentication

**WCAG 2.2** includes *Accessible Authentication* criteria stating that authentication tasks should not force users to pass cognitive function tests (like memorizing or transcribing character strings) without assisting mechanisms or defined exceptions.

In MFA design, this suggests:

- Allowing **password managers, browser assistance, or copy/paste** where appropriate and secure.
- Not disabling paste in code fields to "stop bots"; security belongs in **rate limiting, single-use, and verifier logic**.
- Favoring methods **that do not require reading and retyping codes** when users struggle with transcription.
- Testing directly with **keyboards, screen readers, zoom, high contrast, and assistive tools**.
- Never making complex visual CAPTCHAs or image recognition the sole path to continue signing in.

WCAG criteria have exact scopes and exceptions; evaluate against **WCAG 2.2 sections 3.3.8 and 3.3.9** rather than assuming all OTPs are banned or every screen must behave identically.

### 12.3. Expiration and Error Messages

For time-limited codes:

1. Indicate when a code is **expiring soon** and how to request a fresh one if policy allows.
2. Do not penalize slower interaction with unrecoverable account lockouts.
3. Announce expiration/wrong-code errors without leaking clues to guess secrets.
4. For assistive-technology users, avoid sudden focus jumps or auto-clearing what they just typed.
5. Base timeouts on **protocol security**, while providing alternative methods for users unable to finish within the window.

Never solve timing barriers by arbitrarily stretching TOTP windows or making codes reusable; that is **security degradation**, not sustainable accessibility.

## 13. Policy Matrix by Circumstance

This is a **reference matrix**, not a universal AAL certification table for all products. Organizations must verify technical details and assurance in deployment.

| User / Resource | Preferred option | Alternative when unsuitable | Unacceptable practice |
|---|---|---|---|
| Employee on networked PC, no smartphone | **FIDO2 key** with UV/PIN or password + key per policy | Smartcard + PIN, hardware OTP if policy permits | Disabling MFA because they lack a phone |
| Employee without cellular signal, PC on intranet | FIDO2/smartcard with internal RP/IdP or PC Internet | Hardware TOTP/HOTP via internal verifier | Relying on unreachable SMS/push |
| User with feature phone only, moderate-protection service | Issue suitable security hardware if feasible | SMS/voice **if** policy permits and channel is secured | Treating PSTN as phishing-resistant |
| Administrator requiring phishing resistance | FIDO2/PKI with verified assurance properties | Other approved cryptographic authenticator | Weak OTP/SMS fallback breaking phishing resistance |
| Kiosk or shared machine | Individual keys, smartcards, isolated sessions | Hardware token properly bound per account/session | Sharing one key or PIN across everyone |
| Keyboard-only / screen reader user | Key/PIN and accessibility-tested UI | Platform authenticator or equivalent assisted method | Requiring tiny-screen code reading or image puzzles |
| Completely isolated system | Local verifier/PKI with designed offline privilege limits | Controlled break-glass workflow for critical needs | Shared offline password, unlimited privileges |

### 13.1. Decision Rule Preventing Assurance Downgrades

```text
Determine resource and minimum assurance level
    -> Assess user's device, connectivity, and accessibility needs
    -> Select an available, approved authenticator
    -> Ensure factor categories and protocol protections meet policy
    -> Enroll/bind authenticator to the right account
    -> Verify proof and issue appropriately scoped session

If no compliant option exists:
    Never grant high privilege by turning off MFA
    Escalate to support/hardware provisioning or approved recovery
```

A "trusted device," familiar location, or login habit can serve as a **risk signal**, but **never replaces possession/biometric factors**. When a resource demands phishing resistance, enforce service-bound protocols and never auto-downgrade to manually entered OTPs.

## 14. Provisioning and Distributing Hardware Without Smartphones

Long-term usability depends not only on hardware specs, but on **delivery, provisioning, and replacement chains**.

### 14.1. Pre-Login Rollout Workflow

1. **Assess needs:** what endpoints, ports, readers, assistive tools, and network paths do users have?
2. **Select policy-compliant hardware:** USB/NFC keys, smartcards, OTP tokens, or platform authenticators; test compatibility.
3. **Verify recipient eligibility:** tie distribution to the **right account/subject**, not just a display name or new email.
4. **Deliver hardware securely:** record chain of custody and PIN/recovery guidance; never share PINs, private keys, or seeds.
5. **Enroll with verifier:** prove control of the new authenticator, check proof on the right RP/account, and activate only after verification.
6. **Test login on actual hardware:** confirm the user can complete sign-in independently with needed assistive tools.
7. **Establish backups:** separately registered second key, appropriate recovery codes/process; do not store both keys in the same easily lost place.
8. **Provide loss/damage instructions:** reporting channel, revocation steps, and smartphone-free replacement workflow.

### 14.2. Risks in Pre-Provisioning and Bulk Issuance

| Risk | Consequence | Control |
|---|---|---|
| Delivering a key to the wrong person | Credential bound to wrong account holder | Verify recipient identity and bind at issuance |
| OTP secret copied during provisioning | Multiple parties can generate valid codes | Secure provisioning, seed protection, vendor controls |
| Sharing one authenticator across a team | Loss of individual accountability | Issue individual credentials managed per account |
| Failing to test USB/readers | Users locked out when needed | Test on actual OS/hardware with compatible backups |
| No backup option | Losing one key halts access | Pre-issue backup key or suitable recovery |
| Returned inventory still holding active bindings | Someone else could use unrevoked credentials | Track lifecycle state; revoke/wipe upon return or damage |

**Never auto-activate** an authenticator merely because its serial number was entered into asset inventory. Require **protocol-level binding proof** and recipient authorization.

## 15. Lost Devices, Broken Keys, and Outages: Support Must Not Disable MFA

### 15.1. Backup Method Still Available

If a user loses one FIDO2 key while holding a second registered key:

1. Use the backup key to **reauthenticate** per policy.
2. Report loss and revoke the old key's credential **at the RP/verifier**.
3. Enroll a replacement key and test before relying on it.
4. Review old sessions/tokens if someone else could have used the lost key.
5. Update asset records and send change notifications.

Unplugging a USB key or deleting a passkey from a device **does not automatically revoke the credential at the RP**. If private keys could be synced or copied, distinguishing local deletion from **authoritative revocation** is even more critical.

### 15.2. All Methods Lost

When no authenticators or recovery codes remain, organizations need **controlled account recovery**. Helpdesk must verify the subject and account ownership per policy, rather than:

- Sending reset links to a newly self-declared email/number;
- Asking a few public personal facts and disabling MFA;
- Granting full sessions on password alone;
- Handing out a single shared "emergency key."

Issue a **restricted recovery session** usable solely to **enroll and verify a new authenticator**, expiring quickly and audited. Afterward, revoke old credentials, evaluate sessions, and restore access per policy.

### 15.3. Temporary Network Loss

**Distinguish missing authenticators from missing connectivity.** When the device has a key but the server is unreachable:

- Check for an **internal verifier** or valid alternative network path.
- Never issue a new online session assuming "the user probably has the key" without verification.
- For valid ongoing sessions, apply explicit **session-continuation rules**; never extend assurance age infinitely.
- If isolation is an expected operating mode, use a **pre-designed, tested offline mode** with clear privileges and TTLs.
- Once connected again, sync logs/decisions, check revocation updates, and terminate temporary offline privileges.

### 15.4. Do Not Use One Recovery Code to Bypass All Controls

Recovery codes are bounded recovery mechanisms that need adequate entropy, **single-use enforcement**, attempt limits, and safe storage. Printed paper does not automatically make them an independent possession factor. Recovery capabilities should have **narrow scope** and never grant admin access or sensitive data before full assurance is restored.

## 16. Operational Controls: From Cost to Reliability

### 16.1. Total Cost Goes Beyond Hardware Unit Price

When comparing options, account for:

- Hardware procurement, shipping, and replacement costs for keys, readers, or OTP tokens.
- Compatibility with **clients, VPNs, browsers, OS, and assistive software**.
- Enrollment, training, helpdesk, loss/damage, and revocation overhead.
- TOTP clock sync, HOTP counter management, PKI, and certificate status updates.
- Network outage frequency and internal verifier availability.
- Actual ability to satisfy **phishing resistance/AAL** mandates.
- Impact on users without smartphones, users with disabilities, and offline workers.

A solution cheap upfront that causes frequent lockouts or forces weak fallbacks can end up **costlier and less secure** over its lifecycle.

### 16.2. Data and Privacy

There is no need to collect everyone's GPS location, biometric templates, or ID photos merely to verify a FIDO2 signature. Store only needed fields: account/credential reference, method type, status, timestamps, assurance level, and revocation/recovery events. Protect logs and never record **passwords, TOTP seeds, PINs, private keys, recovery codes, session cookies, or access tokens**.

### 16.3. When Infrastructure Is Unavailable

An IdP/OTP/verifier outage should never trigger a policy of "let everyone sign in with passwords alone until fixed." Maintain **HA**, standby verifiers, or approved fail-safe behaviors. In critical systems, any **break-glass** path must have dedicated accounts, narrow scope, strict expiration, strong protections, named owners, and auditing—never becoming a routine login path.

## 17. Threat Modeling: Mistakes to Avoid

| Mistake | Why it is insecure or inaccessible | Remediation |
|---|---|---|
| "Turn off MFA for anyone without a smartphone" | Leaves a subset of users with weaker protection | Issue physical authenticators or appropriate platform authenticators |
| "OTP token works offline, so server needs no network" | Confuses **code generation** with **code verification** | Require reachable verifier or deployed offline verifier |
| "USB FIDO2 always works with zero network" | Standard WebAuthn still needs RP/challenges | Distinguish offline clients from internal RPs and isolated modes |
| "Password + SMS is phishing-resistant" | Manually entered codes are easily relayed | Prefer FIDO2/PKI for resources requiring phishing resistance |
| "Machine certificate equals user MFA" | Certificates may verify the **device**, not the human | Verify user binding, PIN/UV, and policy |
| "Touch-only key is two factors by itself" | Touch is typically UP, not UV | Use verified PIN/UV or an independent factor |
| "Without OCSP, trust certificates forever" | Cannot detect newly revoked certificates | Bound cache age, offline rights, and sync status |
| "Same TOTP seed on two devices equals two factors" | Shared secret means shared failure point | Register independent backup credentials |
| "Allow OTP reuse to help slow typists" | Opens replay attacks | Provide better-fitting methods and enforce single-use |
| "Allowing paste weakens OTP" | Blocking paste hurts accessibility without stopping server guessing | Enforce rate limits and secure verifiers; allow paste where appropriate |
| "Extend offline privileges indefinitely during outages" | Delayed revocation, stale policy, no audit | Use time-bounded, scoped, fail-safe offline mode only |
| "Verify lost keys at helpdesk via birth date" | Public personal data invites recovery bypass | Protected account-ownership verification and new binding |

## 18. Usability and Security Test Matrix

Apply tests only to **test accounts, authorized devices, and lab/staging environments**, without disrupting production users. Verify both usability and authentication assurance.

| ID | Scenario | Expected result |
|---|---|---|
| **D1** | User has no smartphone, PC has USB and Internet | Signs in via compliant FIDO2 key; mobile app not required |
| **D2** | No cellular signal, PC on internal network | Independent of SMS/push; internal verifier flow succeeds |
| **D3** | Machine lacks matching USB port | Policy-compliant alternative method/reader available |
| **D4** | FIDO2 key supports UP only, policy requires UV | Verifier requires UV or additional factor; never mislabeled as compliant MFA |
| **D5** | Valid FIDO2 key, mismatched RP ID/origin or challenge | Rejected even if signature math on another input would pass |
| **D6** | Hardware TOTP token without Internet | Generates code locally; server verifies against registered seed |
| **D7** | Re-submitting an already-used TOTP code | Rejected on second attempt |
| **D8** | HOTP token counter drifted in lab | Bounded resync workflow works without bypassing attempt limits |
| **D9** | User has feature phone only with SMS signal | Works within limits if PSTN permitted by policy; not labeled phishing-resistant |
| **D10** | No cellular signal, login demands SMS | Path unavailable; compliant alternative available |
| **D11** | Client completely disconnected from RP/IdP | No new online session issued; only pre-approved offline mode allowed |
| **O1** | Internal verifier running without public Internet | MFA via internal verifier obeys policy |
| **O2** | Offline policy/certificate cache expired | Sensitive privileges denied or reduced per safe policy |
| **O3** | Credential revoked centrally while endpoint is isolated | Offline window risk assessed, rights bounded, synced on reconnect |
| **O4** | TOTP token or verifier clock drifted | Verified within allowed tolerance; window not widened indefinitely |
| **O5** | Offline audit storage full or tampered | Fail-safe per policy; never silently drop sensitive action logs |
| **A1** | Keyboard-only user signs in | Every step operable without a mouse |
| **A2** | Screen reader user picks method / enters PIN | Labels, errors, states, and steps read/navigated cleanly |
| **A3** | Cannot read OTP token display | Compliant copy-free/read-free option available |
| **A4** | User cannot use biometrics | PIN or alternative per policy available; not locked out |
| **A5** | User pastes OTP | UI does not block arbitrarily; verifier still enforces attempt limits and single-use |
| **L1** | Security key lost while backup key remains | Can reauthenticate, revoke lost key, enroll replacement |
| **L2** | All authenticators lost, no smartphone | Scoped, verified recovery; MFA not disabled arbitrarily |
| **L3** | Admin account tries switching to weaker SMS | Denied if below assurance/phishing-resistance floor |
| **L4** | Key/seed revoked while prior session active | Session revocation/reauth policy enforced rather than assuming auto-expiry |

### 18.1. What Must Pass Evaluation Observe?

- **Availability:** can real users finish on actual hardware without needing a smartphone or restricted app?
- **Proof:** what factors did the verifier check; were PIN/UV properly enforced; was binding tied to the right account?
- **Assurance:** did it genuinely achieve mandated AAL/phishing resistance rather than just UI completion?
- **State:** are reused OTPs rejected and revoked credentials blocked?
- **Connectivity:** where did the network drop; did offline mode grant out-of-policy access?
- **Accessibility:** do keyboard, screen readers, status messages, and backups work?
- **Auditability:** can decisions be explained without logging secrets or unnecessary personal data?

## 19. Scenario Exercises and Self-Assessment

### Exercise 1 — No Phone, Computer Available

A user has a laptop with Internet access and only USB-C ports, but owns no smartphone. Design two MFA options, detailing client/RP requirements and phishing-resistance differences.

### Exercise 2 — No Cellular Signal Inside a Factory

A factory has an internal network and internal IdP, yet zero mobile signal. Current login relies on push or SMS. Choose alternatives, sketch the verification flow, and show where the verifier must live.

### Exercise 3 — Working OTP Token, Unreachable Server

An employee sees fresh codes on their hardware TOTP token, but their workstation lost contact with the verifier. They demand access saying "the code is valid." Explain the limitation and propose an approved operational workflow.

### Exercise 4 — Smartcard in an Isolated System

An industrial environment uses smartcards + PINs with zero central connectivity for days. List controls covering public keys/certificates, revocation data, policy freshness, offline privileges, auditing, and post-reconnect sync.

### Exercise 5 — User With Low Vision

An organization issues only tiny-screen TOTP tokens with fast-expiring codes; a user cannot read them. Design an equal-protection alternative and accessibility tests. Why should this not be solved by allowing OTP reuse?

### Exercise 6 — Feature Phone With SMS

A user has only a basic phone receiving SMS with no mobile data. Distinguish **availability** from **assurance** for SMS; list safeguards if forced to support it and when a FIDO2 key should be issued instead.

### Exercise 7 — Shared Kiosks

A library runs shared kiosks where patrons take turns signing into sensitive services. Why shouldn't a single kiosk passkey or PIN be shared? Propose individual methods, session timeouts, and post-logout cleanup.

### Exercise 8 — Rollout and Recovery

An agency issues security keys to 500 staff without smartphones. Over a year, many keys are lost; helpdesk starts turning off MFA for speed. Design inventory, backup, recovery, and operational metrics to eliminate that bypass.

### Self-Check Questions

1. Is a smartphone an authentication factor category?
2. Why does a FIDO2 security key need no separate Internet, yet standard WebAuthn still needs an RP?
3. How do hardware TOTP/HOTP tokens work without cellular coverage?
4. What makes manually entered OTPs less phishing-resistant than WebAuthn?
5. How does touch (UP) differ from User Verification (UV)?
6. How does a machine certificate differ from user MFA?
7. When can SMS still arrive even without mobile Internet?
8. How are the three levels of "offline" distinguished?
9. Why can't revocation be ignored completely while offline?
10. What accessibility checks apply to keyboard-only and screen reader users?
11. If all factors are lost, can helpdesk grant access simply by asking a birth date?
12. Why might a hardware OTP token fall short for an account requiring phishing resistance?

## 20. Suggested Answers and Grading Criteria

**Exercise 1:** Use a USB-C FIDO2 key with PIN/UV per policy, or a password plus hardware OTP; a smartcard works if a reader is present. FIDO2 verifies binding to the RP/origin, whereas manually entered OTPs remain vulnerable to relay/phishing.

**Exercise 2:** With an internal IdP/RP, deploy FIDO2 on compatible computers, smartcards, or OTP tokens against the internal verifier—avoiding unreachable push/SMS. Verify internal channel protection, user authentication, state, and sessions.

**Exercise 3:** The token only **generates codes**; no verifier has validated them. Never open a new online session just because someone holds a number. Restore connectivity or use a pre-designed local offline auth mode with tight privilege/time limits.

**Exercise 4:** Verify trust chains, certificate validity, revocation checks or TTL-bound caches, local lockouts, clocks, offline policies, privilege caps, and tamper-resistant logs. On reconnect, reconcile revocations and audits; never maintain stale high privileges indefinitely.

**Exercise 5:** Provide copy-free/read-free methods such as FIDO2 keys with PIN/UV on supported clients, or suitable smartcard/reader setups; test with screen readers, keyboards, prompts, and timing. Never stretch windows or allow code reuse, as that weakens replay protection.

**Exercise 6:** SMS can reach feature phones via cellular without mobile data, yet remains vulnerable to SIM swap and phishing rather than resisting phishing. Support only when policy permits with safeguards; issue cryptographic authenticators for higher privileges.

**Exercise 7:** Shared kiosk credentials destroy individual accountability. Use personal keys/smartcards, separate accounts and sessions, lock screens on card removal, wipe session data at logout, and enforce timeouts.

**Exercise 8:** Issue keys with recipient verification, individual bindings, backup authenticators, status tracking, prompt revocation on loss, scoped recovery, and least-privilege helpdesk roles. Track lockouts, loss rates, recovery times, and MFA exemptions to catch weak policies.

**Passing criteria:** (1) pinpoints the missing network link; (2) picks authenticators operable on real hardware; (3) ensures a verifier still checks **real proof**; (4) preserves MFA/AAL and phishing resistance; (5) designs non-downgrading backups/recovery; (6) tests accessibility, revocation, and offline access boundaries.

## 21. Summary

**Lacking a smartphone does not mean multi-factor authentication is impossible.** FIDO2 security keys, smartcards + PIN, hardware TOTP/HOTP tokens, and built-in platform authenticators are viable options depending on user and system realities. SMS/voice on feature phones can help conditionally, but carry security limits and cannot replace phishing-resistant methods for high-assurance resources.

The decisive distinction is **separating offline proof generation from verification**. A USB key needs no SIM and a TOTP token needs no Internet; however, **issuing a new sign-in session still requires a trusted verifier**. In completely isolated networks, pre-designed offline authentication with pre-staged keys/policies, tight privilege/duration bounds, auditing, and delayed-revocation handling is required—not an "MFA bypass" mode.

Good design combines **availability, assurance, and accessibility**: offering multiple realistic methods, testing with assistive technologies, provisioning backups, and securing recovery. An MFA mechanism that is secure on paper yet unusable by the people it is meant to protect remains an incomplete design.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator types, MFA, rate limiting, phishing resistance, recovery, and sessions.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): cryptographic authenticators, activation secrets, OTP.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–3 and assurance conditions.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): WebAuthn challenge, RP ID/origin, public-key credentials, UP/UV.
- [FIDO Alliance — FIDO2](https://fidoalliance.org/fido2/): FIDO2, WebAuthn, CTAP, and roaming/platform authenticators.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): device-bound/synced passkeys and multi-device experiences.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based OTP, synchronization, and replay protection.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based OTP and resynchronization.
- [W3C — WCAG 2.2, Accessible Authentication (Minimum)](https://www.w3.org/TR/WCAG22/#accessible-authentication-minimum): accessibility for authentication tasks.
- [W3C — WCAG 2.2, Accessible Authentication (Enhanced)](https://www.w3.org/TR/WCAG22/#accessible-authentication-enhanced): enhanced requirements for accessible authentication.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method choice, backup factors, recovery, and lifecycle governance.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): protecting login and reauthentication flows.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session limits, revocation, and login state.
