# Authenticator Apps and Hardware OTP Tokens

## 1. Where Are One-Time Passwords Generated and What Do They Protect?

When a service asks for an **OTP code** (One-Time Password) after a password, the code may come from a smartphone app or a small dedicated code-generating device. The two methods look similar at the six-digit entry step, yet differ significantly in secret protection, provisioning, cost, usability, and lost-device handling.

For example, office staff might use a TOTP app on an existing smartphone; personnel barred from bringing phones into a facility might be issued a hardware OTP token. Both must be **registered to the right account**, use proper code verification mechanisms, and have secure recovery options.

After this lesson, you can:

- Explain **HOTP** and **TOTP**, and the roles of the shared secret (*seed*) and the *verifier*.
- Distinguish OTP apps, hardware OTP tokens, and **FIDO2/WebAuthn security keys**.
- Assess when an OTP acts as a possession factor and when an OTP authenticator genuinely possesses multiple factors.
- Compare security, usability, accessibility, and lifecycle costs of the two code-generation approaches.
- Design enrollment, verification, device replacement, revocation, and recovery steps without creating weak bypass paths.

**Scope:** This is general authentication security knowledge, independent of programming languages, platforms, or hardware brands. Illustrative scenarios and codes are not real credentials.

## 2. Foundational Mechanisms: HOTP and TOTP

For **locally generated** OTPs, the device or app holds a registered **secret key `K`**; the authentication server holds or can access a corresponding key copy. Both sides independently compute a code from the key and a changing value. The user only enters the **short output**, never key `K`.

```mermaid
flowchart LR
  A[Initial enrollment: unique seed K] --> B[App or token]
  A --> C[Verifier holds protected seed]
  B --> D[Generate OTP from K and time/counter]
  D --> E[User enters code]
  E --> C
  C --> F{Valid code, unused, attempts remaining?}
  F -->|Yes| G[Accept OTP factor]
  F -->|No| H[Reject and record failed attempt]
```

### 2.1. HOTP — Counter-Based Codes

**HOTP** (*HMAC-Based One-Time Password*, RFC 4226) combines secret key `K` with an **event counter `C`**. Each time the user requests a new code, the token can increment the counter. The verifier relies on the corresponding counter and key to verify.

```text
HOTP = Truncate(HMAC(K, C))  →  short code for user to enter
```

HOTP does not need an accurate clock, but can suffer **counter drift** if the user presses the generate button multiple times without logging in. The verifier can use a bounded *look-ahead window* to resynchronize. Overly wide windows increase the number of acceptable codes, raising guessing odds; do not open indefinitely to fix errors.

### 2.2. TOTP — Time-Based Codes

**TOTP** (*Time-Based One-Time Password*, RFC 6238) uses HOTP with a **counter derived from time**:

```text
T    = floor((Unix_time - T0) / X)
TOTP = HOTP(K, T)

K  : secret seed, unique per authenticator
T0 : starting time epoch (usually Unix epoch)
X  : duration of each time step (RFC 6238 defaults to 30 seconds)
```

Because both know `K`, `T0`, and `X`, the app/token can generate codes even **without Internet access**. However, to complete login to an online service, **the user's browser/device must still connect to the verifier**. `X = 30 seconds` is a common configuration, **not an assertion that every system uses 30 seconds**.

| Criterion | HOTP | TOTP |
|---|---|---|
| Value that makes code change | Event counter | Time step |
| Does device need a clock? | Not required | Yes, clock must be accurate enough |
| Desynchronization risk | Pressing generate multiple times | Clock skew, mismatched time parameters |
| Reasonable handling | Bounded counter resynchronization and user verification | Time synchronization, bounded skew window |
| Common requirement | Seed must be protected; short codes need attempt limits and reuse prevention | Seed must be protected; short codes need attempt limits and reuse prevention |

**Never roll your own OTP algorithm for production** based solely on summary formulas. HMAC truncation, code formatting, skew handling, and replay prevention must follow the RFCs and vetted libraries/protocols.

### 2.3. Generated Codes, Sent Codes, and Passkeys Are Three Different Concepts

- **TOTP/HOTP app or token:** computes codes from a seed stored in the authenticator and time/counter.
- **SMS/email OTP:** the service typically generates a code and **sends** it via telecom network/mailbox; the phone does not independently compute the same code from a paired seed via HOTP/TOTP. They carry a different risk profile.
- **FIDO2/WebAuthn security key:** answers a cryptographic challenge with a private key and binds the response to the exact verifier; **it is not an HOTP/TOTP token merely because it is also a hardware device**.

This distinction is vital when choosing anti-phishing solutions: **OTPs that the user must type can be relayed by a fake site while still valid**, even if generated by a hardware device.

## 3. Software OTP Authenticator Apps

A TOTP app on a phone, computer, or compatible device stores registered seeds and displays short codes that change over time. One app can hold multiple accounts and label them so the user picks the right code.

**Practical benefits:**

- No need to provision a separate token for every person if compatible devices are already available.
- TOTP codes are typically generated **without cellular signal or data connectivity** at generation time.
- Can support multiple accounts, search, backup/migration, and better accessibility than tiny token screens—depending on the product.
- Suitable for large organizations if enrollment and device replacement are well managed.

**Limitations to evaluate:**

- A lost, damaged, dead-battery, or malware-compromised phone can prevent generating codes or expose seeds.
- Exporting/syncing seeds via a cloud account improves convenience yet creates a **security dependency on the sync account and provider's recovery mechanism**.
- Not all apps protect seeds equally; inspect screen lock, local encryption, export, backup, access controls, and update policies.
- Users without a smartphone or compatible device need an alternative meeting the required assurance level.

### 3.1. Does a Phone Lock-Screen PIN/Biometric Make TOTP Two Factors?

Under NIST SP 800-63B-4, a **single-factor OTP authenticator** proves the **possession** factor. A **multi-factor OTP authenticator** must require and verify an **activation factor** such as a PIN or appropriate biometric **on every use of the authenticator** to generate a code. Therefore:

| Situation | Conservative Assessment |
|---|---|
| TOTP app displays codes immediately without a dedicated activation factor | Single-factor possession OTP authenticator |
| User enters **account password** then code from app | Can be two factors (knowledge + possession), if properly implemented and verified |
| App requires PIN or biometric **to activate OTP per use**, meeting relevant requirements | Can be a **multi-factor OTP authenticator** |
| Phone was unlocked earlier, then app shows codes freely | Do not assume OTP is a multi-factor authenticator solely from an earlier OS unlock |

**Device count and UI step count do not determine factor count.** An app on the same phone used for login can still participate in MFA; however, concentrating components on the same OS must be evaluated as a shared-risk dependency.

## 4. Hardware OTP Tokens

A hardware OTP token is a dedicated device holding a seed and generating codes. Some models **display TOTP based on an internal clock**; others feature a **button generating HOTP**; some support an **integrated PIN or biometric** before outputting a code. Specific technology and capabilities must be confirmed with the vendor.

```text
Device form examples (illustrative):

[TOTP token with display]      [HOTP token with button]
  code: 123 456                  press button → new code
  updates by clock               increments counter per generation

Numbers here are dummy examples, not valid authentication codes.
```

**Strengths:** the seed can stay on a dedicated device; does not necessarily depend on personal phones, push notifications, or smartphone OSes; fits environments barring smartphones and users without smartphones.

**Trade-offs:** requires procurement, shipping, serial inventory, revocation, replacing dead-battery/broken units, verifying tamper resistance, and checking vendor seed-storage policies. Small-screen tokens can also be difficult for users with visual or motor impairments.

### 4.1. Hardware Does **Not** Automatically Mean Phishing-Resistant

A hardware TOTP token that merely displays six digits can be prompted by a fake login page for the user to enter. The fake page can relay the code to the real service while still valid. Harder-to-extract seeds are **a key-protection advantage**, **not** *phishing-resistant authentication*.

A **FIDO2/WebAuthn** security key creates a cryptographic response bound to the real service, unlike ordinary OTP tokens. Some physical devices have **multiple functions** (e.g., OTP and FIDO2); one must evaluate the **actual function used during login**, rather than inferring from device name or shape.

### 4.2. OTP Devices with a PIN: Must Verify How the PIN Is Used

Merely unlocking a token screen with a PIN is insufficient to claim a specific AAL. To qualify as a **multi-factor OTP authenticator**, one must examine whether an activation factor is required **every use**, seed protection, PIN retry limits, technical requirements, and how the verifier records authenticator type. When pairing **account password + single-factor OTP token**, MFA can be formed from **two separate authenticators** without needing a PIN on the token.

## 5. Comparing Both Form Factors for Selection

| Criterion | OTP App | Hardware OTP Token |
|---|---|---|
| Seed storage | Depends on device, OS, app, and sync policy | Depends on hardware quality, seed exportability, and provisioning process |
| Needs a smartphone? | Usually yes, though apps exist for other devices | Not required |
| Network to **generate** TOTP | Usually not needed | Not needed for standalone TOTP tokens |
| Upfront cost | Often low if users already have devices | Separate purchase/provisioning, warranty/battery replacement, shipping |
| Device loss or change | Needs controlled app backup/re-enrollment | Needs spare token, replacement/re-issuance to right account |
| Account capacity | Many in one app, depending on app | Varies by model, often more limited |
| Device risks | Malware, backup/cloud account, lost phone | Theft, counterfeiting, failure/dead battery, supply-chain seed exposure |
| Usability | Can support screen readers, copy/paste, labels | Not all tokens support users with visual/motor limitations |
| Phishing resistance via **manual OTP** | **No** | **No** |

**Selection conclusion:** the “stronger” method depends on **threat model and seed governance**; you cannot assume every hardware token is safer than every app. If the system requires phishing resistance, evaluate **cryptographic methods** like WebAuthn instead of expecting an upgrade from a TOTP app to a TOTP hardware token to solve phishing.

## 6. Enrolling an OTP App Securely

Enrollment (*binding/enrollment*) is a sensitive moment: if an attacker enrolls the seed into their app, generated codes can be used to impersonate the user in the future.

Recommended workflow for a **TOTP app**:

1. **Verify the requester:** start from an appropriately authenticated session; if replacing an authenticator, apply reauthentication or an approved recovery flow.
2. **Generate a unique seed:** the verifier creates a cryptographically random seed of sufficient strength; never reuse the same seed across multiple accounts or devices.
3. **Transmit seed securely:** display a provisioning QR or manual entry string over an authenticated, TLS-protected channel. The QR can hold the **real seed**, not a harmless image.
4. **User scans/enters in a trusted app:** verify the displayed service name and account; never scan unexpected QRs sent via chat/email.
5. **Confirm with first OTP:** the user enters a new code; the verifier checks the seed, algorithm, parameters, and binds it to the right account before activation.
6. **Finalize and notify:** save authenticator metadata, enrollment time, and device management policy; notify via an appropriate channel and guide backup registration.

```mermaid
sequenceDiagram
  participant U as User
  participant V as Verifier / Service
  participant A as OTP App
  U->>V: Request enrollment from verified session
  V->>V: Generate unique seed K for authenticator
  V-->>U: QR/seed over protected channel
  U->>A: Scan QR or enter seed
  A-->>U: Display first OTP
  U->>V: Enter OTP to confirm
  V->>V: Verify and bind to right account
  V-->>U: Complete, advise secure backup
```

**Never photograph, print, log, or send QRs/seeds in group chats.** If provisioning data leaks, **cancel the pending enrollment and generate a new seed** rather than just deleting an image in one place. If a seed was already used in production and copying is suspected, revoke that authenticator and re-enroll.

### 6.1. Are OTP Apps Supporting Seed Sync/Migration Safe?

Syncing and exporting reduce the risk of losing all codes if a phone breaks, yet widen where seeds exist. Clearly determine **how seeds are encrypted and protected, who can recover the sync account, who can export, and how old devices are revoked**.

Under NIST SP 800-63B-4, when changing devices holding software OTPs, one approach is **binding the new app and invalidating the old app**. Another approach is transferring/syncing keys through a *sync fabric* meeting relevant requirements. Do not automatically allow bulk seed exports simply because an app vendor provides a backup button.

## 7. Provisioning and Binding Hardware Tokens

Hardware OTP tokens involve extra operational steps beyond apps:

1. **Select model and standard:** TOTP/HOTP or proprietary protocol; code display, digit count, period, PIN requirement, and verifier compatibility.
2. **Verify supply chain:** buy from trusted sources, inspect for tampering; clarify seed origin, distribution method, and vendor security obligations.
3. **Bind seed and serial to right account:** tracking device inventory **does not mean** the serial number is the seed; the seed must be stored separately and securely.
4. **Secure handover:** verify recipient identity, test a code in an enrollment session, instruct on safekeeping and loss reporting.
5. **Lifecycle management:** battery replacement/expiration, broken devices, employee offboarding, device swaps, seed revocation, and auditing.

For TOTP tokens, verify time sync according to vendor procedures. For HOTP tokens, check counter handling after multiple user presses; never reset or open the look-ahead window indefinitely. **Never share a single seed across an entire batch of tokens** to save provisioning effort.

### Account Binding and Possession Must Go Together

Reading a serial number off a device label does not prove the registrant actually controls the authenticator. There must be a check of a **valid OTP generated by the device**, ensuring the process binds to the **right person and right account**. Lost tokens must be reported, usage rights revoked, and replaced with a new device/seed per policy.

## 8. Daily Use and Common User Errors

Typical login workflow:

1. Visit the **exact service address**; do not follow suspicious login links.
2. Complete the first factor if required by the flow, e.g., password.
3. Open the registered app or issued OTP device; pick the right account and get the displayed code.
4. Enter the code into the **real service**. Never give OTPs to support staff, callers, or unexpected prompts asking for a code.
5. If it fails, check wrong account, expired code, clock/counter, and error messages; do not retry endlessly until locked out.

| Symptom | Possible Cause | Safe Handling |
|---|---|---|
| TOTP expires right as it appears | User entered slowly near step edge | Wait for new code; UI should support paste/autofill and reasonable entry time |
| TOTP repeatedly rejected | Clock skew; wrong account or wrong seed | Enable trusted time sync, check label; if bad seed suspected, re-enroll |
| First HOTP code works, later ones fail | Token and verifier counters drifted | Use bounded resynchronization flow with user verification |
| App missing after phone swap | Seed not transferred or no backup | Use protected backup authenticator/recovery; revoke old device |
| Hardware token displays nothing | Dead battery, damaged, or PIN-locked | Reissue per process; never ask user to share seed |
| User receives uninitiated OTP prompt | Possible phishing or unauthorized login attempt | Reject, inspect account/sessions, and report incident |

**Time zones are not an intrinsic cause of wrong TOTP codes** if both sides use accurate Unix time. Errors relate to **actual clocks**, parameters, or seeds; do not arbitrarily change time zones to fix codes.

## 9. Security Risks: Where Is OTP Still Weak?

| Threat | OTP App | Hardware OTP Token | Additional Mitigations |
|---|---|---|---|
| **Phishing/AiTM** | Codes can be relayed | Codes can be relayed | Use WebAuthn/FIDO2 when phishing resistance is required; train users to spot fake sites |
| **Seed exposure** | Malware, export, sync account | Provisioning, vendor, seed retrieval, or device compromise | Unique seeds; access controls, auditing, revocation, and seed replacement |
| **Code reuse** | Possible if verifier poorly designed | Possible if verifier poorly designed | Accept each OTP **only once within its valid lifetime** |
| **Guessing/brute force** | Short codes have a small space | Same | Per-account attempt limits, anomaly detection, appropriate backoff |
| **Lost device** | Phone lost/broken | Token misplaced/dead battery | Backups, locks or activation factors, timely revocation |
| **Helpdesk/recovery tricked** | Yes | Yes | Verify authenticator changes, approvals, audit logs, and notifications |
| **Login device compromised** | Can steal session, sometimes access seed | Does not necessarily leak seed, yet can still steal session/relay codes | Endpoint hardening and session protection; OTP does not prevent session theft |

### 9.1. Short Codes Cannot Be Guessed Without Limits

A six-digit code has **1,000,000** possibilities before other constraints apply. If a verifier accepts unlimited guesses, a strong seed key cannot prevent online guessing. **Verifier-side rate limiting** is essential, bound to the account/authenticator and covering parallel attempts; avoid indefinite lockouts that allow attackers to deny service to legitimate users.

### 9.2. The Seed Key Matters More Than a Momentary Displayed Code

A short OTP is only valid under limited conditions. **The seed is a long-term secret** capable of generating many future codes. If a seed leaks, an attacker can compute codes like a cloned authenticator. Never store seeds in logs, tickets, handover docs, or unencrypted backups. On the verifier, restrict which software/roles can retrieve seeds and protect them at rest and during processing.

## 10. Core Requirements for Verifiers and Services

When evaluating a system with OTP apps/hardware tokens, do not look only at the code-generation screen. **The verification server decides whether codes are accepted securely.**

| Control | Practical Implementation Requirement |
|---|---|
| **Unique and secret seed** | Generate independent, strong seeds per authenticator; protect in transit/storage, control access |
| **Protect OTP input channel** | Use authenticated, encrypted channels, e.g., properly configured HTTPS/TLS |
| **Verify right account** | Codes must match the authenticator **bound to the specific account**, never accept codes from other accounts |
| **Single-use OTP** | After acceptance, **never re-accept the same code within the same validity period**; update replay state race-free |
| **Attempt limiting** | Limit online guessing per account and context, with suitable monitoring/throttling |
| **TOTP window** | Choose bounded tolerance for clock skew and typing delay; wide windows increase risk |
| **HOTP resynchronization** | Small, controlled look-ahead window and additional verification steps if severely drifted |
| **Never leak codes** | Do not write OTPs/seeds into logs, analytics, support tickets, or error responses |
| **Revocation and replacement** | Lost devices or suspected seed exposure must disable the corresponding authenticator; new bindings must be verified |

**Note for multi-server deployments:** the store tracking “OTP already used” must be sufficiently consistent across verifiers/replicas. If two requests using the same OTP are concurrently accepted on two servers, the **one-time** property is broken, even if the TOTP algorithm itself is correct.

NIST SP 800-63B-4 distinguishes **single-factor OTP** and **multi-factor OTP** based on whether the authenticator checks an activation factor. Meeting AAL2 imposes further requirements; under NIST 2025, **an AAL2 verifier must provide at least one phishing-resistant option**. Simply appending TOTP after a password does not guarantee full AAL2 compliance; OTP cannot substitute for phishing-resistant AAL3 authentication.

## 11. Backup, Migration, and Account Recovery

Users will occasionally lose phones, break tokens, or switch devices. Without advance preparation, systems may be tempted to open reset paths weaker than the primary method.

### 11.1. Reliable Backup Options

- **Second registered authenticator:** an app on another device or a backup hardware token at an appropriate assurance level. Check whether it is truly independent or shares a sync account/single point of failure.
- **Recovery codes:** can be an option in a policy-governed recovery flow; not automatically equivalent to multi-factor OTP or achieving the same AAL. Instruct users on safe storage, limit usage, and revoke after use.
- **Controlled support workflow:** verify identity strongly enough before swapping authenticators, log decisions, and send change alerts; for privileged accounts, require elevated approval.

### 11.2. When Changing Phones

1. Authenticate via an existing valid method or an approved recovery workflow.
2. Enroll the **new app/device** with a verified seed and account binding, or use a compliant key sync mechanism if permitted by organization policy.
3. Test a newly generated code; **revoke the old app/device** if no longer used.
4. Notify the account owner, review suspicious sessions, and keep seed-free audit logs.

If the old device is suspected compromised, **do not merely copy the old seed to the new device** and assume safety: a stolen copy still produces codes. A new seed must be generated and the old seed revoked. For stolen hardware tokens, the account binding and serial of the lost token must be deactivated before handing over a replacement token.

### 11.3. Never Let One Recovery Channel Defeat All Factors

If a login screen requires password + OTP, yet anyone controlling the email address can turn off OTP immediately, email has become an **account takeover bypass**. Evaluate recovery methods by **the privileges they can grant**, not by friendly labels like “user support”.

## 12. Usability and Accessibility

Manually entering OTPs can be difficult for users with visual, motor, or memory/cross-device transfer challenges. Thus, usability is a **design requirement**, not an excuse to disable security.

| Difficulty | Appropriate Approach |
|---|---|
| Users without a smartphone | Issue hardware OTP tokens or another option meeting required assurance |
| Token screen too small | Choose tokens with accessible displays or authenticators compatible with assistive tools |
| Hard to copy six digits quickly | Support **full code pasting, autofill**, zooming, keyboard navigation, and screen readers; design reasonable acceptance windows |
| Users unable to hear voice prompts | Do not use voice OTP as the sole method; provide suitable alternatives |
| Unable to press physical buttons | Select alternative devices/apps with accessible activation mechanisms and UI |
| Device has no data connection | TOTP/HOTP can still compute codes locally, though connecting to the service is still needed for online verification |

**Do not block OTP copy/paste** on the belief that it improves security. Test the entire flow against **WCAG 2.2, Accessible Authentication (3.3.8/3.3.9)** and with real users. If organizational policy requires phishing resistance, an OTP token being convenient does not make it compliant; an **accessible, standards-compliant alternative** must be provided.

## 13. Choosing Between an OTP App and Hardware Token by Scenario

| Scenario | Potentially Suitable Option | Conditions to Verify |
|---|---|---|
| Employees with compatible devices and typical risk | TOTP app | App quality, seed protection, device swap, recovery, and required AAL |
| Employees barred from bringing smartphones into controlled areas | Hardware OTP token | Provisioning, verifier compatibility, lost/broken tokens, and support paths |
| Locations with poor cellular coverage | TOTP app or TOTP/HOTP token | Codes generate offline, yet the service still needs a verification connection |
| Users having trouble typing small codes | App with accessibility support, or tested alternative | Keyboard, screen reader, paste, time windows, and non-OTP options if needed |
| High phishing-risk or highly privileged admin accounts | **Prioritize evaluating WebAuthn/FIDO2** over manual OTP | Phishing-resistant protocol, AAL, enrollment, backup, and device policies |
| Organizations managing thousands of tokens | Choose by total lifecycle cost, not just per-unit price | Secure seed vault, serials, handover, revocation, batteries, logistics, and helpdesk |

You do not always need to pick **one** method for all users. A set of policy-compliant authenticators can be offered, provided **fallback paths do not lower the required assurance level**.

## 14. Case-Study Exercises

### Exercise 1 — HOTP or TOTP?

A device has a button; each press produces a new code. The user presses it 15 times without logging in, and on the next attempt the server rejects it. Identify the likely mechanism and explain why the system needs a **bounded** resynchronization mechanism.

**Hint:** This is classic HOTP behavior. The token counter advanced ahead of the verifier's counter. A bounded look-ahead window helps recover, but must not expand indefinitely because it increases the number of candidate codes tested.

### Exercise 2 — Does Hardware Stop Phishing?

An employee uses a password + hardware TOTP token. A fake login page asks for the displayed code and relays it to the real site. The token has a tamper-resistant shell and non-exportable seed. Distinguish **seed-theft protection** from **code-relay protection**.

**Guidance answer:** Hardware helps protect the seed, yet the OTP code can still be relayed; stopping phishing requires a verifier-bound protocol such as properly implemented WebAuthn/FIDO2.

### Exercise 3 — Unsafe Phone Migration

A user takes a screenshot of the provisioning QR containing the seed and saves it to a synced photo library; later the phone is lost. Identify the risk and appropriate recovery process.

**Answer:** The QR photo can allow restoring the seed so someone else can generate future codes. Check access logs, treat the seed as potentially exposed, revoke/enroll a new seed, and delete copies per procedure; do not just delete the account label in the app.

### Exercise 4 — Verifier Design

A verifier accepts the **same TOTP code twice** within one 30-second cycle and allows unlimited OTP attempts per connection. Identify two security flaws and their fixes.

**Answer:** Missing replay protection and rate limiting. Accepted codes/time steps must be recorded consistently across replicas and rejected within their validity window, with per-account attempt limits and anomaly monitoring.

### Exercise 5 — Accessibility Must Not Become a Bypass

A user has no smartphone. The system only supports a TOTP app, and helpdesk can remove MFA upon receiving an email. Propose an alternative and fix the recovery weakness.

**Guidance:** Provide a hardware token or other authenticator **meeting the required level**, properly enrolled and bound to the right person; recovery must perform independent verification with appropriate approval/auditing rather than relying solely on email.

## 15. Deployment and Operations Checklist

- [ ] Identify whether the system uses **HOTP** or **TOTP**, along with actual parameters and authenticator type.
- [ ] Every authenticator has a unique, strong seed protected during enrollment, storage, transit, and revocation.
- [ ] Do not confuse **OTP apps/tokens** with **FIDO2/WebAuthn keys**, or claim manually entered OTPs are phishing-resistant.
- [ ] Clearly distinguish single-factor OTP, multi-factor OTP, and pairing OTP with a password; never infer from device form factor.
- [ ] Enrollment verifies the right account, confirms the first OTP, and never records QRs/seeds in logs.
- [ ] Verifier uses protected channels, attempt limits, time/counter skew checks, and **never accepts reused OTPs**.
- [ ] Backup, app migration, token replacement, and revocation plans exist for lost devices or suspected seed exposure.
- [ ] Support and recovery workflows do not create a login path weaker than the required assurance level.
- [ ] Account for lost/dead phones, broken tokens, poor signal, provisioning costs, and accessibility.
- [ ] If policy requires phishing resistance, choose a **compliant authenticator/protocol** instead of trying to upgrade TOTP's security label.
- [ ] Monitoring, authenticator-change alerts, auditing, and scheduled reviews of deployed methods are in place.

## Official References

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): counters, verification, brute-force resistance, and resynchronization.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): seeds, time steps, clock skew, and code validity bounds.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): single-factor/multi-factor OTP, seed protection, verifiers, replay protection, AAL, and usability.
- [NIST SP 800-63-4 — Authenticator Examples](https://pages.nist.gov/800-63-4-Implementation-Resources/authenticator/): comparing OTP apps, hardware tokens, and phishing-resistant cryptographic authenticators.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): deployment, attempt limits, replay, recovery, and MFA threats.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles, specifically Accessible Authentication.
