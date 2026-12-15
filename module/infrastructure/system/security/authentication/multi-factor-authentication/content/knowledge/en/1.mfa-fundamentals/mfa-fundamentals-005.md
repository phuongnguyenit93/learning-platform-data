# MFA, Passwordless Authentication, and Protection Limits

Even a strong password can be stolen via fake login pages, malware, data breaches, or password reuse. **Multi-Factor Authentication (MFA)** adds one or more authentication proofs from different categories, reducing the likelihood that an attacker can take over an account using a single exposed credential. However, MFA is not an "absolute shield": some methods can still be phished for codes, pressured into approval, or bypassed through login sessions and recovery channels.

On the other hand, **passwordless authentication** removes the requirement for users to enter a password in a specific login flow. Passwordless does not automatically equate to MFA, and MFA is not necessarily passwordless. The two concepts address related problems yet **do not overlap identically**.

This lesson belongs to the **Multi-Factor Authentication Fundamentals** chapter in general system security. The content is independent of programming languages, products, or vendors: learners can apply these principles when evaluating personal accounts, enterprise systems, admin portals, mobile devices, and online services.

> **Core takeaway:** Evaluate an authentication mechanism by the **factors actually participating**, **spoofing/phishing resistance**, **session management**, and **safety of enrollment – recovery – revocation**, rather than merely by labels like "MFA" or "passwordless."

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences among **identification, authentication, authorization, and session management**.
- Recognize authentication factor categories: **something you know, something you have, and something you are**.
- Distinguish MFA, 2FA, two-step verification, passwordless, and phishing-resistant MFA.
- Evaluate pros and cons of SMS OTP, email OTP, TOTP, push, security keys, and passkeys.
- Understand foundational FIDO2/WebAuthn principles: asymmetric keys, challenges, service binding, and on-device user verification.
- Explain why **a passkey can be passwordless while simultaneously providing multiple factors**, yet not all passwordless methods satisfy MFA.
- Recognize limits against real-time phishing, session hijacking, on-device malware, help desk social engineering, and weak recovery workflows.
- Design minimum principles for MFA enrollment, backup devices, recovery, device switching, monitoring, and revocation.
- Select methods matched to each risk level without treating any single solution as optimal for everyone.

## 2. Before MFA: Four Commonly Conflated Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Identification** | "Who do you claim to be?" | Entering a username or email address |
| **Authentication** | "Can you prove control over that identity?" | Password, TOTP, passkey |
| **Authorization** | "After authentication, what are you allowed to do?" | Viewing invoices, managing users, altering settings |
| **Session management** | "How does the system maintain authenticated state?" | Session cookies, tokens, lifetimes, and revocation capability |

A service can use very strong MFA yet still suffer **authorization** flaws: an authenticated user can still read another account's data due to faulty access control. Conversely, a stolen session token can grant access without the attacker **needing to perform MFA again** if the system accepts that token.

```mermaid
flowchart LR
    A["Declare identity"] --> B["Authenticate<br/>password/MFA/passkey"]
    B --> C["Create login session"]
    C --> D["Check permissions<br/>on each resource"]
    D --> E["Permitted operation"]
```

**MFA protects primarily at the point of authentication and certain re-authentication moments**. It does not replace per-request permission checks, session protection, device safety, or incident response procedures.

## 3. What Is a "Factor" in MFA?

An authentication factor is a **category of evidence** showing that the person signing in has authority over an identity.

| Factor Category | Common Name | Examples | Notable Risks |
| --- | --- | --- | --- |
| **Something you know** | Knowledge | Password, PIN, secret answer | Guessed, leaked, recorded, or phished |
| **Something you have/control** | Possession | Physical security key, app holding OTP key, device with private key | Device loss, takeover, copying, or transfer of ownership |
| **Something you are** | Inherence | Fingerprint, face, suitable biometric traits | Sensor spoofing, error rates, hard to replace if biometric data leaks |

**Key points to remember:**

1. **Two passwords** are still two pieces of *knowledge* evidence, not MFA by themselves.
2. **Password + security question** are also typically two factors of the same type, insufficient to be called MFA merely for having two screens.
3. **Password + code from a TOTP app on a device** is a common MFA model: knowledge combined with control of an OTP device/secret.
4. **Password + code sent via SMS** is commonly treated as a form of MFA, yet weaker than methods cryptographically bound to the service; control of a phone number carries many risks.
5. **A fingerprint used to unlock a phone** does not by itself prove the website performed MFA. One must check whether the phone actually proved an authentication key to the service or merely unlocked an existing session.

Biometrics has a special trait: you cannot easily "change" a fingerprint like changing a password. In passkey systems, the fingerprint/face sensor typically **verifies the user on the device** and then authorizes the device to use a cryptographic key; the service typically **does not receive raw facial images or fingerprint templates** over the WebAuthn protocol. This differs from centralized biometric systems that directly collect and process biometric images/data.

### Factors Must Be Sufficiently Independent in Risk

MFA only has value when an attacker cannot easily defeat all factors via **the exact same event**. For example, if both password and verification codes are written in an unencrypted file, stealing that file undermines both. If a device is fully controlled by malware, having "two factors both residing on the device" must be assessed by key-protection mechanisms and attack scope, not merely input count.

**One device does not necessarily equal one factor.** A device can hold a cryptographic key and require the user to enter a PIN or verify biometrics locally to use the key; such an authenticator can satisfy a multi-factor model in a single interaction.

## 4. MFA, 2FA, and Two-Step Verification

- **MFA (Multi-Factor Authentication):** uses evidence from **at least two factor types** as required by the authentication mechanism.
- **2FA (Two-Factor Authentication):** the MFA case involving **two factors**.
- **Two-step verification:** describes the **number of UI steps**. Two steps do not necessarily correspond to two factor categories.
- **Step-up authentication:** requires stronger authentication when performing high-risk operations or when conditions change.

For instance, a website prompts for a password and then asks a security question. That is **two steps**, yet essentially still **one factor category**. Another website uses a passkey: the user performs one sign-in ceremony, the device checks PIN/fingerprint, and signs a challenge. In technical assurance, this can represent **multiple factors in one authentication flow**.

Do not just ask "how many times must the user click?" Ask **what evidence the server received and which attacks each piece of evidence resists**.

## 5. Passwordless and MFA Are Two Independent Axes

**Passwordless** describes signing in **without typing a traditional account password** in that flow. **MFA** describes the number of factor types and protective evidence. A system can fall into any cell of this matrix:

|  | **Does Not Satisfy MFA** | **Has MFA** |
| --- | --- | --- |
| **Has Password** | Password only | Password + TOTP app; password + FIDO key |
| **Passwordless** | Email magic link; a cryptographic key requiring presence only without user verification, depending on design | Passkey with mandatory user verification via PIN/biometrics and proper key-possession protection; another multi-factor passwordless mechanism |

Reading the matrix:

- **Password + TOTP:** has MFA yet still requires a password; OTPs can be phished into fake pages.
- **Password + FIDO/WebAuthn:** has MFA and provides better phishing resistance because cryptographic proof binds to the real service.
- **Passkey with user verification (UV):** can be both passwordless and satisfy multi-factor authentication via **key control + on-device PIN/biometrics**. Meeting specific assurance levels still depends on policy, authenticator, and key attributes.
- **Email-only magic link:** passwordless at the target website, yet neither MFA nor phishing-resistant by default. Its assurance depends on mailbox protection and link design.

**Not all passkey logins are identical.** If a key only requires touch/presence **without a user verification requirement**, that flow may prove **key possession only**. When assessing MFA requirements, check the user verification flag/attribute and system policy.

## 6. Comparing Common Authentication Methods

| Method | How Can It Be Used? | Resists Phishing on Fake Sites? | Main Limitations |
| --- | --- | --- | --- |
| **Password** | Single "knowledge" factor | No | Leaks, guessing, reuse, fake sites |
| **SMS OTP** | Supplements password | No | SIM swap, number hijacking, message redirection, typing codes into fake sites |
| **Email OTP / magic link** | Sign-in or recovery channel | Not by default | Compromised mailbox, forwarded links, phishing; email is not necessarily an independent factor |
| **TOTP in authenticator app** | Supplements password | No | Short codes can be phished and used immediately; seeds can be copied |
| **HOTP** | Counter-based OTP codes | No | Counter sync, phished codes, secret protection |
| **Push approve/deny** | Supplements password | Not by default | MFA fatigue, accidental approvals, context attacks |
| **Push with number matching** | Requires matching number from login request | Not equivalent to FIDO | Reduces blind taps, yet can still be tricked in sophisticated phishing flows |
| **FIDO2/WebAuthn key** | Supplements password or passwordless | **Yes** when origin/RP properly verified | Device loss, weak fallbacks, malware/sessions, UV config |
| **Synced passkey** | Passwordless, can support multiple factors | **Yes** per WebAuthn | Sync account and recovery, device policy, platform-managed key copyability |
| **Device-bound passkey** | Passwordless with keys non-exportable to other devices | **Yes** per WebAuthn | Device loss, need for backup options, operational cost |
| **Suitable smart card / certificate** | Authentication via certificate/cryptographic key | Possible, depending on protocol and verifier binding | PKI management, PINs, card readers, certificate lifecycle |
| **Standalone biometrics** | On-device or biometric-system verification | Not by default | Accuracy, spoofing, privacy, and how proof reaches the service |

The **phishing-resistance column** concerns whether login proof can be reused by a spoofed site. It **does not say the system cannot be attacked through any other avenue**. Even with phishing-resistant passkeys, stolen session cookies or malware-infected devices remain distinct risks.

## 7. Traditional MFA Flow with Password and OTP

Example of a service requiring password plus TOTP:

```mermaid
sequenceDiagram
    participant U as User
    participant S as Service
    participant A as OTP App
    U->>S: Enter username and password
    S-->>U: Prompt for OTP code
    U->>A: Check current TOTP code
    A-->>U: Display one-time code
    U->>S: Enter code
    S->>S: Verify code, expiry, and attempt limit
    S-->>U: Create session if valid
```

TOTP is popular because it needs no cellular signal or SMS at code-generation time. The app and server share a **secret issued at enrollment** and use time to generate periodically rotating codes. However:

1. Codes are entered into the **login interface**; users can be tricked into typing them on an identical-looking page.
2. If an attacker controls a phishing page forwarding credentials to the real service **in real time**, they can use the code during its valid window.
3. If the TOTP secret is copied or leaked, another device can generate identical codes.
4. If the app allows unlimited code attempts, the OTP mechanism weakens considerably.

Therefore, **TOTP is valuable MFA, yet not phishing-resistant MFA**. It raises a barrier over passwords alone, without creating cryptographic binding between the proof and the domain of the service being logged into.

## 8. Understanding OTP Correctly: One-Time Does Not Mean Unstealable

### TOTP – Time-Based One-Time Password

- Both sides share an enrolled secret and matching algorithm parameters.
- Codes rotate by **time step** (commonly a ~30-second cycle, though not a mandatory law).
- Verifiers must handle reasonable clock skew, limit attempt counts, and **prevent reuse of an already-accepted OTP** within its valid window when required by policy.
- If an account has multiple authenticators, manage each secret and lifecycle individually.

### HOTP – HMAC-Based One-Time Password

- Uses a **counter** instead of a clock.
- Both sides need proper counter synchronization or resynchronization mechanisms.
- Still an OTP, yet can still be phished and reused in time if the verifier lacks proper defenses.

### "One-Time" Is a Server-Side Verification Property

A short-lived code where the server **allows repeated reuse after acceptance** weakens security assurance. Likewise, sending too many OTPs continuously can confuse users or open extra attack vectors if the system lacks attempt and resend limits.

**Never use an OTP as a long-term identifier or resource access key.** OTP serves only a defined authentication ceremony; afterward, protecting access belongs to session/token mechanisms and authorization checks.

## 9. SMS, Email, and Push: Why Popular Yet Uneven in Protection?

### SMS OTP

Its advantage is broad accessibility without requiring an authenticator app. Its weakness is that **a phone number is not guaranteed proof that the right person controls the number**. Unauthorized SIM swaps, number porting, carrier social engineering, or lost devices can strip OTP control. Systems also depend on telecom networks, roaming, and message delivery.

SMS can serve as a transitional option before better methods are deployed, yet **should not be the sole strongest option** for admin accounts or high-risk resources. When adding or changing phone numbers, proper verification and protective delays/notifications are needed.

### Email OTP or Magic Link

Email has the advantage that nearly every user has one. Yet if a user's mailbox is compromised, attackers can receive both alerts and recovery links. Email is also phishable, and links can be forwarded.

**Email OTP is not inherently an independent factor** from the service password; it depends on how the mailbox, devices, and email sessions are protected. In many designs, email fits better as a controlled notification/recovery channel than strong MFA evidence.

### Push Notification

Users receive an "Allow/Deny" prompt. If an attacker already knows the password and repeatedly triggers prompts, users may grow tired and approve accidentally (**MFA fatigue / push bombing**).

Ways to reduce risk include:

- Displaying **location and device details** as helpful context, without treating IP geolocation as absolute proof.
- Using **number matching**, forcing users to match a number shown in the login flow they actually initiated.
- Rate-limiting repeated prompts, alerting on suspicious activity, and letting users report "I didn't request this."
- Training users to **deny requests they did not initiate**, even if they appear to come from the legitimate app.

Number matching **reduces** accidental taps, yet **does not create origin-based phishing resistance** like WebAuthn. Users can still be tricked into reading/entering a number on a fake page relaying the login.

## 10. What Does Phishing-Resistant MFA Mean?

**Phishing-resistant authentication** is designed so that a spoofed site or service **cannot capture user-supplied proof and use it to authenticate to the real service** merely by relaying typical values like passwords/OTPs.

A key property is **verifier name binding**: cryptographic proof binds to the legitimate verifier's identity, such as relying party ID/domain in WebAuthn or a suitable certificate-based authentication mechanism. A fake login UI on another domain cannot normally request the same valid authentication signature for the real service.

```text
Password + OTP:
  User can type secret/code into fake site
  → code can be forwarded by attacker to real site.

Properly verified FIDO2/WebAuthn:
  Browser/device binds request to origin + RP ID
  → fake site does not receive a valid signature for the real RP.
```

**Important limit:** "Phishing resistance" here protects the **authentication ceremony**, meaning attackers can still compromise devices, steal post-authentication sessions, abuse OAuth consent, manipulate users on the real app, or exploit weak account recovery.

## 11. FIDO2, WebAuthn, and CTAP: Different Roles

Common terms:

| Term | Role |
| --- | --- |
| **FIDO2** | Ecosystem of standards for modern cryptographic authentication, typically comprising WebAuthn and CTAP |
| **WebAuthn** | API/standard enabling services (relying parties) and browsers/clients to register and authenticate via public keys |
| **CTAP** | Client protocol communicating with external authenticators like USB/NFC/Bluetooth keys, per supported transport |
| **Authenticator** | Component holding the private key and generating signatures when auth conditions are met |
| **Relying Party (RP)** | Website/service needing to verify the user |
| **RP ID** | Service identifier used for key binding, typically related to the domain |
| **User Presence (UP)** | Presence/interaction action such as touching a key |
| **User Verification (UV)** | Authenticator verifying the user, e.g., via PIN or biometrics |

**User presence is not user verification.** Touching a key proves someone interacted with the key at that moment; it does not necessarily indicate the user entered a PIN or passed a biometric check. When a system requires MFA or high assurance, the user verification policy must be configured and **genuinely checked on the verifier side**.

## 12. How Do Passkeys Work?

A passkey is typically a WebAuthn/FIDO credential using an asymmetric key pair, with the private key protected by the authenticator and the public key registered with the service.

### Step A — Registration

1. The user has a sufficiently trusted registration context and requests creating a passkey for the account.
2. The service sends a challenge along with RP details to the client.
3. The authenticator creates or provisions a key-pair credential for the appropriate RP.
4. The device performs user verification if required by policy (PIN/biometrics).
5. The service receives the **public key, credential ID, and relevant metadata**, storing them for future authentication.

### Step B — Sign-In

1. The user navigates to the **legitimate service**, e.g., `https://accounts.example.org` (illustrative domain).
2. The service issues a fresh challenge and requests registered credentials.
3. The browser/device binds the request to the **origin and RP ID**.
4. The authenticator performs user presence/user verification as required and **signs authentication data** with the private key.
5. The service verifies the signature using the **stored public key**, along with challenge, origin, RP ID, and relevant flags/policies.
6. If valid, the service creates a session with permitted scope and lifetime.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Client
    participant K as Authenticator / Passkey
    participant R as Service (RP)
    U->>B: Open correct sign-in domain
    B->>R: Start authentication
    R-->>B: Fresh challenge + RP context
    B->>K: Request authentication for this RP
    K->>U: PIN / biometrics if UV required
    U-->>K: Verify on device
    K-->>B: Signature and authenticator data
    B->>R: WebAuthn result
    R->>R: Verify signature, challenge, RP ID, origin, UV
    R-->>B: Login session if valid
```

**No account password is typed or sent to the service in a true passwordless flow.** The private key is normally never exported to the RP; the service uses the public key to verify signatures. WebAuthn itself is an authentication protocol, **not replacing post-login session management or authorization**.

### Why Do Passkeys Resist Phishing Better Than OTPs?

In OTP flows, users can read a code and type it into a fake page. In WebAuthn, the **client/authenticator binds signing to the RP**, so a fake page on another domain cannot simply say "sign for the real service" and obtain a result the real service accepts, provided client and verifier adhere to WebAuthn rules.

This effectiveness depends on the service **verifying challenge, origin, RP ID, signature, and UP/UV per policy**, without leaving weak fallback login paths open for the same account.

## 13. Synced Passkeys vs. Device-Bound Passkeys

Passkeys are commonly categorized by key custody and portability:

| Property | **Synced passkey (syncable)** | **Device-bound passkey** |
| --- | --- | --- |
| Key location | Can sync across supported credential-manager ecosystems | Kept on designated authenticator/device, typically non-exportable |
| Recovery when changing devices | More convenient if sync account is safely recovered | Requires backup device or controlled re-enrollment workflow |
| Experience | Convenient for individuals across multiple devices | Suited to stricter hardware control requirements |
| Main risks | Sync account, recovery flows, and provider dependency | Device loss/damage or lack of backup devices |
| Non-exportability proof | Cannot assume keys are non-exportable | Can meet that requirement if authenticator/policy genuinely supports it |

**Both types can resist phishing** when used properly with WebAuthn; the primary difference is not RP-bound signing, but **key lifecycle and exportability/syncing**.

A synced passkey still requires evaluating cloud-account protection, user verification, device transfers, and recovery policies. For very high assurance requirements, organizations may mandate **device-bound hardware-protected credentials**, or even managed/attested devices per policy.

### Passkeys on Phones and Signing In on Another Machine

Some ecosystems allow using a passkey on a phone to authenticate on another computer via proximity protocols, QR scanning, or platform-supported flows. **Scanning a QR code is not by itself an authentication factor**; assurance comes from key-based authentication, user verification, and binding to the target service. Beware fake QR codes and unverified redirect flows.

## 14. When Is a Passkey Considered MFA?

Check what the passkey is proving:

- **Control of the private key:** factor in the possession/authenticator-control category.
- **PIN or biometrics on the authenticator:** the user verification step can add knowledge or inherence.
- **Verifier checking UV:** the service must require and verify user verification proof, not merely show a UI prompt.

When an authenticator proves cryptographic key control and requires on-device PIN/biometrics, it can act as a **multi-factor cryptographic authenticator** under suitable evaluation frameworks. Even so, **one should not infer from the word "passkey" that every sign-in automatically satisfies a specific assurance level**.

Cases to separate:

1. **Passkey + required and verified UV:** passwordless, can satisfy a multi-factor model.
2. **Touch-only security key (UP), no UV, no prior password:** may be single-factor possession auth only.
3. **Password + touch-only security key:** two evidence categories (password + key), can satisfy MFA even without a key PIN.
4. **Synced passkey where policy mandates non-exportable keys:** passwordless/phishing-resistant experience yet insufficient for a specific hardware requirement.

**Assurance is not calculated from user clicks.** Authenticator properties, key storage, UV, enrollment/recovery policies, and verifier checks must all be assessed together.

## 15. Distinguishing "Phishing-Resistant" from "Immune to All Account Takeovers"

A mechanism can be strong against **credential phishing** yet remain weak elsewhere.

| Threat | Password + TOTP | Proper Passkey/WebAuthn | Additional Controls |
| --- | --- | --- | --- |
| Fake page stealing password | Reduces risk vs. password-only, yet OTP can also be stolen | Prevents signature reuse on another origin | Block fake sites, phishing alerts |
| Real-time relay phishing | OTP can be used immediately | RP binding thwarts standard WebAuthn credential relay | Session protection and OAuth flow security |
| Password guessing | Adds OTP barrier | No account password in passkey flow | Rate limiting, anomaly detection |
| Session cookie theft | Bypassable post-login | **Still bypassable post-login** | Cookie/session hardening, re-auth, session hijack detection |
| Malware with privileges on device | Can grab codes/sessions | Can abuse sessions or actions while user is present | Endpoint security, patching, isolation |
| Help desk tricked into resetting MFA | Weak recovery can bypass MFA | Also bypassable via weak recovery | Independent recovery verification, auditing |
| Lost phone/key | Risk of lockout or abuse | Risk of lockout; PIN/UV and revocation limit impact | Backup authenticator, revocation |
| Admin assigns wrong permissions | MFA does not directly prevent | Passkey does not directly prevent | Authorization, RBAC, reviews |
| Post-login app vulnerabilities | MFA does not directly fix | Passkey does not directly fix | Secure development, access checks |

**There is no "turn on MFA and never get hacked."** MFA is one layer in protecting identities, sessions, devices, data, and operational workflows.

## 16. Session Hijacking: An Often Overlooked Limit of MFA

After a user authenticates successfully, services typically issue a **session cookie or token**. These values act as session credentials: they let the service recognize subsequent requests without forcing the user through MFA on every click.

If an attacker obtains a valid session cookie/token and the service accepts it, **subsequent requests may bypass MFA**. This is a fundamental limit, even for passkeys.

### Defenses at the Session Layer

- Use properly configured HTTPS/TLS to protect data in transit.
- Configure secure cookies (e.g., `Secure`, `HttpOnly`, `SameSite` where appropriate) and prevent XSS/CSRF.
- Enforce session lifetimes and idle timeouts suited to risk.
- Allow **signing out of all devices** and revoking sessions/tokens on suspicion.
- Monitor anomalous changes in device, behavior, and location to inform risk decisions.
- Require **re-authentication/step-up** when adding authenticators, changing recovery channels, moving large assets, or performing sensitive admin actions.
- When feasible, use **device-bound tokens/sessions or proof-of-possession keys**, rather than relying solely on easily replayed bearer tokens.

**Cookie flags do not replace fixing app vulnerabilities.** `HttpOnly` reduces scripts reading cookies, yet under XSS, malicious scripts can still act within the active session. Likewise, session binding and anomaly detection do not stop all abuse on their own.

## 17. On-Device Malware and the Difference Between Authentication and Actions

A malware-controlled machine can:

1. Read information the user views or types.
2. Trigger operations within an already-authenticated session.
3. Tamper with the signed-in browser or application.
4. Abuse permissions the real user possesses.

Even when a passkey's private key cannot be exported from hardware, an attacker on the device can still seek to abuse an **open session** or trick the user into approving unintended actions. Stealing a private key and **abusing a valid session** are two different things.

For high-value actions, consider **contextual transaction confirmation**: clearly displaying destination account, amount, or permissions being granted, requiring review and policy-based verification. A generic "Approve" tap is insufficient to prove user consent to transaction details if the UI/device is untrusted.

## 18. Account Recovery as an MFA Bypass

A system requiring a FIDO2 key to sign in yet allowing **"Forgot key? Just use an email code"** to completely replace the strong factor can have far lower assurance than the main login screen.

Common bypasses:

- Resetting a password via email and **automatically dropping MFA** right after reset.
- Support removing MFA based only on name, birth date, or public details.
- Allowing new phone numbers to be added without re-authentication or notifying an independent channel.
- Allowing new passkeys/trusted devices to be created using a stolen old session.
- Storing recovery codes alongside passwords or sending them to a compromised channel.
- Failing to revoke old authenticators after device replacement or account offboarding.

**How strong the recovery path is forms part of authentication assurance.** If any account can easily downgrade to SMS/email, passkey phishing resistance can be severely undermined across the **entire account lifecycle**.

### What Does a Good Recovery Process Need?

1. Pre-registered backup methods, such as a **second security key or allowed backup passkey**.
2. Risk-appropriate proof of account ownership, never relying solely on easily found data or suspect channels.
3. Waiting periods, extra approval steps, or staff review for high-risk accounts when policy mandates.
4. Notifications via an **independent channel** on recovery or MFA changes.
5. Temporary restriction of sensitive actions post-recovery where suitable.
6. Logging who requested, who approved, old/new methods, and added/removed devices.
7. Revoking untrusted sessions and authenticators.

Do not make recovery so convoluted that users seek unsafe shortcuts; design a process that is **both solid and practically supportable**.

## 19. Enrolling MFA/Passkeys Properly

**Enrollment (registering an authenticator)** binds a new factor to an account. This can be when attackers attempt to establish persistent access after slipping into a temporary login session.

A trustworthy enrollment flow should:

| Step | Protection Purpose |
| --- | --- |
| Confirm user is authenticated strongly enough | Prevent strangers from binding devices to the account |
| Require step-up before adding new factors | Limit hijacked sessions from taking over the account |
| Generate fresh, time-limited, account/flow-bound challenges | Prevent reusing credentials from another flow |
| Verify the authenticator works | Avoid storing untested backup factors |
| Record clear device/method details and timestamps | Support review/revocation |
| Send enrollment alerts via existing channels | Detect unauthorized enrollments |
| Allow canceling/revoking newly added factors | Provide remediation for mistaken enrollment |

For TOTP, initial provisioning codes/QR codes containing secrets must be treated as **sensitive secrets**: never logged, sent over public channels, or kept long in shared folders. For WebAuthn, inspect registered credential properties, user verification policies, and handle authenticator changes appropriately.

## 20. Backup Devices, Switching Machines, and Decommissioning

Strong MFA without a lost-device plan can lock out the owner permanently. Conversely, overly weak backups become a new attack vector.

**For individuals:**

- Register at least one suitable backup suited to the service and risk level, if supported.
- Store recovery codes separately and securely, apart from passwords/devices being recovered.
- Verify recovery works before replacing or selling a device.
- Upon losing a device: sign in via a remaining trusted method, revoke old authenticators/sessions, and review activity.

**For organizations:**

- Maintain processes to issue, replace, transfer, and revoke keys for staff.
- Maintain suitable backups for critical admin accounts, avoiding single points of failure.
- When staff leave, revoke associated authenticators, sessions, API tokens, and access rights.
- Govern whether passkeys sync to personal accounts or org-managed accounts per policy.
- Maintain tightly controlled, permissioned, audited emergency recovery—never uncontrolled "backdoor" accounts.

**Deleting a key from an account UI usually means the service stops accepting that credential.** Server-side deletion differs from deleting a copy on a device or sync account; understand both sides of the lifecycle.

## 21. Step-Up Authentication and Risk-Based MFA

Not every action requires the same assurance. A service may permit viewing low-sensitivity info within an existing session, yet require re-authentication before:

- Transferring funds or adding beneficiaries.
- Changing recovery email/phone numbers.
- Disabling MFA, deleting passkeys, or adding new authenticators.
- Granting admin rights, exporting sensitive data, or changing security policies.
- Signing in from an unusual device or context.

```mermaid
flowchart TD
    A["Login / action request"] --> B{"Evaluate risk"}
    B -->|"Normal"| C["Authenticate per baseline policy"]
    B -->|"High / sensitive action"| D["Step-up: stronger evidence"]
    C --> E["Session with appropriate permissions"]
    D --> F{"Re-authentication succeeded?"}
    F -->|Yes| G["Allow action within verified scope"]
    F -->|No| H["Deny / report / recovery support"]
```

A **risk-based/adaptive authentication** engine can look at device signals, approximate location, behavior, IP reputation, or session history. These signals are strictly **risk-evaluation inputs**, never becoming independent authentication factors themselves. Attackers can spoof signals, use familiar devices, or hijack a valid session.

**Step-up should re-authenticate for the exact sensitive task being protected**, especially when modifying MFA, adding devices, or executing high-value transactions.

## 22. Assessing Assurance Levels: Don't Equate "MFA Enabled" with Certification

NIST SP 800-63B defines **Authenticator Assurance Levels (AAL)** to classify authentication assurance in applicable contexts. When applying these levels, read the **exact standard version and sector/organizational requirements**, rather than self-labeling:

| Concept | General Meaning |
| --- | --- |
| **AAL1** | Lower assurance, may rely on single-factor auth per standard requirements |
| **AAL2** | Requires multi-factor authentication and prescribed controls |
| **AAL3** | Higher assurance, strict specific requirements for cryptographic authenticators, key protection, and related properties |

**One cannot conclude "passkey = AAL3."** A synced passkey may fit many protection goals, yet **exportable/syncable keys** do not automatically satisfy non-exportability requirements of high assurance levels. Nor can one conclude "TOTP = always AAL2" without checking the full authentication ceremony, key management, attempt limits, lifecycle, and supplementary conditions.

For systems subject to industry standards or regulations, assess authentication methods alongside **identity proofing, recovery, sessions, logging, authenticator lifecycle, and device requirements**. A marketing "MFA-enabled" badge is not compliance documentation.

## 23. Choosing Methods by Context

No single method fits all users and all resources. The table below offers **risk-assessment guidance**, not replacing industry policy or legal requirements.

| Context | Preferred Option When Feasible | Points to Watch |
| --- | --- | --- |
| Critical personal email accounts | Passkey with UV or FIDO2 key; with backup | Email is often the recovery channel for many other accounts |
| System administration portals | Phishing-resistant MFA, preferring managed keys and tight recovery | Sessions, admin rights, devices, and logging matter as much as auth |
| Employees using enterprise services | Passwordless passkeys/keys suited to device ecosystem | MDM, onboarding, offboarding, lost-device support |
| Consumer services without FIDO support yet | TOTP or fatigue-mitigated push rather than password-only | Acknowledge phishing risk; drive method upgrades |
| Users without smartphones | Security keys, smart cards, or usable alternatives | Accessibility, backup devices, and cost |
| Shared-device environments | Person-bound credentials and session logout/revocation | Never share PINs/devices/credentials loosely |
| Non-interactive service accounts | Managed machine attestation/certificates/workload keys | "Human MFA" does not replace non-human identity protection |
| Systems operating under limited connectivity | Cryptographic keys or TOTP designed for offline use | Time sync, backup workflows, and verifier connectivity |

**For privileged user accounts**, prioritize phishing-resistant methods over relayable OTPs. Still, final decisions must weigh resources, supported hardware, recoverability, and target assurance levels.

## 24. Real-World Illustrative Scenarios

### Scenario A — Account with Password and SMS OTP

A user enabled SMS OTP and assumes their account is safe even if they enter their password on a fake site. The attacker presents an OTP screen and relays the code to the real website immediately after the user types it.

**Analysis:** This is still conventional MFA, yet **not phishing-resistant**. Users must avoid entering info on unfamiliar origins; services should prioritize FIDO/WebAuthn where supported and monitor anomalous sessions.

### Scenario B — Passkey Enabled Yet Recovery Uses Email Only

An enterprise requires passkeys to sign in, yet support can remove a passkey when a caller reads a few easily found HR details.

**Analysis:** Primary login protection is strong, yet **the recovery workflow can create a weak bypass**. Stronger independent verification, support policy, approval trails, and MFA-change alerts are needed.

### Scenario C — Employee Signs In with FIDO Key on Malware-Infected Machine

The attacker lacks the private key, yet controls the device and acts inside the browser session.

**Analysis:** Phishing resistance does not stop **session abuse**. Endpoint protection, session binding/revocation, authorization, and re-verification for critical actions are needed.

### Scenario D — User Relies Solely on Synced Passkeys

A user upgrades phones and restores passkeys through a sync account without resetting passwords on every site.

**Analysis:** This is the UX advantage of synced passkeys. Risk shifts to protecting the sync account and device recovery flow. For roles requiring non-exportable keys, consider device-bound credentials.

### Scenario E — QR Sign-In on a Public Device

A user sees a QR code presented as "sign in with passkey," yet the code came from an untrusted message.

**Analysis:** Never assume scanning any QR code is safe. Confirm a **user-initiated login flow**, the target service, and verification details. QR is a transport/handoff mechanism, not independent security proof.

## 25. User Experience and Accessibility Design

Strong authentication that blocks users from signing in encourages policy circumvention. Account for:

- Users without smartphones, compatible hardware, or reliable mobile coverage.
- Users with motor, visual, or biometric impairments, or who decline to provide biometrics.
- Gloves, injuries, unusable fingerprints, or damaged sensors.
- Traveling staff, international roaming, or changing phone numbers.
- Organizations with shared workstations, shift accounts, or port-locked devices.
- Elderly users or users requiring assistance.

**Biometrics should not be the sole option if users cannot or prefer not to use them.** A passkey authenticator can support a **PIN** instead of biometrics, depending on the device. Provide valid alternatives **without downgrading the account's overall security assurance**.

When users receive an MFA prompt they did not create, UIs should offer easy paths to **deny, report the incident, and inspect account activity**—never pressuring "approve to finish signing in" when context is unclear.

## 26. Privacy and Sensitive Data to Protect

Authentication involves multiple types of sensitive data:

| Data | Risk | Handling Principle |
| --- | --- | --- |
| Passwords | Exposure and reuse elsewhere | Never store plaintext; use proper password hashing resisting guessing |
| TOTP/HOTP seeds | Secret copying to generate future codes | Protect secrets, access control, and lifecycle |
| FIDO/WebAuthn private keys | Loss of key control | Keep inside authenticator/supported protection; never transmit to RP |
| Public keys / credential IDs | Account/credential correlation | Store purposefully with suitable protection and access controls |
| Biometric templates | Hard-to-change personal data | Prefer on-device verification; avoid collecting raw data unnecessarily |
| Recovery phone/email | Exposure and channel hijacking | Mask display; verify upon changes |
| Session tokens/cookies | Session hijacking | Protect in transit/storage, bound lifetimes, and revoke |
| Auth logs | Can expose IP, location, identity, device | Minimize collection, restrict access, manage retention and audits |

In standard WebAuthn, **the service verifies signatures with public keys** and needs no fingerprint/facial images to authenticate. Even so, the service must manage credential metadata, logs, and privacy appropriately.

Never place OTPs, seeds, recovery codes, session tokens, or private keys into error emails, support tickets, shared screens, or unauthorized logging systems.

## 27. Testing MFA with Authorized Test Cases

When evaluating a service you manage, test in an **authorized environment** with test accounts. Never use other people's accounts or test against systems without authorization.

| Test Case | Expected Outcome |
| --- | --- |
| Valid password, wrong second factor | No session created at required authentication level |
| Expired OTP | Denied |
| Already-used valid OTP in old window | Disallowed for reuse if policy mandates one-time verifier |
| Repeated OTP attempts | Rate-limited by account, context, and policy |
| Uninitiated push prompt | User denies; system provides reporting path |
| WebAuthn response for different RP/origin | Rejected by verifier |
| Stale WebAuthn challenge | Rejected |
| WebAuthn requiring UV without user verification | Rejected |
| Successful passkey login | Grants only policy-approved permissions and session |
| Reusing revoked session | No longer accepted |
| Adding new factor on low-assurance session | Requires step-up or extra verification |
| Deleting last remaining factor | Does not leave account without valid authentication methods |
| Changing recovery phone/email | Proper verification, alerts, and logging |
| Lost device | Tested, secure backup workflow available |
| Support staff resetting MFA | Identity check, approval, and audit logging |

**Do not use "percentage of users with MFA enabled" as the sole security metric.** Organizations must also track **phishing-resistant MFA adoption**, fallback channels, blocked attacks, reset requests, session incidents, and exceptions.

## 28. Rollout Status and Useful Metrics

To know whether MFA policies genuinely improve security, track:

- Share of accounts with an appropriate multi-factor mechanism enabled.
- Share of admin accounts using phishing-resistant methods.
- Share of sensitive logins or actions properly re-authenticated.
- Count of unsolicited push prompts received by users.
- Count of MFA recovery requests, resolution times, and escalation rates.
- Count of accounts with only one authenticator and no backup.
- Share of inactive accounts still retaining active sessions/tokens/keys.
- Incidents stemming from phishing, session hijacking, SIM swaps, and fraudulent resets.
- Experience: legitimate login failure rates, users unable to access methods.

Metrics must be **interpreted in context**: high MFA percentages do not mean low risk if everyone retains an easily hijacked SMS fallback or support can drop MFA unchecked. Ensure telemetry respects privacy and avoids turning behavioral metrics into excessive surveillance.

## 29. Misconceptions Needing Immediate Correction

| Misconception | Accurate Understanding |
| --- | --- |
| "MFA is entering two passwords." | Two pieces of evidence in the same category do not create MFA. |
| "Two UI steps are always 2FA." | Step count and factor categories are different concepts. |
| "Passwordless is always stronger than MFA." | Passwordless only means no password; strength depends on the method. |
| "Enabling TOTP stops all phishing." | TOTP can be solicited and relayed in real time. |
| "Number matching is phishing-resistant MFA." | It lowers push fatigue yet lacks cryptographic RP binding. |
| "Passkeys are always just one factor." | A passkey with UV can be a multi-factor authenticator. |
| "Any passkey satisfies AAL3." | Specific requirements—especially key protection and exportability—must be met. |
| "Scanning a QR code means authenticated." | QR is part of a flow; assurance comes from authenticator, UV, and RP binding. |
| "Fingerprints are sent to the website on every login." | Under standard WebAuthn, biometrics are processed on the authenticator/device. |
| "Protecting the private key suffices against malware." | Malware can still abuse authenticated sessions or legitimate actions. |
| "Changing password invalidates all sessions." | Sessions/tokens and authenticators must be revoked per separate policy. |
| "MFA is pointless because session attacks exist." | MFA sharply reduces an important risk class; pair it with session and endpoint defenses. |
| "Account recovery is just a customer support matter." | Recovery determines the overall security assurance of the account. |
| "One good method fits all users." | Account for risk, devices, accessibility, and applicable regulations. |

## 30. Case Exercises with Answers

### Exercise A — Classifying a Login Flow

A service requires users to enter a password and then a code from a TOTP app.

**Question:** Is it passwordless? Is it MFA? Is it phishing-resistant?

**Answer:** Not passwordless; it is MFA if password and TOTP are verified properly; **not** phishing-resistant because codes can be entered on a fake site and relayed.

### Exercise B — A Passkey with PIN

A user signs in without an account password. The authenticator holds the private key, prompts for an on-device PIN, and the service checks the WebAuthn response and UV flag per policy.

**Question:** Is this passwordless or MFA?

**Answer:** It is **passwordless** and **can satisfy multi-factor authentication** via key control plus authenticator PIN. Claiming compliance with a specific assurance level requires checking standard rules, key protection, enrollment, and recovery.

### Exercise C — Touch-Only Key

A service allows signing in with a cryptographic key requiring only a touch, with no PIN/biometrics and no prior password step.

**Question:** Can the system claim it uses MFA?

**Answer:** Should not claim by default. The flow may prove **key possession/presence only**. If MFA is required, the system needs an extra factor or an authenticator verified as multi-factor per policy.

### Exercise D — Stolen Session Cookie

An account uses a very strong passkey, yet an attacker holds a valid session token.

**Question:** Why can the attacker gain access without the passkey?

**Answer:** Because authentication happened at session creation. If the service accepts bearer tokens without re-verification, attackers can abuse the session. Session protection, revocation, device controls, and step-up for sensitive actions are needed.

### Exercise E — Support Resets MFA

An admin account requires a FIDO2 key, yet support staff can remove the key when a caller cites the right phone number and department.

**Question:** Where is the weakness?

**Answer:** **Recovery/reset workflow**. Easily known details do not equal sufficiently strong identity proof. Independent verification, approval workflows, logging, and change notifications are needed.

### Exercise F — Losing the Only Device

A user has only one device-bound passkey; the device is lost or broken.

**Question:** What preparation is needed before an incident?

**Answer:** Enroll a suitable backup method, securely manage recovery codes if supported, and understand the account recovery workflow. For organizations, issue two keys or maintain strict identity-recovery processes.

## 31. Checklist for Assessing an MFA or Passwordless System

- [ ] Distinguished identification, authentication, authorization, and session management.
- [ ] Explicitly identified **which factors are actually checked**, not just counted screens.
- [ ] Independently classified flows as **passworded/passwordless** and **single-factor/multi-factor**.
- [ ] Evaluated whether methods resist phishing via **cryptographic service binding**.
- [ ] If using WebAuthn, the verifier checks challenge, origin, RP ID, signature, and UP/UV per policy.
- [ ] Distinguished synced passkeys from device-bound credentials and checked hardware requirements.
- [ ] If using OTP, enforced attempt limits, lifetimes, replay protection, and secret protection.
- [ ] If using push, mitigated MFA fatigue, repeated requests, and provided unfamiliar-prompt reporting.
- [ ] Assessed risks of phone numbers and email as authentication/recovery channels.
- [ ] Adding/removing authenticators and changing recovery channels require suitable step-up.
- [ ] At least one controlled lost-device plan exists without creating a weak bypass.
- [ ] Can revoke old passkeys/keys, login sessions, and tokens when risk is detected.
- [ ] Separate authorization checks exist, never treating MFA as permission for all post-login resources.
- [ ] Session cookies/tokens are protected with suitable timeouts and revocation.
- [ ] Policies cover malware-infected endpoints, user support, and sensitive transaction verification.
- [ ] Accounted for users unable to use biometrics, lacking smartphones, or working offline.
- [ ] OTPs, seeds, recovery codes, private keys, or session tokens are never logged to unauthorized logs.
- [ ] Auditing, enrollment/recovery alerts, and authorized testing processes exist.
- [ ] For compliance mandates, verified against current standard versions and actual assurance levels—not marketing labels.

## Takeaways

- **MFA combines factor categories; passwordless omits the account password in the login flow.** These are two distinct dimensions.
- **OTPs and push significantly improve on passwords alone, yet do not inherently resist phishing.**
- **FIDO2/WebAuthn/passkeys** use public-key signatures and service binding to block credential reuse on fake sites.
- **A passkey with user verification** can be both passwordless and multi-factor; inspect mechanisms, UV flags, policies, and target assurance levels.
- **Synced and device-bound passkeys differ in key lifecycle/management**, not in WebAuthn's phishing-resistance principle.
- **MFA does not by itself stop session hijacking, malware, misconfigured permissions, or weak recovery paths.**
- **Identity security is a lifecycle:** enrollment → usage → re-authentication → backup → recovery → revocation → auditing.

### Key Terms

| Term | Short Explanation |
| --- | --- |
| **Authenticator** | Device or component generating authentication evidence |
| **Verifier** | Component checking authentication evidence |
| **Relying Party (RP)** | Service relying on authentication results to accept an identity |
| **Challenge** | Fresh challenge data used in one cryptographic authentication attempt |
| **RP ID / origin** | Service identifier and app origin context checked by WebAuthn |
| **UP / UV** | User Presence / User Verification |
| **TOTP / HOTP** | Time-based / counter-based one-time passwords |
| **Passkey** | Cryptographic credential based on FIDO standards for convenient sign-in |
| **Device-bound** | Key bound to an authenticator/device per a specific management mechanism |
| **Syncable** | Key that can sync across a corresponding credential-management ecosystem |
| **Step-up** | Requiring stronger authentication at high-risk moments |
| **AAL** | Authenticator Assurance Level – assurance level per applicable standard frameworks |
| **Session hijacking** | Stealing or abusing an already-authenticated session |

### References

- [NIST Digital Identity Guidelines – Authentication and Authenticator Management (SP 800-63B)](https://pages.nist.gov/800-63-4/sp800-63b.html): factor definitions, assurance levels, cryptographic authenticators, phishing resistance, and authentication lifecycles; consult the version applicable in the organization.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): passkey concepts, user rollout, and FIDO ecosystem.
- [W3C – Web Authentication: WebAuthn](https://www.w3.org/TR/webauthn-3/): WebAuthn ceremony, credentials, RP ID, origin, challenges, and user verification.
- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP principles.
- [IETF RFC 4226 – HOTP: HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): HOTP principles.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method selection, MFA risks, enrollment, and recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie/session security, lifetimes, and session revocation.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): re-authentication, attempt throttling, and login flow protection.

> **Usage note:** The recommendations in this lesson are foundational knowledge for evaluating authentication security. When designing a system with legal mandates or specific identity assurance levels, always verify against **currently effective standard versions** and organizational policies before asserting compliance.
