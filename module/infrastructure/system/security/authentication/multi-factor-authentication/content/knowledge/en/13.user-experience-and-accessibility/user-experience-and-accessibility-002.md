# Designing MFA for Users With Accessibility Needs

## 1. MFA Is Only Secure When Users Can Actually Use It

A user who is blind receives an OTP code on their phone, but the code-entry screen cannot be read by a screen reader. A user with motor difficulties cannot press the tiny button on a security key. Another user cannot hear a voice call reading out a verification code. If the system offers only one sign-in path, they may lose access or have to ask someone else to complete MFA for them—creating extra risk of credential exposure.

**Accessibility** does not mean removing MFA or granting weaker exceptions. The goal is for users with different abilities, devices, and circumstances to have an **independent, secure, usable way to authenticate**. A method convenient for one group can be a barrier for another.

This lesson belongs to the **User Experience and Accessibility** chapter in the **Multi-Factor Authentication (MFA)** topic. This is general security knowledge, **independent of programming language, framework, or specific product**.

After this lesson, you will be able to:

- Identify barriers across the entire **enrollment → sign-in → reauthentication → backup/recovery** journey.
- Choose MFA methods based on **accessibility, assurance level, and availability**, rather than technology popularity alone.
- Understand the meaning of WCAG 2.2's **Accessible Authentication** criteria and how they relate to password managers, copy/paste, OTP, and biometrics.
- Design MFA interfaces and guidance that work with keyboards, screen readers, zoom, assistive input tools, and lost communication channels.
- Establish realistic testing and backup mechanisms **without degrading security requirements**.

## 2. Accessibility Needs Are About Task Barriers, Not User Labels

Never assume someone's capabilities solely from a health condition or the device they use. Examine **the actions the system requires users to perform** and the barriers that may arise.

| Need or circumstance | Common MFA barriers | Design direction to consider |
|---|---|---|
| **Low vision / non-visual screen use** | Codes rendered as images, color-only instructions, QR with no alternative | Screen reader compatibility; text labels and announcements; non-QR enrollment paths |
| **Low vision needing zoom / high contrast** | Small codes or buttons, layout breaking on zoom, invisible focus indicator | Scalable text, sufficient contrast, reflowing layout, visible focus |
| **Motor / fine-touch difficulty** | Drag-and-drop gestures, holding buttons, tiny touch targets, rapid app switching | Keyboard/assistive-tool navigation, adequate target sizes, fewer unnecessary steps |
| **Inability to hear audio** | Codes read only via voice call or audio-only confirmation | Non-audio channels and other authenticators of sufficient assurance |
| **Difficulty memorizing/copying codes, processing quickly, or sustaining focus** | Memorizing digit strings across screens, fast code expiration, complex instructions | Password manager/autofill/paste support; clear step-by-step flow; copy-free methods |
| **Speech difficulty or inability to communicate by voice** | Helpdesk verifies only via phone call or reading codes aloud | Text-based or accessible support channels with equivalent verification |
| **No smartphone, older device, or poor network** | Requiring mobile apps, SMS/push delivery, or incompatible NFC | Registered hardware/other-device methods, backups designed around real dependencies |
| **Temporary or situational limitations** | Injured hand, cracked screen, noisy room, traveling without signal | Compliant alternatives ready for immediate use |

Principle: **for the same protection level, multiple paths can achieve it** when policy permits. Users should not have to disclose medical diagnoses, biometric conditions, or personal reasons to select an approved method.

## 3. Separate Three Questions: Secure, Usable, and Available

A method should be accepted only when it satisfies three criteria simultaneously:

1. **Assurance:** does the authenticator meet the required AAL, phishing resistance, replay resistance, and action policy?
2. **Accessibility:** can the user complete every step **without asking someone else to hold or reveal secrets**?
3. **Availability:** does the user have the required device, connectivity, power, and recovery path when the primary method fails?

For example, a hardware TOTP token without a smartphone may solve **availability**, yet a tiny screen and rapidly changing codes may still fail for some users. A WebAuthn key can resist phishing, yet must be checked for usability across USB/NFC ports, PINs, touch interactions, and assistive tools.

```mermaid
flowchart TD
  A[User needs to complete MFA] --> B{Does the method meet required assurance?}
  B -->|No| C[Do not grant access at that level; find another compliant method]
  B -->|Yes| D{Can the user operate it with their tools/assistive tech?}
  D -->|No| E[Choose a more accessible authenticator or flow at the same level]
  D -->|Yes| F{Are device, network, and backup available?}
  F -->|No| G[Prepare backup or secure recovery]
  F -->|Yes| H[Enroll, test, operate, and monitor]
  E --> D
  G --> F
```

**Do not equate two devices with two factors.** A multi-factor cryptographic authenticator can combine a possession factor with a PIN/biometric activation directly on one device. Conversely, entering a password twice does not create two factor categories. Accessibility is designed around the **actual authentication protocol**, not screen counts or prompt counts.

## 4. WCAG 2.2: How Does Accessible Authentication Apply to MFA?

**WCAG 2.2** defines accessibility criteria for web content and interfaces. For MFA, it is critical to understand the two criteria covering authentication that includes a *cognitive function test* (such as memorizing a password, remembering a string, or solving a puzzle):

| WCAG 2.2 criterion | Level | Exact meaning |
|---|---|---|
| **3.3.8 Accessible Authentication (Minimum)** | **AA** | Do not require users to pass a cognitive function test at any authentication step, **unless** that step provides one of: an alternative authentication method not requiring the test; a mechanism to assist completion; object recognition; or personal content recognition |
| **3.3.9 Accessible Authentication (Enhanced)** | **AAA** | Stricter requirement: if a cognitive function test exists, there must be an **alternative method** without that test **or a mechanism to assist** completion; the object/personal-content recognition exceptions of 3.3.8 are no longer sufficient |

This **does not mean WCAG bans all passwords or all OTPs**. For instance, a password input that allows a password manager to autofill can provide a *mechanism to assist*; an OTP field that supports pasting can reduce memorization and manual transcription demands. However, you must **test each step and assistive mechanism in practice**, rather than assuming adding `autocomplete` automatically makes the whole workflow WCAG-compliant.

### 4.1. Other WCAG Criteria to Check in MFA Flows

| Criterion | Practical application |
|---|---|
| **2.1.1 Keyboard (A)** | Selecting methods, entering codes, viewing errors, denying push prompts, and completing enrollment must work via keyboard or equivalent input tools; never require mouse-only actions |
| **2.2.1 Timing Adjustable (A)** | Content-imposed time limits must be evaluated against the criterion's requirements and **exceptions**; do not remove OTP expiration for security reasons |
| **2.4.7 Focus Visible (AA)** and **2.4.11 Focus Not Obscured (Minimum, AA)** | Users can see which element is active; MFA dialogs or banners must not completely cover the focused item |
| **1.3.5 Identify Input Purpose (AA)** | User fields within the criterion's scope have programmatically determined purpose to support autofill; annotate each field appropriately |
| **1.4.3 Contrast (Minimum, AA)** and **1.4.11 Non-text Contrast (AA)** | Codes, labels, states, icons, focus borders, and key buttons meet required contrast ratios; do not distinguish pass/fail by color alone |
| **1.4.4 Resize Text (AA)** and **1.4.10 Reflow (AA)** | Zoomed text and small viewports remain readable/operable without clipping Confirm buttons or error messages |
| **2.5.8 Target Size (Minimum, AA)** | Interactive targets have adequate size/spacing considering exceptions; especially vital for Approve, Deny, and method selectors |
| **4.1.3 Status Messages (AA)** | Messages for wrong code, expiry, resend, and success are exposed to assistive technologies without forcing users to hunt for them |

WCAG applies to **web content/UI**; UI conformance alone does not prove **AAL** or verifier security. You must test **both WCAG and authentication security requirements**. Outside the web, apply corresponding principles to native apps and physical devices.

## 5. Choosing Accessible MFA Methods Without Lowering Assurance

| Method | Potential accessibility benefits | Barriers to check | Security points to remember |
|---|---|---|---|
| **Passkey/WebAuthn on supported platforms** | Can avoid copying codes; integrates OS user verification | Does the screen reader read system dialogs? Is PIN available instead of biometrics? Device compatibility? | Properly implemented WebAuthn resists phishing; AAL still depends on authenticator type and configuration |
| **Hardware FIDO2 security key** | Requires no smartphone; can resist phishing | USB/NFC port access, physical touch requirement, tiny buttons, timing, PIN | Backup key registration needed; not every key automatically meets AAL3 |
| **TOTP app** | Works offline to **generate** codes; some apps support screen readers and copy | Rapidly changing codes, app switching, picking wrong account, clock drift | Manually entered OTPs are **not phishing-resistant** and must prevent replay/guessing |
| **Hardware OTP token with display** | Independent of phone apps or network to generate codes | Tiny digits, lack of audio/accessibility, hard-to-press buttons, battery | Hardware seed protection does not prevent code relay |
| **Push MFA with number matching** | Can display clear context, reducing blind approvals | Reading/transferring numbers between apps, timeouts, unreadable notifications | Number matching reduces fatigue, **is not phishing-resistant MFA** |
| **SMS/voice OTP** | Can help under certain device constraints | Cannot hear code, no signal, phone-number dependency, hard to copy digits | PSTN is a **restricted** method in NIST; never use as an arbitrary downgrade path |
| **Biometrics as activation factor** | Avoids memorizing a PIN in many cases | Not everyone can use sensors; device conditions vary | Eligible alternative activation required; biometrics are not easily rotated secrets |

**The right choice is not a single technology for everyone.** If policy requires **phishing-resistant MFA**, provide methods that are **both phishing-resistant and accessible**, instead of forcing users needing accessibility support onto SMS/TOTP for equivalent access. Under NIST SP 800-63B-4 (2025), an AAL2 verifier must offer a phishing-resistant option; AAL3 imposes stricter requirements on cryptographic methods and keys.

### 5.1. Primary and Alternative Methods Must Offer Real Independence

Registering two authenticators that both live on the same easily lost phone does not create independent availability. A backup FIDO2 key stored separately can suit someone without a smartphone; a passkey on another device can help someone struggling with OTP transcription. However, **passkeys synced across multiple devices** may still depend on the same sync account; evaluate shared risks and provider recovery paths.

## 6. Designing Accessible Enrollment

Users must **enroll and verify** their own authenticators without handing seeds, PINs, or private keys to a support agent. A solid enrollment flow follows these steps:

1. **Explain choices in plain language:** state required hardware, whether network/phone access is needed, physical interactions involved, and available alternatives.
2. **Allow choosing a suitable method from the approved set:** do not assume smartphone owners always want biometrics, or non-smartphone users must rely on SMS.
3. **Start from a sufficiently assured session:** when binding an additional authenticator, re-verify the requester per policy rather than relying solely on an old session cookie.
4. **Provide step-by-step guidance readable by assistive technology:** clear labels, logical focus, completion states, and easy-to-find back/cancel buttons.
5. **If displaying a QR code, provide an equivalent path when scanning fails:** such as manual seed entry over a protected channel when protocol/method permits; never send QR/seeds in support chat.
6. **Verify control of the new authenticator:** complete an authentication challenge before marking it enrolled; send success and security notifications via an independent channel.
7. **Invite testing the backup method:** confirm the user can actually sign in with the new method before losing the primary device.

```mermaid
flowchart TD
  A[Select MFA method from compliant list] --> B[Check device and accessibility fit]
  B --> C{Can the user operate it independently?}
  C -->|No| D[Pick another method meeting the same assurance]
  D --> B
  C -->|Yes| E[Reauth / verify authorization to bind authenticator]
  E --> F[Enroll over protected channel]
  F --> G[Verify new authenticator and state]
  G --> H[Notify independently, guide backup, and test sign-in]
```

For WebAuthn, enrollment must interact properly with **browser/OS dialogs**; the service must never build a fake UI asking users to hand over their key PIN or biometric data to the website. For TOTP, provisioning QR codes may contain **long-term secret seeds**. Open them only over authenticated, protected channels; if support is needed, guide the user's actions without asking them to share the seed.

## 7. OTP: Reduce Memorization and Transcription While Keeping Security Limits

Time-based OTPs (TOTP) typically rotate on a short interval, such as 30 seconds in common setups. Users may need extra time to read via screen reader, switch apps, or type with assistive tools. A form that forces digit-by-digit manual typing, clears input on error, and **blocks pasting** creates unnecessary barriers.

### 7.1. Behaviors to Support

- **Allow pasting the full code**, even when the UI displays multiple boxes; a single clearly labeled input field can also be used.
- **Support OTP autofill** when the platform provides a trustworthy mechanism; do not arbitrarily disable password managers/autofill.
- **Do not force memorizing codes** from one screen to another when copy/paste or copy-free methods can be used.
- Display **code pending, code expired, and remaining attempts** per policy using clear text announced to assistive technologies.
- When a code expires, keep the user in a **safe restartable flow** rather than discarding all progress without explanation.
- Avoid input boxes that unexpectedly jump focus, make Backspace behave unpredictably, or scramble screen reader order.

```text
Example of good guidance:

Heading: Verification code
Description: Open your registered authenticator app and enter the displayed code.
Input field: Verification code (6 digits)
Help: You can paste the code or use autofill.
Error: Code is invalid or expired. Check your app and try a new code.
Alternative: Use another registered authentication method.

Codes and labels in this example are UI illustrations only.
```

**Do not solve accessibility by making OTPs live forever.** The verifier still needs expiration limits, attempt limits, and replay prevention for used codes. If a user cannot complete entry within the valid window, consider a method **not requiring code transcription**, such as suitable WebAuthn, or adjust verification windows **within risk-assessed bounds**. Never turn a short-lived OTP into a reusable code for typing convenience.

### 7.2. Countdown Timers and Code-Change Announcements

A per-second countdown can cause screen readers to continuously announce updates, drowning out primary instructions. Prefer announcing **meaningful changes** such as "code expiring soon," avoiding live regions that announce every second. Ensure focus does not jump back to the top of the form when a code rotates. When a resend is requested, clarify **which code remains valid** without allowing attackers to trigger unlimited requests.

## 8. Passkeys, Security Keys, and Biometrics: Flexibility at the Same Assurance

WebAuthn/FIDO2 can eliminate code copying and resist phishing when implemented properly. However, the UI is partly controlled by the **OS, browser, and authenticator**. Therefore, design teams must test the **entire experience across all components**, not just the website's own pages.

Minimum checks:

- Passkey or security key selection dialogs are read accurately by **screen readers**, with proper focus order, failure messages, and exit paths.
- Users can choose a **PIN instead of biometrics**, or another compliant authenticator if sensors cannot be used, depending on real capabilities and policy.
- If physical key touch is needed, sensor/button placement, response timeout, and connection method **do not create insurmountable barriers**; consider alternative form factors.
- If QR scanning is needed for cross-device sign-in, provide an alternative when users cannot scan or cannot use two devices.
- When a key is lost or broken, provide a registered backup or proper account recovery, **never granting the same privilege via a weaker path simply because the device is unusable**.

**Biometrics are not mandatory for all MFA.** In many multi-factor authenticators, an **activation secret (PIN)** can serve as an alternative under standard conditions. However, do not assume every PIN or passkey achieves AAL3: evaluate private key protection, exportability, hardware, and other NIST SP 800-63B-4 requirements.

## 9. Push MFA: Understandable Context and Accessible Deny Controls

A push notification asking only **Approve/Deny** creates both *MFA fatigue* risk and accidental taps. For screen reader or voice-control users, an unfamiliar prompt might be read incompletely or place the Approve button where it is hard to distinguish.

Design so users clearly know:

1. **Did I actively start this sign-in/action?** If not, deny and report.
2. **Which service, account, and action is this?** Text must be easy to read; do not rely solely on icons or color.
3. **Which method am I confirming with?** If a matching number must be entered, direct users to the number in the **sign-in session they opened themselves**.
4. **How do I deny?** Provide a clear **Deny / Not me** button of adequate size, spaced well away from Approve.
5. **What if I cannot use push?** Provide another registered, compliant authenticator option.

**Number matching** helps counter mindless Approve taps but **does not by itself resist real-time phishing**: an attacker can trick the user into entering a number from the attacker's session. Under NIST SP 800-63B-4 (2025), when using the corresponding out-of-band model, a **secret must be transferred from the primary channel to the secondary channel** (or vice versa); simply displaying identical numbers on both screens and asking if they match does not satisfy the standard's secret-transfer requirement. The UI must be both accessible and backed by **verifier-checked proof**.

If someone cannot read or transfer numbers within the timeout, provide an **appropriately assured alternative** rather than enabling auto-Approve. Rate-limit push delivery on the service side so users are not flooded with notifications.

## 10. Status, Errors, and Notifications: Designing for Both Users and Assistive Tech

MFA flows often happen when users want to get work done quickly. Vague messages or broken focus can cause repeated retries, account lockouts, or users clicking fake support links.

| Situation | Recommended message/behavior | Avoid |
|---|---|---|
| Waiting for authentication | State the exact current step, selected method, and cancel option | Unlabeled spinning icon only |
| Wrong or expired code | State that the code is invalid/expired, how to try a new one, and announce error to assistive tech | Silently clearing the form, sudden focus shifts, over-exposing account info |
| SMS/push not received | Explain checking connectivity and **other registered methods** | Unlimited resends or auto-downgrading to a weak channel |
| Security key unresponsive | Offer connection troubleshooting, exit dialog, or choose another method | Freezing the screen and forcing a full restart with no reason |
| User denies unexpected push | Confirm denial and guide reporting through a trusted channel | Asking to Approve to stop prompts |
| Authentication step succeeded | Clear confirmation and predictable focus/navigation transition | Changing button color alone with no text state |

**Do not design errors that leak account state to unauthenticated callers.** Errors must be clear enough for the user to act, without revealing whether a username exists, listing registered devices, or exposing which factors are active. Balance **understandability** with **anti-enumeration**.

### 10.1. Consistent Interaction Rules

- Every button, input, and link has an **accessible name**; focus order follows reading and interaction order.
- Never rely on tooltips shown only on hover or visual-only cues.
- Avoid image/audio CAPTCHAs as the sole gate; evaluate bot protections that do not force hard-to-access cognitive tests.
- When an MFA modal opens, manage focus properly and restore focus when closed; never trap keyboard navigation.
- Do not prohibit pasting passwords or OTP codes. Pasting **does not itself break MFA**; the verifier remains responsible for validation, attempt limits, and replay protection.

## 11. Account Recovery and Support Must Also Be Accessible

Someone unable to use their primary method may lose their phone, forget a PIN, or struggle with hardware. **Registered backup authenticators** and **account recovery** are two distinct mechanisms:

| Case | Sound path | Security boundary |
|---|---|---|
| Another registered, compliant key/passkey/TOTP exists | Use the alternative method to sign in | No need to grant access via weaker recovery |
| No compliant authenticator remains | Use an **account recovery workflow** per IAL/AAL policy | Recovery does not turn email or support contact into high-AAL MFA |
| Cannot call support or hear voice codes | Use another protected text/in-person support channel | Never skip verification just because the contact medium changed |
| Cannot visit an office or support desk | Evaluate remote recovery methods **permitted by standards/policy** | Do not promise one remote method suffices for all AAL3/IAL3 accounts |
| Lost device suspected stolen | Provide a dedicated **report-lost/suspend** path immediately | Reporting a lost device to lock it does not grant full re-issuance rights |

NIST SP 800-63B-4 describes saved/issued recovery codes, recovery contacts, and repeated identity proofing where appropriate. **The required combination of evidence depends on AAL/IAL**; a single email code cannot fit every account. When designing recovery accessibility, give users choices in **how to interact** with a valid workflow (text, assistive tools, alternative media) without **lowering proof-of-control standards**.

Support teams must not ask users to read OTPs, PINs, TOTP seeds, or recovery codes over calls/chat. Direct them to enter secrets on a **trusted interface** and log only the verification outcome, never storing secrets in tickets. Adding a new authenticator must be protected and announced via an independent channel so the owner can spot unauthorized enrollment.

## 12. Four Design Scenarios and Appropriate Solutions

### Scenario A — User Cannot See QR Codes or Digits

A TOTP enrollment page has only a QR image with no text instructions. During sign-in, six unlabeled digit boxes cause a screen reader to announce only "edit text."

**Improvement:** provide assistive-tech-readable instructions and a **manual entry path** for TOTP where supported; protect the seed as a real secret without asking helpdesk to read/copy codes. On the OTP form, use a single clearly labeled input supporting paste/autofill and audible error feedback. If switching to a TOTP app remains difficult, offer WebAuthn or another **policy-compliant method**.

### Scenario B — User Cannot Use a Biometric Sensor

An app requires a fingerprint touch to unlock a passkey, but the user cannot use the sensor or it fails repeatedly.

**Improvement:** where supported by the authenticator/OS, allow a **PIN or activation secret** meeting user verification requirements, or enroll another compliant authenticator. Never ask users to prove a medical condition to switch methods. Verify **actual AAL** instead of assuming a PIN in place of biometrics is always equivalent in every configuration.

### Scenario C — User Cannot Hear Voice OTP

An account permits second-factor verification only via phone call. The user cannot hear the call and is locked out.

**Improvement:** provide other approved options such as passkeys/security keys or accessible OTP methods, **enrolled proactively before an incident** where possible. Never treat having someone else listen and repeat the code as secure MFA. PSTN is also a **restricted** method under NIST, requiring risk evaluation rather than treating voice as a universal solution.

### Scenario D — User Moves Slowly and TOTP Expires

A user must switch between two apps and type six digits with a motor assistive tool; by the time they switch back, the code has expired.

**Improvement:** allow pasting or autofill, give clear status messages, and avoid clearing input unnecessarily; offer copy-free WebAuthn if usable. The verifier still enforces expiration and replay protection, **without extending lifetimes arbitrarily**. Test with real assistive tools to resolve the exact barrier.

## 13. End-to-End Accessibility and Security Test Suite

Use only **test accounts and authorized environments**, combining automated checks with **real users of assistive technologies**. Automated WCAG scanners miss focus traps, timing pressure, poor announcements, and user comprehension of MFA prompts.

| Test case | Expected result |
|---|---|
| Enroll MFA using keyboard only | Selecting, starting, completing, and cancelling all work; visible focus and no traps |
| Use screen reader on supported web/mobile | Headings, inputs, errors, states, deny/switch buttons have proper names and order |
| Text zoom, narrow screen, high contrast | Confirm buttons and content are not hidden; state is never color-only |
| Paste full 6-digit OTP | Code is accepted and verified properly, not broken by multi-box splitting or paste blocking |
| Enter OTP slowly / expired | Understandable message and safe restart; expired codes are rejected |
| Disable/skip biometrics, choose PIN or alternative | **Equivalent-assurance** path works without exposing secrets to untrusted UI |
| No smartphone or voice OTP | Registered option appropriate for the resource's AAL remains available |
| Sign in when push fails to arrive | Suitable alternative available; MFA is never silently skipped |
| Receive unexpected push or wrong matching number | User can deny/report; system grants no unauthorized session |
| Lost primary key, backup key available | Valid backup works; lost key revoked and replaced securely |
| Lost all authenticators | Recovery verifies per IAL/AAL with accessible support and no helpdesk bypass |
| API receives request while MFA is pending | Access denied; accessible UI never weakens server-side enforcement |
| Assistive tech announces retry/replay errors | User receives clear feedback; reused code is rejected |

### 13.1. Combining Devices and Testing Tools

Test at least the user groups relevant to the product: **keyboard without mouse**, screen readers (e.g., NVDA/VoiceOver/TalkBack where platform-supported), **zoom and reflow**, high contrast, voice control or switch devices, input assistance, and **constrained-connectivity devices**. Never require test participants to disclose health conditions. Verify whether they can **complete the task independently**, not just answer "can you see the button?".

Track privacy-respecting metrics: completion rate by method, retries, completion time, timeout failures, backup/recovery usage, support feedback, and security incidents. Avoid collecting or linking health data to segment users without legitimate grounds and need.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it fails the goal | Fix |
|---|---|---|
| "Everyone must use a smartphone and fingerprint" | Excludes diverse abilities, devices, and conditions | Provide a compliant authenticator set, including non-biometric options where appropriate |
| "MFA is built; accessibility is separate" | Users get locked out or must rely on others to operate MFA | Design accessibility across enrollment, login, step-up, and recovery |
| "OTP is more secure if pasting is blocked" | Increases memory/typing burden without stopping phishing | Allow paste/autofill while enforcing server checks and attempt limits |
| "If codes expire, extend lifetimes indefinitely" | Widens guessing/relay windows and breaks single-use | Keep reasonable limits and offer more suitable methods |
| "Two matching numbers plus Approve is phishing-resistant" | Number matching lacks cryptographic origin binding | Use WebAuthn/FIDO2 when phishing resistance is required; design push properly |
| "Turn off MFA for users who cannot use a key" | Creates an easily targeted downgrade path | Provide **equivalent-assurance** options and separately protected recovery |
| "Test only the login screen" | Misses enrollment errors, timeouts, resets, factor changes, and SSO | Test the **entire journey**, including failure and assistive paths |
| "WCAG scanner passed, so it is secure" | WCAG and AAL measure two different properties | Test both accessibility and security, protocol, and authorization |
| "Accessible helpdesk path needs no verification" | Attackers can impersonate users to strip MFA | Keep verification requirements while offering accessible interaction channels |

## 15. Self-Assessment Exercises

### Exercise 1 — QR-Only Enrollment Path

A service lets users enroll TOTP only by scanning a QR code, with no alternative. A user cannot use a camera or read codes on screen. What changes would you propose **without exposing the seed**?

**Guided answer:** add instructions readable by assistive tools; if protocol permits, offer manual seed entry over a protected channel; offer another compliant authenticator at sufficient AAL if TOTP does not fit. Never screenshot QR/seeds for helpdesk.

### Exercise 2 — Blocking OTP Copy/Paste

A product team blocks pasting OTPs thinking it prevents attackers from using stolen codes. Explain the accessibility impact and why it fails to stop real-time phishing.

**Guided answer:** blocking paste burdens users with assistive tools or difficulty memorizing/transcribing codes. Attackers can still type or relay OTPs manually. Defense must rely on replay protection, rate limits, trusted channels, and phishing-resistant methods where needed.

### Exercise 3 — Unusable Biometrics

A system requires every passkey user to verify via fingerprint. A user cannot use the sensor. Propose an option that is both accessible and maintains assurance.

**Guided answer:** support a PIN/activation secret if permitted by the authenticator and policy, or another approved authenticator; verify actual user verification and AAL rather than assuming all PINs are equivalent.

### Exercise 4 — Push Number Matching With a Screen Reader

A user receives a push with two adjacent buttons, a matching number rendered only as an image, and a very fast timeout. Name at least three problems and fixes.

**Guided answer:** the number needs an accessible text representation; buttons need adequate size, clear labels, and predictable focus; minimize difficult interactions and test with screen readers; provide an equivalent-assurance alternative if uncompletable, while keeping rate limits and anti-spam controls.

### Exercise 5 — Recovery Without Voice Calls

Someone loses their phone and cannot use voice support. The system lets helpdesk receive an email and disable MFA immediately. What is the security flaw, and what flow replaces it?

**Guided answer:** email alone does not prove sufficient account control; an accessibility need is no reason to skip verification. Provide a text-based/accessible support channel, verify recovery evidence per IAL/AAL, bind a new authenticator, and send independent notifications.

### Exercise 6 — Choosing Across the Three Axes

An employee has no smartphone, often works in poor mobile signal areas, and needs phishing-resistant MFA. Compare SMS, a hardware TOTP token, and a FIDO2 key compatible with their device.

**Guided answer:** SMS depends on PSTN and is not phishing-resistant; a TOTP token needs no network to generate codes, yet manually typed OTPs are not phishing-resistant; a FIDO2/WebAuthn key can deliver phishing resistance if implemented properly and if its device/activation mechanism is accessible. Register an independent backup key and proper recovery path.

## 16. Accessible MFA Design Checklist

- [ ] Methods are selected by **assurance level, interaction needs, and availability**, not only device popularity.
- [ ] MFA flows can be completed via **keyboard, screen reader, zoom, and assistive tools** across supported platforms.
- [ ] Steps with cognitive tests are evaluated against **WCAG 2.2 3.3.8 (AA)** and, if targeting AAA, **3.3.9**, with suitable assistance or alternatives.
- [ ] Password managers, autofill, and pasting OTPs are not blocked when they help users complete the flow.
- [ ] OTPs/challenges retain expiration, attempt limits, and replay protection; accessibility is never solved with infinite code lifetimes.
- [ ] QR screens, push prompts, errors, timeouts, Approve/Deny buttons, and method switching have proper labels and interactions.
- [ ] Compliant **non-biometric** options exist for people unable to use sensors; users are not forced to disclose medical data to switch methods.
- [ ] When **phishing resistance** is required, every entry path to that privilege uses compliant methods, including backups.
- [ ] Enrollment, authenticator replacement, backup, and recovery are **accessible and protected**, never routing secrets through helpdesk.
- [ ] Options independent of smartphones or voice OTP exist when required by user groups and policy.
- [ ] APIs and verifiers grant access only after full MFA verification, never trusting UI flags or accessibility exemptions.
- [ ] The full journey has been tested with assistive technologies, real users, and timeout, lost-device, and network-failure scenarios.
- [ ] Failure rates, retries, and user feedback are tracked while respecting data privacy.

## Official References

- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication (Minimum/Enhanced), Keyboard, Timing Adjustable, Target Size, Focus, Contrast, and Status Messages.
- [W3C — Understanding SC 3.3.8: Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): cognitive function tests and assisting mechanisms/alternatives.
- [W3C — Understanding SC 3.3.9: Accessible Authentication (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-enhanced.html): enhanced requirements for accessible authentication.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL, user experience, cryptography, OTP, biometrics, and recovery.
- [NIST SP 800-63B-4 — Usability Considerations](https://pages.nist.gov/800-63-4/sp800-63b.html#usability-considerations): usable design and user support in authentication.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method selection, limits, bypass prevention, and recovery.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): registering and using cryptographic authenticators, including user presence and user verification.
