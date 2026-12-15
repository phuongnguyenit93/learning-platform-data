# Enrollment Guidance and Helping Users Understand Authentication Requests

A user is asked to enable multi-factor authentication (MFA), yet the screen only says "Scan the QR code to continue." They do not know **why an extra step is needed**, which app to use for scanning, whether the QR code is a secret, or what to do when changing phones. After enrollment, an unexpected "Approve?" notification appears; because they were never guided on how to recognize a legitimate request, the user may approve it by mistake. Here, **an unclear experience has become a security risk**.

Good MFA design must help users **understand accurately, act correctly, and continue using the service** across different devices, accessibility needs, and circumstances. The goal is not merely to increase the MFA opt-in rate, but to create a process that **enrolls the right account and the right authenticator, verifies them, provides a fallback option, and guides users on recognizing suspicious requests**.

This lesson belongs to the **User Experience and Accessibility** chapter, in the module exploring the fundamentals of MFA and related factors. This is **general information security** knowledge, independent of programming language, vendor, or any specific device.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain MFA to newcomers in plain language **without promising absolute security**.
2. Design an **introduction → method selection → enrollment → verification → backup → completion** journey with clear states.
3. Write concise, technically accurate guidance for **passkeys/security keys, TOTP apps, push notifications, and channel-delivered codes**.
4. Design authentication request screens that display **the account, service, action, and initiation context**, helping users know when to deny.
5. Create valid pathways for people without smartphones, unable to use biometrics, with visual/hearing impairments, with motor difficulties, or who rely on assistive technology.
6. Design error handling, timeouts, lost-device handling, and recovery **without downgrading security outside policy**.
7. Evaluate quality using accessibility testing, user testing, and appropriate security-operational metrics.

## 2. How Should MFA Be Explained?

MFA is a process that checks **two or more distinct authentication factor categories**, commonly classified into:

| Factor category | Plain-language explanation | Examples |
| --- | --- | --- |
| **Something you know** | A secret that only authorized individuals should know | A password or PIN used as a knowledge factor in an appropriate mechanism |
| **Something you have/control** | A registered authenticator or key | A security key, code-generating authenticator, or device holding a private key |
| **Something you are** | A biometric characteristic verified by an appropriate mechanism | Fingerprint or face in a user verification process |

**Do not count the number of screens to conclude that MFA is present.** Two passwords are two steps, yet they still belong to the same "something you know" category. A code sent to email does not by itself prove an independent high-assurance possession factor; one must examine how the email account is actually protected and the verification mechanism used. With passkeys, a PIN or biometric may be used to **unlock the use of a key on the device**, which does not mean the service receives a copy of the fingerprint or facial image.

### 2.1. Short Explanation Template Before Starting

> **Protect your account with an additional verification method**  
> Once enabled, the service may ask you to use a passkey, security key, or another registered authentication method. This reduces the risk of someone else signing in simply by knowing your password. You will be guided through setup, test verification, and preparing a way to regain access if you lose your device.

The message should immediately answer three questions: **Why is it needed? What do I need to prepare? What happens after enabling it?**

Avoid statements such as "Enabling MFA makes your account unhackable" or "Just scan the QR code for total security." MFA reduces risk, but accounts can still be compromised via phishing, session hijacking, seed exposure, or recovery abuse.

## 3. Three Experience Design Principles

1. **Be true to the security semantics.** Make it clear whether the user is registering an authenticator or verifying a sign-in request; do not reuse a generic "Confirm" button for every kind of action.
2. **Offer suitable choices.** Supported methods must satisfy the **service's assurance policy** and the user's circumstances; never assume everyone has a phone, camera, SIM, or the ability to use biometrics.
3. **Reflect accurate state feedback.** "QR code scanned," "Key created on device," and "Service verified and activated successfully" are **different states**.

Principles covering content, UI, and accessibility **do not replace verifier-side controls**. If the backend allows adding a key to the wrong account, a polished UI cannot fix that security flaw.

## 4. The MFA Enrollment Journey: Six Clear Steps

~~~text
   1. INTRODUCTION
      Benefits, impact, and what to prepare
             |
             v
   2. METHOD SELECTION
      Methods aligned with policy and user needs
             |
             v
   3. ENROLLMENT AUTHORIZATION
      Correct account/tenant, reauth if required by policy
             |
             v
   4. AUTHENTICATOR SETUP
      QR/app/security key/passkey per method
             |
             v
   5. SETUP VERIFICATION
      Verifier checks proof, binding, and state
             |
             v
   6. BACKUP AND COMPLETION
      Recovery options, final confirmation, usage guidance
~~~

**Step-transition rule:** each step should include a **purpose-describing heading, progress indicator, action instructions, error handling, and a back/cancel button when safe**. Only display "MFA enabled" after the verifier has actually confirmed that the authenticator is registered and activated for the right account.

### 4.1. Set Expectations Before Requesting Action

Example:

> **Step 1 of 4 — Choose an authentication method**  
> You will set up a method used when signing in or making sensitive changes. This process requires access to the authenticator you choose. If you do not have a smartphone, review the other options supported by your organization.

Do not force users through multiple long warning screens before letting them know what device is needed, or reveal requirements only at the final step.

## 5. Enrolling Under the Right Account and Organization

A single person may manage personal accounts, work accounts, and multiple tenants. The enrollment UI must show **which account is about to be bound to the new method**.

| Information | Purpose | Notes |
| --- | --- | --- |
| Recognizable account identifier | Prevent enrolling under the wrong account | Email can be partially masked while remaining distinguishable |
| Service/tenant name | Prevent confusion across multiple organizations | Display only names authoritatively determined by the service |
| Operation type | Distinguish initial enrollment, adding a backup, or replacing a factor | Adding a method grants future sign-in capability |
| Authenticator name/label | Help with later management | A user-chosen label **does not prove** device identity |

Example:

> **Add a sign-in method**  
> Account: **l\*\*\*@example.invalid**  
> Organization: **Workspace Group A**  
> Once completed, this method can be used to authenticate for the account above.

For **adding or replacing an authenticator**, the service often requires **reauthentication/step-up** according to the risk level. Users must be given a clear explanation—"We need to verify you again because you are changing how you will sign in later"—rather than a vague error message.

## 6. Choosing a Method: Security First, User Fit Second

Do not present methods as equal-looking buttons without stating **required hardware, security boundaries, and the impact of losing the device**.

| Method | User-facing explanation | Preparation | What must be stated clearly |
| --- | --- | --- | --- |
| **Passkey** | Uses a sign-in key managed by a device or passkey manager | Supported device or environment | Can be verified with local PIN/biometrics; some passkeys may sync |
| **FIDO2 security key** | Uses a physical key over a supported port or connection | Compatible key and ability to use it with the device | A backup key should be prepared per policy; lost keys must be revoked |
| **TOTP app** | An app that generates time-based codes after setup | Device with an authenticator app; secure way to transfer seeds | Usually works offline to generate codes after setup; manually entered codes are not inherently phishing-resistant |
| **Push approval** | Receive a prompt and approve/deny in a registered app | Suitable device/app/connectivity | Approve only when you just initiated the request and the context matches |
| **SMS/voice OTP** | Receive a service-sent code via phone number | Active number capable of receiving texts/calls | Carrier-dependent; subject to SIM-swap/forwarding risks and may be restricted by policy |
| **Email code** | Receive a code or link in a mailbox | Access to the email account | Not considered by itself an independent high-assurance MFA possession factor |

**Prefer phishing-resistant methods when appropriate for the risk and deployment capability**, such as properly implemented and verified WebAuthn/FIDO2. Never promise that "a security key protects against every incident": active sessions, compromised endpoints, weak recovery flows, and misconfigured permissions still require controls.

### 6.1. When a Method Cannot Be Used

If a user lacks a smartphone, cannot use a camera, has no cellular signal, or cannot perform biometrics, the interface must provide a **policy-permitted alternative** or a **managed support path**, rather than defaulting to "borrow someone else's phone."

The alternative must **maintain the target assurance level**. Simply because a method is easier to use does not justify lowering the security requirements of an administrative account without an approved process.

## 7. Guiding Passkey and Security Key Enrollment

### 7.1. Clear Phrasing for Passkeys

> **Create a passkey for this account**  
> Your device or passkey manager will guide you through creating a key. You may be asked for a PIN, fingerprint, or face scan to verify on your device. The service uses cryptographic proof to verify sign-in; we normally do not receive raw fingerprint templates or facial images through this verification step.

**Key UX points:**

- Explain that **an OS or browser dialog may appear** and is not a website error.
- When multiple choices appear (save on device, password manager, use a physical key, or use another device), describe the differences in plain language rather than relying solely on technical jargon.
- If a phone is used to authenticate on a computer, explain that this may be **cross-device authentication**, without assuming the passkey was copied onto the computer.
- After enrollment, display a recognizable label, registration date, and instructions for **managing/revoking** the credential.
- If the user cancels the dialog, keep the state **incomplete**; do not report "Registered" just because the device started displaying the key creation prompt.

### 7.2. Physical Security Key Guidance

> **Use a security key**  
> Connect your key as shown on screen. When prompted, touch it or verify with a PIN according to your key's mechanism. If the key is not recognized, check compatibility or choose another supported method.

Do not assume every key has a touch sensor, PIN, or NFC; base instructions on the **actual capabilities of the authenticator**. Always distinguish the **key being registered** from the **device running the browser**.

## 8. Guiding TOTP App Enrollment

With TOTP, the service issues a **shared secret (seed)** to the authenticator; the app uses the seed and clock to generate codes. The setup QR/URI contains sensitive information, not a public image.

### 8.1. Proper UX Flow

1. Display: "Open the authenticator app on the device you want to use."
2. Display the **setup QR** alongside a **manual key entry** option over an appropriately protected channel for users who cannot scan QR codes.
3. Add a brief reminder: "Do not send screenshots of the QR code or setup key to anyone."
4. Ask the user to enter **a test code** from the app.
5. The verifier validates the code against the correct seed, account, time window, and attempt limits.
6. Only upon passing, announce **enrollment succeeded**; then guide the user through backup options.

~~~text
User                       Service
  |                           |
  |<--- QR / key K -----------|
  |                           |
  | Save K in authenticator   |
  |                           |
  |--- Test code TOTP(K,t) -->|
  |                           |
  |                    Verify and bind
  |                    to right account
  |                           |
  |<--- Enrollment result ----|
~~~

**Scanning a QR code does not mean enrollment succeeded.** Until the test code is verified, the UI must clearly show an "Incomplete" state.

### 8.2. Common UX Mistakes

| Situation | Helpful guidance | Avoid |
| --- | --- | --- |
| Phone cannot scan QR | Protected manual key entry option | "A camera is strictly required" |
| Using the same phone to read the QR | Direct or manual setup option if supported | Asking users to scan their own phone screen with no alternative |
| Test code rejected | Check the right account/app, device clock, and code expiry | Asking users to send the seed/QR image to support |
| User mixes up codes across accounts | Show service/account name in instructions | "Enter the code from your app" without specifying which |
| User cancels after QR is shown | Cancel the request and protect the pending seed | Marking MFA enabled even though no code was tested |

## 9. Helping Users Understand Authentication Requests After Enrollment

**Enrollment** answers "which authenticator do I want to use?"; **authentication** answers "did I intentionally initiate this request?". The two contexts need different explanations.

Before approving an MFA request, users should know:

| Question to answer | Information to include |
| --- | --- |
| **Which account?** | Account, service, organization/tenant |
| **What action?** | Sign-in, password change, adding an authenticator, granting permissions, approving a transaction, etc. |
| **Where did it come from?** | Initiating device or app, timestamp, source signals when available |
| **Did I just do this?** | Language reminding users to approve only requests they initiated themselves |
| **What if it wasn't me?** | Deny button, Report button, and safety check instructions |

**Example push approval screen:**

~~~text
SIGN-IN REQUEST

Service:           Work Portal
Account:           l***@example.invalid
Action:            Sign in
Requesting device: Browser on desktop computer
IP-based location: Approximate, may be inaccurate
Time:              09:42

Did you just start this sign-in?

[DENY]          [APPROVE]

Not you? [REPORT SUSPICIOUS REQUEST]
~~~

Details such as **browser name, device name, and IP location** can be inaccurate or spoofed; never assert with certainty that it is a specific physical device without reliable proof. Sensitive details should appear **after unlocking the protected app**, not in full on the lock screen.

### 9.1. When the User Did Not Initiate the Request

Short guidance template:

> **Wasn't you? Do not approve.** Select **Deny** or **Report suspicious request**. Open the service via a known address or app to review recent activity; do not follow links sent by strangers and never read verification codes aloud to anyone.

Never use phrasing like "If you see multiple prompts, tap Approve to make them stop." That is dangerous behavior in *push fatigue/MFA bombing* scenarios.

## 10. Number Matching and Approval Context: Avoid Overpromising

**Number matching** requires matching a number shown in the sign-in flow with the authenticator app, helping reduce reflexive taps on "Approve."

~~~text
Computer signing in:       Matching code 57
                                  |
                                  v
Phone approving:           Enter or select 57
                                  |
                                  v
                   Verify account, action, and
                   whether you just initiated it
~~~

The code **57** is illustrative only. The real number must belong to the specific request and be properly bound by the verifier.

**Limitation to state clearly:** number matching reduces some accidental approvals, but **does not by itself create phishing-resistant authentication**. A fake site relaying requests in real time can make the user see the matching number while still interacting with an attacker. For accounts requiring phishing resistance, prefer cryptographic mechanisms bound to the service, such as properly implemented WebAuthn/FIDO2.

For sensitive transactions, the prompt may also need to display **the amount, recipient, or permissions being granted**; approval proof must be bound to the **exact execution payload**, not just an "Approve" button.

## 11. Accessibility Is Part of Security

**Accessible MFA** means users can complete valid authentication steps using their own abilities and assistive technologies, without being forced to rely on a **weaker recovery path or share secrets with someone else**.

Do not treat accessibility as merely adding alt text to images. An MFA workflow can fail due to barriers in:

- Vision: difficulty reading small text, QR codes, or low-contrast visuals.
- Hearing: inability to receive codes via voice calls.
- Motor skills: difficulty tapping small buttons, physically connecting keys, or switching between devices.
- Cognition: difficulty memorizing code strings, understanding jargon, or handling countdown timers and multiple notifications.
- Device/network access: lacking a smartphone, SIM, stable Internet, or personal device.
- Language: not understanding English terms in system prompts.

### 11.1. Keyboard and Screen Reader Compatibility

| Requirement | What the design should satisfy |
| --- | --- |
| **Keyboard-only** | Every button, method selector, and cancel path is reachable and operable without a mouse |
| **Focus order** | Moves in logical content order, without jumping unexpectedly or trapping focus in a modal |
| **Clear labels** | Code fields are labeled "Verification code", specifying length/format; do not rely solely on placeholders |
| **Status announcements** | Errors, success, and step transitions can be perceived by assistive technologies |
| **QR alternatives** | A protected alternative setup path exists; do not provide only an unusable QR image |
| **Codes and action buttons** | Not distinguished solely by color/icon; buttons have clear names like "Deny", "Try again" |
| **Zoom and large text** | Guidance is not clipped when text size increases or on small screens |

Screen readers need to know **what is happening**: "Waiting for verification," "Invalid code," "Enrollment incomplete," rather than just hearing an alert sound or an exclamation mark.

### 11.2. Never Assume Biometrics Are the Only Option

Some people cannot or choose not to use a particular biometric modality; devices may also lack hardware support. When policy and the authenticator permit, users need an option for a **PIN or another user verification mechanism with appropriate assurance**.

This **does not mean disabling UV checks** when policy mandates them. Always distinguish **substituting a permitted UV method** from **bypassing UV**.

### 11.3. Do Not Depend Solely on Sound, Color, or Gestures

Do not rely only on instructions like "wait for the beep," "press the green button," or "shake the phone." If audio/vibration/color cues exist, provide **equivalent text and operable alternatives** whenever possible while still meeting security requirements.

## 12. Designing Friendly and Accurate Code-Entry Forms

An easy-to-use OTP form does not mean weakening server-side checks. Helpful practices:

1. **Clear descriptive label:** "Enter the 6-digit code from your authenticator app for account..." instead of "Code."
2. **Support pasting codes** and protected autofill mechanisms where appropriate; do not force manual retyping under the misconception that it is more secure.
3. Allow entering the code in a **single continuous field** where appropriate; if split into boxes, ensure focus movement, pasting, and screen reader announcements work properly.
4. Show **errors specific enough for the user to fix** without revealing account existence, which digits were partially right, or remaining attempt counts to unverified callers.
5. **Do not unexpectedly wipe all related input** after an error; at the same time, do not retain still-valid codes too long or leak them in logs.
6. Provide **rate-limited retries**; "Resend code" must not automatically grant unlimited fresh attempts.

**Do not force users to memorize a code and switch across multiple screens/devices** if a safer, more accessible entry method is permitted by policy. However, copying/pasting secrets must also be weighed against clipboard risks, shared devices, and phishing; no solution is risk-free in every environment.

## 13. Expiration and Timeouts: Do Not Pressure Users Into Rushing

OTP codes and challenges expire to reduce replay risk. However, an overly rushed experience causes errors, creates accessibility barriers, or encourages accidental approvals.

| Problem | Balanced design |
| --- | --- |
| Code expires while typing | Show a brief explanation and allow starting a controlled new request |
| User needs more time to read instructions | Instructions should be readable **before** starting the challenge timer whenever possible |
| SMS/email not received | Show delivery status and troubleshooting steps; do not spam resend |
| Push arrives late | Indicate the old request is no longer valid and allow creating a new one within limits |
| OS dialog dismissed | Distinguish user cancellation from technical errors and allow safe retry |
| Challenge expired | Never silently extend old codes/challenges beyond policy |

**Accessibility does not require making OTPs valid forever.** Instead of infinitely extending a short-lived secret's lifetime, design a **clean way to restart a new challenge**, clear instructions, and permitted alternative methods. Reference applicable accessibility requirements such as the relevant version of WCAG, while evaluating security- and authentication-related exceptions separately.

## 14. Errors, Recovery, and Help: Distinguish States and Handling

| State | Suggested message | Actionable path |
| --- | --- | --- |
| **Code mismatch** | "Could not verify this code. Check that you are using the right account and try again." | Retry within limits |
| **Expired** | "This request has expired." | Issue a new request per policy |
| **Push notification missing** | "Check your connection and your registered authenticator app." | Controlled resend or choose another option |
| **Device lacks passkey/key support** | "This device does not support the selected authentication method." | Choose an equivalent permitted method or contact support |
| **Cannot scan QR** | "You can use a manual setup key if supported." | Show protected manual flow |
| **Enrollment cancelled** | "No new method has been activated." | Go back or start later |
| **Verified but failed to save** | "Setup is not complete. Please check your status before retrying." | Do not falsely claim success |
| **Lost device** | "You can use a registered backup method or the official recovery process." | Enter official recovery flow |

External feedback should be easy to understand; **technical details and security reasons** belong in access-controlled logs for investigation. Never reveal "this account's code was correct but already used" to someone not authorized to know that information.

### 14.1. "Try Another Way" Must Be Policy-Bound

A "Try another method" button is important for usability. However, it **must not**:

- Allow bypassing MFA because "I do not have a phone."
- Change the phone number/email receiving codes without verification.
- Grant access after the user exhausts various weak methods.
- Fall back to an unvetted helpdesk flow for privileged accounts.

Display only **registered, policy-approved methods**, or a **separate controlled recovery path** when no usable method remains.

## 15. Prepare Users for Lost Devices From Day One

An MFA enrollment experience is incomplete if users only see "Enabled successfully" without knowing what to do if they lose their phone.

### 15.1. Backup Options

Depending on policy and authenticator type, options may include:

- Registering a **backup security key** or another authenticator.
- Setting up **one-time recovery codes** and instructing users to store them outside the device at risk of loss.
- Explaining that **synced passkeys** can recover across device changes, while noting dependence on the sync ecosystem/account and its protection conditions.
- Providing an official support contact path in case all methods are lost.

**Do not assume three devices sharing one synced passkey represent three independent credentials.** Nor promise that deleting a passkey on one device revokes every copy across all services.

### 15.2. Post-Setup Guidance Template

> **You have successfully set up an authentication method.**  
> When signing in later, follow prompts only from the service you intentionally opened. If you lose your device or cannot use this method, use your registered backup or open account recovery from an official address. Never share backup codes, TOTP seeds, or sign-in codes with anyone, including someone claiming to be support.

If the system issues backup codes, **mark recovery setup complete only after the user has had a chance to save them and received full instructions**. Avoid sending secrets over plain email or support chat for "convenience."

## 16. Distinguish User Support From Social Engineering Paths

Users must never be instructed: "To let support help you, read your OTP/backup code." That weakens authentication secrets.

**Support communication rules:**

1. Direct users only to **known official support pages**, never to unknown links sent via phone calls or text messages.
2. Agents may walk users through **steps**, explain messages, and inspect **non-secret processing states**.
3. Never ask users to send **passwords, TOTP seeds, setup QR codes, one-time codes, recovery codes, private keys, or session tokens**.
4. When all factors are lost, use an **approved ownership/identity verification workflow** with auditing and role separation.
5. When a user reports an unexpected prompt, support must treat it as a security signal; **never pressure the user into approving** to "confirm identity."

### 16.1. Safe Support Message Template

> **We never need your codes to help you.** If you see an authentication request you did not initiate, deny it and contact us through official channels. Enter secrets only into an authentication interface you opened yourself.

## 17. Use Explicit States to Prevent "Half-Baked" Enrollments

Enrollment design should model at least these states:

~~~text
NOT_STARTED
     |
     v
METHOD_SELECTED
     |
     v
PENDING_ENROLLMENT
     |           \
     |            \--> CANCELLED / EXPIRED
     v
PROOF_RECEIVED
     |
     v
VERIFIER_CHECKED
   /       \
 FAIL      PASS
   |         |
   v         v
RETRY/      ACTIVE
RESTART      |
             v
       CONFIRM + BACKUP
~~~

**Scanning a QR code, picking a method, triggering an OS dialog, or receiving a push does not constitute an active state.** The final state is decided by the **verifier** based on valid enrollment proof bound to the right account.

### 17.1. Security Invariants

- Enrolling for account A **must never activate a credential for account B**.
- Expired, cancelled, or already-used requests **cannot be reused** to enroll.
- A new TOTP seed or WebAuthn credential must be **verified** before becoming active.
- Error responses must not grant **unlimited retries**.
- Clicking "Try another way" **must not bypass assurance policy**.
- Losing a session mid-enrollment must not leave an unattributed active credential behind.
- Success in the UI must be shown only after the **system has persisted a trusted state**.

## 18. Data Protection and Privacy in the MFA Experience

Users need to understand what data is used, avoiding the misconception that "using Face ID" means the app uploads their face photo to a server.

| Data or signal | How to explain/control |
| --- | --- |
| **Local biometrics/PIN** | The authenticator verifies the user locally; the RP typically receives protocol proof without raw biometric templates |
| **TOTP QR/seed** | A secret used to generate codes that must stay private; never send to support |
| **OTP/recovery codes** | Secrets to enter only into trusted flows; do not write to logs or tickets |
| **Device name** | Often a user-supplied label, not a guaranteed physical identity |
| **IP-based location** | An estimate that may be wrong due to VPN/NAT |
| **Lock screen notification** | Should contain minimal info; show details inside the protected app |
| **Enrollment/auth events** | Audited per policy and retention limits; never log still-usable secrets |

A transparent explanation must **match the actual implementation**. Never claim "we store no data at all" if the service actually records credential IDs, enrollment timestamps, security events, or audit data.

## 19. Multilingual Content and Consistent Terminology

Users may see Vietnamese text in the app, English in OS dialogs, and differing technical terms in help pages. Maintain a **consistent glossary**:

| Prefer | Clarify further when needed | Avoid using alone |
| --- | --- | --- |
| **Authentication method** | How the service checks sign-in rights | "Factor" |
| **Authenticator app** | TOTP app that generates codes from a seed | "OTP app" |
| **Security key** | Physical key registered with the service | Unqualified "Token" |
| **Passkey** | Sign-in key supported by a device/manager | "Biometric password" |
| **Reauthentication** | Checking permissions again before sensitive changes | "Step-up required" |
| **One-time backup code** | Used when the primary authenticator is lost | Unlimited "Emergency password" |
| **Deny request** | Block an action you did not initiate | "Reject request ID 783" |

Do not auto-translate technical identifiers or method names into misleading words. When an OS dialog appears, explain that **it is part of on-device verification**, rather than promising identical UI across every platform.

## 20. Measuring Experience Without Trading Off Security

**The percentage of users clicking "Done"** is not enough to evaluate MFA enrollment quality. Track metrics covering both accessibility and security outcomes:

| Category | Measurable metric | Cautious interpretation |
| --- | --- | --- |
| **Completion** | Successful enrollment verification rate by method | Distinguish UI "completion" from server-side active credentials |
| **Friction** | Error, cancellation, timeout, and retry rates | Examine device, method, and point of failure |
| **Accessibility** | Completion rate for keyboard, screen reader, and zoom scenarios | Do not evaluate solely via automated checks |
| **Request comprehension** | Users distinguishing valid sign-ins from unexpected prompts in tests | Avoid leading users to click Approve |
| **Backup** | Share of users with valid recovery configured | Do not measure only the number of backup codes generated |
| **Support** | Lockouts, MFA resets, and UX-driven support tickets | Check whether fallbacks weaken security |
| **Incidents** | Push Deny/Report counts, unauthorized enrollment complaints | Do not assume every Deny is an attack |

When collecting telemetry, avoid logging **OTPs, recovery codes, seeds, private keys, or raw biometric data**. Collect only necessary data with appropriate access controls and retention limits.

### 20.1. Testing With Real Users

Observe whether participants can:

1. State **which account they are protecting**.
2. Select a method that fits their needs and policy.
3. Distinguish **pending setup** from **activated**.
4. Deny an authentication request they **did not initiate**.
5. Find a recovery path upon losing a device **without revealing secrets to support**.

Do not use participants' real accounts or secrets unnecessarily in research; use authorized test environments and synthetic data.

## 21. UX, Security, and Accessibility Test Matrix

Test in authorized environments and verify **both the UI and verifier state**.

| ID | Scenario | Expected result |
| --- | --- | --- |
| **T1** | First-time user reads intro screen | Understands why, required device, and what will happen |
| **T2** | User has two accounts/tenants | Sees exactly which account is being bound to the authenticator |
| **T3** | Selects passkey and cancels platform dialog | No false success message; can retry |
| **T4** | Physical security key not recognized | Troubleshooting guidance, suitable alternative, no policy bypass |
| **T5** | Cannot use biometrics | Alternative UV method accepted by authenticator/policy available |
| **T6** | No smartphone or camera | Supported alternative or official support path available |
| **T7** | Scans TOTP QR but skips test code | Enrollment stays pending; cannot be used for sign-in |
| **T8** | Wrong/expired TOTP test code | Clear message, attempt limit enforced, seed not exposed |
| **T9** | User opens two accounts in two tabs | Credential is not bound across accounts |
| **T10** | Keyboard-only usage | All steps, buttons, modals, and fallback flows are operable |
| **T11** | Screen reader usage | Labels, errors, states, progress, and buttons are announced properly |
| **T12** | Zoomed text, small screen | Important content and Deny button remain visible |
| **T13** | User needs more time | Can create a valid new challenge; old secret not extended indefinitely |
| **T14** | Unexpected push arrives | Displays account/action/context and clear Deny/Report buttons |
| **T15** | Multiple rapid push prompts | Does not pressure user to Approve; rate limits and guidance apply |
| **T16** | Number matching with two requests | Matching binds to the right request; does not approve the other request |
| **T17** | MFA notification on lock screen | Does not expose excessive sensitive data |
| **T18** | User loses device | Finds valid backup/recovery without reading codes to support |
| **T19** | Accesses recovery flow for privileged account | Assurance level is not lowered just because user clicked "Try another way" |
| **T20** | UI shows "Success" while backend fails | UI corrects to accurate state; unactivated credential cannot be used |
| **T21** | Language switched while OS dialog stays in another language | Conceptual explanation provided so user does not have to guess |
| **T22** | Pastes OTP code with assistive tech | Code entry works, focus does not interfere, backend still enforces limits |
| **T23** | User cancels mid-enrollment | No misstated active binding left behind |
| **T24** | User receives request from support asking for OTP | Documentation instructs not to share codes and to use official support channels |

### 21.1. Acceptance Criteria

- **Accurate content:** does not confuse step count with factor count; does not claim email OTP or number matching alone is phishing-resistant.
- **Correct enrollment:** verifier validates and binds to the right account before activation.
- **Safe interaction:** users recognize requests they did not initiate and can deny them.
- **Accessible:** does not rely solely on QR codes, color, audio, biometrics, or a personal smartphone when policy permits options.
- **Recoverable:** users know fallback paths without sharing secrets or arbitrarily downgrading assurance.
- **Error clarity:** messages clearly distinguish unsupported devices, cancellations, timeouts, wrong codes, and system failures.

## 22. Four Illustrative Scenarios

### Scenario A — "Scan QR" Screen Causes Seed Exposure

A user does not understand that a TOTP QR code is a secret and sends a screenshot over chat to a friend asking them to "set it up for me." Someone else can now use the seed from the QR code to generate the same codes as the legitimate authenticator.

**Improvement:** explain before showing the QR code: "This is a setup key; do not screenshot or share it." Provide an alternative setup path for users without cameras; after suspected QR exposure, **revoke the seed and re-enroll** rather than only changing the password.

### Scenario B — App Allows Facial Recognition Only

A user cannot perform facial recognition but can use a PIN or another security key. The service mentions no alternatives, locking the user out.

**Improvement:** if permitted by the authenticator and policy, display an **alternative user verification method** or an equivalent-assurance method. Do not disable UV, yet do not force biometrics as the sole option.

### Scenario C — Unexpected Push and Two Context-Free Buttons

While working, a user receives an "Approve / Deny" push and assumes they just need to approve it to proceed. In fact, they were not signing in at all.

**Improvement:** display **account, action, initiating device, and timestamp**, distinguishing estimated signals from verified facts; make **Deny/Report** prominent; educate users: "If you didn't request it, don't approve it."

### Scenario D — MFA Enabled Without Backup Guidance

A user enrolls TOTP successfully without being reminded about backups, then loses their phone. Support offers to accept an email code to disable MFA without verifying account ownership.

**Improvement:** conclude onboarding with an **approved backup or recovery method**, explaining how to store codes. When all factors are lost, follow an appropriate ownership-verification workflow; never offer low-assurance shortcuts.

## 23. Practice Exercises

**Exercise 1 — Rewrite guidance copy.** Turn the message "Register factor and scan QR" into a plain-language screen explaining purpose, target account, required device, QR secrecy, and how to continue without a camera.

**Exercise 2 — Design the journey.** Diagram the states: choose passkey → create in OS dialog → verify at server → active → backup instructions; describe UI behavior when the user cancels or loses network connectivity at each step.

**Exercise 3 — Design for two accessibility needs.** One user relies exclusively on keyboard/screen reader; another has no smartphone. Select policy-compliant methods and design guidance that introduces no bypasses.

**Exercise 4 — Analyze an unexpected push.** Draft an approval prompt showing account/tenant, action, request source with reliability labels, Deny, and Report. Explain why an IP address alone cannot assert "your device."

**Exercise 5 — Build microcopy.** Write five concise messages for: wrong TOTP, expired challenge, cancelled passkey, unsupported device, and enrollment verified by the verifier. Each must state the current status and safe next step.

**Exercise 6 — Evaluate recovery.** Design an enrollment completion page covering backup keys or recovery codes; specify when users must go through ownership verification rather than changing their code-delivery email themselves.

**Exercise 7 — Plan a UX study.** Select eight cases from the test matrix, specifying participants, observation criteria, metrics, and server-side evidence; do not use real accounts or live codes.

## 24. Self-Check Questions

**Q:** Why explain MFA benefits before displaying a QR code or prompting to create a passkey?

**A:** Users need to understand they are changing how they sign in, what to prepare, which secrets must stay private, and how to handle device loss. Missing guidance easily leads to enrolling the wrong account or leaking seeds.

**Q:** Does scanning a TOTP QR code mean MFA is already enabled?

**A:** No. The authenticator must be verified with a test code and the verifier must record a valid binding before announcing activation.

**Q:** Is a smartphone strictly required to use MFA?

**A:** Not all MFA requires a smartphone. Hardware security keys and other options can fit the user's device, accessibility needs, and service policy.

**Q:** If a user cannot use biometrics, must user verification checks be skipped?

**A:** No. Where supported, a PIN or other policy-compliant UV method can be used; never turn off UV when it is required.

**Q:** Why shouldn't pasting OTP codes be blocked?

**A:** Pasting reduces errors and supports assistive technologies and password managers. Brute-force protection belongs at the verifier via expiration, attempt limits, and replay prevention—not forced manual typing.

**Q:** Does number matching guarantee every push is phishing-resistant?

**A:** No. It reduces accidental approvals, but can still be abused via real-time phishing relay sites. Evaluate the actual authentication protocol and service binding.

**Q:** If a push says "Your device — Hanoi," can it be trusted completely?

**A:** Do not rely solely on self-reported names or IP-derived locations; both can be inaccurate. Users must check **whether they just initiated the request themselves**.

**Q:** When code entry times out, should the old code's lifetime be extended indefinitely for usability?

**A:** No. Issue a valid new challenge, provide guidance, and offer policy-permitted alternatives while keeping expiration and replay protection intact.

**Q:** If a user loses all methods, can support ask them to read a recovery code over the phone?

**A:** Secrets should never be shared. Recovery codes belong in the official UI; if no codes remain, use a managed identity/ownership recovery workflow.

**Q:** Is measuring only the MFA opt-in rate enough to evaluate UX?

**A:** No. Measure actual enrollment verification success, error/lockout rates, accessibility, ability to reject unexpected pushes, and recovery effectiveness.

## 25. Summary

Effective MFA enrollment guidance connects **clear user experience** with **verifiable security outcomes**:

1. **Explain accurately:** MFA reduces risk but is not absolute; distinguish factor categories and method limits.
2. **Offer the right choices:** provide methods aligned with policy, devices, environment, and user accessibility.
3. **Enroll cleanly:** show account/tenant, verify authorization to add a factor, guide step by step, and announce success only after verifier checks.
4. **Clarify authentication requests:** always help users identify the account, action, request source, and how to deny/report unexpected prompts.
5. **Support accessibility:** keyboard, screen readers, plain copy, camera-free/biometric-free options where permitted, and safe timeout handling.
6. **Prepare backups:** explain device loss, recovery, and official support channels without asking users to share secrets.
7. **Verify and measure:** combine UX and accessibility testing with verifier state checks, data protection, and assurance policies.

**Key takeaway:** **Users can only authenticate securely when they understand which account they are authenticating to, what action is occurring, and why the prompt appeared.** MFA enrollment must be **understandable, accessible, flexible in choices, and backed by recovery**, yet **never achieved by skipping verification or weakening recovery**. Clear UI reduces accidental approvals; the verifier, policy, and lifecycle management ensure the authentication outcome is truly trustworthy.
