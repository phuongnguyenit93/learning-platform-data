# Balancing Friction, Privacy, and Protection

A system that asks users to enter a password, copy an OTP code, approve a push notification, and repeat the whole sequence when switching pages may look "very secure," yet still fail to defend against phishing or session hijacking as effectively as a properly designed authentication method. Conversely, skipping MFA on any device labeled "familiar" makes sign-in faster, yet can open dangerous bypass paths—especially when users change recovery details or grant high privileges.

**Good MFA design must balance three goals simultaneously:**

- **Protection:** counter the actual threats, uphold authentication assurance requirements, and leave no weak bypass paths.
- **Usage friction:** minimize unnecessary actions, errors, interruptions, and effort across enrollment, sign-in, and recovery.
- **Privacy and accessibility:** limit data collection, respect user control over personal information, and ensure users with diverse devices and abilities retain secure access paths.

This lesson belongs to the **User Experience and Accessibility** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, serving the objective **Understand the fundamentals of multi-factor authentication and related factors**. This is **general security** knowledge, independent of programming language, framework, or specific identity product.

**After this lesson, learners can:** distinguish justified friction from useless friction; choose MFA methods based on threat models and operating conditions; design flows supporting assistive technology; apply data minimization to risk-based authentication; build fallbacks/recovery without breaking assurance; and measure effectiveness across security, accessibility, and privacy metrics.

## 1. Friction Does Not Equal Security

**Authentication friction** is the effort or interruption users face to prove access: finding a device, remembering a password, waiting for SMS, switching apps, reading a code, retyping, handling errors, or calling support.

Not all friction is bad. A clear confirmation step showing transfer details can prevent costly mistakes; a fresh verification step before disabling MFA can stop a session hijacker from maintaining persistence. Yet friction only has value when it **reduces an identified risk**.

| Friction type | Example | Assessment |
|---|---|---|
| **Security-motivated** | Step-up before changing recovery email | Likely necessary given high impact |
| **Adds no meaningful assurance** | Re-entering TOTP repeatedly inside a fresh session for the same scope | Needs policy review |
| **UI-design-induced** | Blocking OTP paste, vague error messages, clearing the entire form | Removable without lowering protection |
| **Ecosystem-induced** | User lacks a smartphone, mobile signal, or uses a shared machine | Needs equivalent-access options, not just "get a new phone" |
| **Defensive-policy-induced** | Code-attempt throttling, temporary conditional lockouts, recovery on suspected compromise | Must balance abuse prevention against false lockouts |

**Never treat step count as a proxy for assurance.** A proper WebAuthn exchange can be faster than manually typed OTP while resisting phishing much better; a third code prompt may only increase user errors and support tickets.

## 2. Threat Model Defines the "Protection Floor"

Before optimizing UX, clarify **what assets are protected against whom**. A policy focused solely on reducing login drop-off can accidentally let attackers pick the weakest branch.

Common risks:

- **Phishing and real-time OTP relay:** fake sites capture valid codes to sign in at the real service.
- **MFA fatigue:** flooding push prompts to pressure users into tapping Approve.
- **Session/token hijacking:** attackers hold cookies or tokens, bypassing login MFA on subsequent requests.
- **Recovery channel hijacking:** SIM swapping, compromised mailboxes, or tricked support disabling MFA.
- **Unauthorized factor enrollment:** a hijacked session binds the attacker's passkey or seed.
- **Identity data leakage and tracking:** excessive collection of IP, location, device fingerprints, or biometrics.
- **Locking out legitimate users:** lost devices, incompatible assistive tech, poor connectivity, or single-device mandates.

Policy questions to answer:

1. Which **assurance level** do the account and action require?
2. Is a **phishing-resistant method** mandatory?
3. What reauthentication frequency and evidence freshness are reasonable?
4. When the primary method is unavailable, what **equivalent-assurance alternative** applies?
5. Under high risk, should the system **step-up, restrict, delay, or deny**, rather than just asking for one more code?

**Set the minimum protection floor first, then reduce friction inside those bounds.** Especially for privileged accounts, a "trusted" IP or low completion rate never justifies allowing weak OTPs if policy requires phishing-resistant methods.

## 3. Look at the Full Journey, Not Just the Login Screen

The MFA experience spans multiple interconnected stages:

~~~mermaid
flowchart LR
    A[Factor enrollment] --> B[Normal sign-in]
    B --> C[Step-up on sensitive actions]
    C --> D[Device switch / factor replacement]
    D --> E[Recovery on lost access]
    E --> A
    B --> F[Error handling and support]
    F --> E
~~~

| Stage | User goal | Security boundary to preserve |
|---|---|---|
| **Enrollment** | Add an authenticator quickly and accurately | Requester must be authorized; provisioning secrets must not leak |
| **Sign-in** | Safe access with minimal steps | Verify credentials and MFA properly; issue scoped session |
| **Step-up** | Complete a sensitive action | Proof sufficiently strong, fresh, and bound to account and purpose |
| **Device change** | Keep access without disruption | Revoke untrusted old devices; never copy seeds via support channels |
| **Recovery** | Regain access when factors are lost | Verify recovery authority without creating easily social-engineered bypasses |
| **Support/errors** | Know what failed and how to proceed | Never ask users for OTPs, seeds, private keys, or recovery codes |

A system with fast daily sign-in yet **such painful device replacement that users send QR screenshots over chat** still has poor UX and undermined security.

### Measuring Time to Secure Access

Do not merely count seconds from clicking Sign In to reaching the home page. Assess **whether users can enroll reliably, complete actions, and recover safely when incidents happen**.

## 4. Comparing MFA Methods Across All Three Goals

No single method fits everyone and every scenario. The table below summarizes **typical traits**, not absolute rankings for every implementation.

| Method | Experience | Protection | Privacy / Accessibility |
|---|---|---|---|
| **Passkey/WebAuthn with proper user verification** | Often fewer steps; needs compatible devices and OS | Service-bound signature resists many phishing attacks; enforce origin/RP ID/challenge | Uses local PIN/biometrics; needs multi-device and alternative options |
| **Roaming FIDO key** | Carry key, connect/touch/verify | Strong phishing resistance with right policy and verifier | Helps users avoiding smartphones; check connector types and backups |
| **App-based TOTP** | Open app, read/paste code; works offline | Better than password alone, yet typed codes can be phished via relay | App switching and vision/motor effort can add friction; seeds need protection |
| **Push approval** | Single action on another device | Vulnerable to fatigue; number matching cuts mis-taps but is not phishing-resistant | Depends on alerts, network, interaction; avoid sensitive data on lock screens |
| **SMS OTP** | Accessible for some users | SIM-swap, porting, forwarding, and phishing risks | Needs no smartphone, needs number/signal; carrier costs, churn, and content exposure |
| **Email OTP** | Usable across many devices | Depends on mailbox security; not inherently an independent factor | Convenient, yet compounds risk when email is also the recovery channel |
| **One-time recovery codes** | Fallback when primary factors are lost | Equivalent to backup secrets; enforce strict use limits | Need safe storage guidance, accessible format, and replacement options |
| **Password re-entry** | Familiar but effortful | Does not create a second factor; phishable | Supporting password managers/paste beats forcing memorization |

**Key distinction:** passkey/WebAuthn uses public-key cryptography bound to the service; TOTP/SMS are values users read and can be tricked into typing into fake sites. Never claim number matching or transaction OTPs inherently match **phishing-resistant authentication**.

### MFA Is More Than "Asking Twice"

Two checks relying on **one secret or one compromised channel** can lack independence. For example, an OTP sent to an email mailbox open in the same hijacked session rarely provides an independent possession factor. Assurance must be judged by **method and threat model**, not step count.

## 5. Designing Convenient Passkeys Without Hiding Risks

Passkeys reduce password memorization and code typing. However, poorly explained flows confuse users when prompted for a **device PIN or fingerprint**.

### What to Explain Clearly

- Whether the user is **creating** or **using** a passkey, and for which account/service.
- That PINs or biometrics are normally **verified locally by the authenticator**; standard WebAuthn sites do not receive raw fingerprints.
- Whether passkeys may be **synced or device-bound**, depending on ecosystem and policy; never claim all passkeys stay strictly on one phone.
- That adding a passkey is a **significant security change** requiring verified authorization.
- How to **name, inspect, and revoke** individual credentials, and handle lost devices.
- What options exist when users lack biometrics, avoid phones, or prefer hardware keys.

### UX Mistakes to Avoid

1. Showing only "Failed" when the user cancels the browser dialog.
2. Treating a user cancellation as an "attack signal" and immediately locking the account.
3. Failing to distinguish **creating a new credential** from **signing in with an existing one**.
4. Failing to explain cross-device/nearby passkeys and backup options.
5. Asking users to send fingerprint images to support to "fix passkeys."
6. Not notifying users when a passkey is added or removed.
7. Offering no way to manage lost credentials or keys stored in synced ecosystems.

**Convenience must never skip verifier checks**: the server still must validate signature, challenge, origin, RP ID hash, account binding, and flags like user verification per policy.

## 6. OTP, Push, and Removable Friction

### Entering OTPs

An OTP form can reduce user errors without weakening server validation:

- Allow **pasting codes** from password managers or authenticator apps.
- Use **autocomplete/one-time-code** on supported platforms while weighing associated risks.
- Clearly label **where the code was sent** while masking personal details.
- Maintain compatibility with **keyboards, screen readers, and autofill**.
- Do not wipe the whole form when a digit is mistyped.
- Report **expired, wrong, or used** codes helpfully without leaking account state.
- Provide a **throttled resend** button without leaving unlimited active codes alive.
- Display **other method** options if SMS/push fails to arrive.

**Allowing OTP paste does not mean skipping OTP validation.** The verifier still enforces code age, attempt limits, single-use rules, and session/context binding.

### Push Notifications

- Show **where the request came from and what action it performs**, not just Approve/Deny.
- Provide a **"Not me"** option to deny and report unexpected activity.
- Prevent repeated push floods after denial; enforce rate limits and monitoring.
- For sensitive actions, display **the exact transaction payload** if the mechanism authorizes transactions.
- Never treat "tapped Approve" as proof the user read the details unless the design binds the data.

**Never trade away safety by auto-approving pushes or extending code lifetimes unconditionally.** Improve UX inside the safety boundaries of each proof type.

## 7. Accessibility Is a Quality Requirement, Not a Security Exemption

**Accessibility** means designing authentication so users with differences in vision, hearing, motor control, cognition, language, and device access can complete flows cleanly.

Web standards such as **WCAG 2.2**, especially **Accessible Authentication**, encourage avoiding mandatory cognitive function tests unless suitable alternatives or assisting mechanisms exist. These are design requirements; formal conformance must be evaluated against the **applicable WCAG criteria and level**, not merely claimed via an "accessibility supported" badge.

### Testable Principles

| Need | Common barrier | Better design |
|---|---|---|
| **Low vision** | QR codes with no guidance or hard-to-read OTP displays | Alternative paths, clear labels, screen reader compatibility |
| **Motor impairments** | Tiny multi-box OTP inputs, auto-jumping focus, short timers | One clearly structured input, paste/autofill, keyboard navigation |
| **Memory/transcription difficulty** | Memorizing strings while switching apps | Password managers, copy/paste, passkeys, or other policy-compliant options |
| **Hearing impairment** | Verification via voice calls only | Non-audio methods |
| **No smartphone** | Mandatory QR scanning or mobile app approvals | Security keys, equivalent methods, or approved procedures |
| **Weak signal / offline areas** | SMS/push fails to arrive in time | Less connectivity-dependent options like TOTP or FIDO keys where suitable |
| **Shared devices** | "Remember me" exposes accounts | Never force device trust; clear sign-out and bounded sessions |
| **Longer interaction times** | Silent code or session expiration | Clear warnings, safe restarts, well-chosen timeouts |

**"One method for all" does not exist.** A biometric passkey may delight one person while blocking another; a security key helps users without smartphones yet may not fit every port. Offer **multiple appropriately assured paths** rather than pushing one group onto weak methods.

## 8. Authentication Should Not Become a Memory Test

Several UX anti-patterns add zero attack resistance while hurting usability:

- Blocking password or OTP pasting.
- Forcing users to memorize and retype long strings from another app.
- Using image/audio-only CAPTCHAs with no accessible fallback.
- Relying on secret questions built from public personal facts as primary recovery.
- Requiring object/color/gesture identification with no alternative.
- Setting ultra-short manual-entry deadlines without clear renewal or restart options.

**Allowing password managers, paste, and autofill** cuts memory load and typing errors. Autofill boundaries should still be evaluated per application, yet blocking these helpers **does not inherently improve phishing defense**.

### Separating Proof Lifetime From UI Timing

TOTP lifetimes come from protocol parameters and verifier policy. **You do not necessarily have to stretch OTP windows** for slower typists. Instead:

1. Offer **passkeys/FIDO keys** or other suitable copy-free methods.
2. Support **pasting or autofill**.
3. Allow cleanly starting a **new challenge** upon expiry with clear guidance.
4. Preserve non-sensitive form inputs when re-verification fails.
5. Handle session timeouts and warnings accessibly without dropping security boundaries.

In this way, **accessibility and security limits can be engineered together**.

## 9. Keyboards, Screen Readers, and Form Errors

MFA UI must operate **without a mouse**, working seamlessly with screen readers and real assistive technologies.

Helpful controls:

- Inputs have **clear descriptive labels**: "6-digit verification code," not placeholders alone.
- Logical focus order; avoid unexpected auto-focus jumps.
- Error messages are programmatically tied to inputs and announced properly to assistive tools.
- Never use **red color alone** to signal wrong or expired codes.
- Show/hide password, resend, switch-method, and cancel controls have **clear accessible names**.
- All controls activate via **keyboard**, avoiding drag/drop or swipe-only gestures.
- Retain non-sensitive form fields after input errors.
- On MFA screen transitions, move focus predictably to the heading or status region.
- On small or zoomed viewports, avoid clipping controls or forcing horizontal scrolling.

**Testing with real users and assistive tools matters far more than automated scanners alone.** Automated tools catch missing labels or low contrast, yet cannot prove code entry, device switching, or recovery actually work end to end.

## 10. Diversity of Languages, Devices, and Environments

An MFA system may serve users with:

- Varying UI languages and number/date formats.
- Feature phones, older smartphones, public computers, or managed corporate devices.
- Unstable mobile networks, lack of roaming, or intermittent outages.
- Shared household contact numbers across multiple people.
- Financial constraints preventing hardware purchases.
- Inability to reach support hours during recovery needs.

### Design Principles

**First:** avoid single-platform lock-in unless policy requires it. State **supported devices/methods and real prerequisites** upfront before starting.

**Second:** when offering alternatives, validate **equivalent assurance**—never automatically downgrade non-passkey users to "SMS only."

**Third:** phrasing should name **the exact action**. For instance, "Use your security key to verify changing your recovery email" beats "AAL error" or "Complete verification."

**Fourth:** design support and recovery flows usable via legitimate channels when primary devices are lost, without forcing users to **hand OTPs or QR seeds to support agents**.

## 11. Minimizing Data Collection in MFA and Risk-Based Authentication

MFA systems and risk engines often process device, network, account, login-history, and behavioral signals. Collecting more data **does not equal better security**.

| Data type | Useful purpose | Limits to weigh |
|---|---|---|
| **IP / network** | Detect connection shifts, abuse, anomalies | NAT, VPNs, mobile carriers; never an MFA factor |
| **Approximate location** | Flag unusual sign-in geography | Can be wrong; avoid exact GPS when unneeded |
| **Device token / remembered device** | Reduce prompt frequency within policy | Can be copied, lost, or shared |
| **Device fingerprint** | Distinguish risk in certain models | Tracking risk, instability across updates, collisions |
| **Login behavior** | Detect automated stuffing or attacks | False positives and variance across users |
| **Authenticator info** | Validate credentials, state, and assurance | Store minimal metadata; protect seeds/credentials |
| **Passkey local biometrics** | Authenticator verifies user on device | Standard WebAuthn RPs **never need raw images/prints** |
| **Auth logs** | Forensics, anti-fraud, bypass detection | Never log OTPs, seeds, cookies, or raw tokens |

### Data Minimization Principles

1. **Clear purpose:** collect each signal for a concrete auth/risk control.
2. **Minimum necessary:** do not collect exact GPS just to detect country changes.
3. **Access restriction:** only required systems and staff can view the data.
4. **Appropriate retention:** never store indefinitely "just in case."
5. **Purpose limitation:** anti-fraud data must not silently feed ads or unrelated tracking.
6. **Transparency:** explain what is processed and why per applicable rules.
7. **Impact assessment:** check for bias or disproportionate burden on specific user groups.

**Privacy is not merely encrypting data at rest.** A system can use strong encryption on logs while still harvesting excessive identifiers and device fingerprints.

## 12. Biometrics: Avoid Misconceptions About What Websites Receive

During passkey prompts, users commonly see **fingerprint, face recognition, or device PIN** dialogs.

In **standard WebAuthn**, the authenticator performs local user verification and returns a **private-key signature**. The RP receives protocol outputs—including relevant flags—**not raw fingerprint templates or facial images**.

Avoid overgeneralizing, however:

- Another app might use **remote biometric recognition** and collect data directly; that is not standard WebAuthn.
- Devices and OSes manage biometrics under their own security/privacy architectures.
- **Attestation** and authenticator metadata can identify device models in specific setups; collect and retain them only when policy genuinely requires it.
- Biometrics **are not easily revocable secrets** like passwords; avoid collecting extra biometric samples just to "double-check" passkeys.

### In-Product Explanation Example

> "You can verify on your device using your PIN or unlock method. The service uses cryptographic key verification; we do not ask you to submit fingerprint images through a form."

Explanations must **match actual architecture**; never claim "no data is processed" if device logs or risk telemetry are actually collected.

## 13. Adaptive MFA: Use Risk Signals Without Mistaking Them for Factors

**Adaptive/risk-based authentication** adjusts verification requirements by action and context—for instance, a new session on an unrecognized device may trigger stronger checks.

Conceptual policy:

~~~text
If action = view normal content:
    require valid session and matching authorization

If action = change recovery channel / disable MFA / grant privilege:
    require minimum assurance level for the action
    require fresh step-up when policy mandates

If high risk detected:
    require additional verification, restrict, or deny
    do not assume a single valid OTP clears all risk

If risk signals are missing:
    do not automatically drop minimum security controls
~~~

This is a **general conceptual policy**, not executable production code.

### Risks in Scoring Systems Themselves

- **IP/VPN:** travelers or corporate VPN users change addresses legitimately.
- **Location:** coarse data can be inaccurate, especially over cellular networks or VPNs.
- **Device fingerprints:** browser updates, OS upgrades, or privacy tools can look like new devices.
- **Behavior:** slower interaction via assistive technology must not automatically look suspicious.
- **Missing signals:** denying location permissions or blocking trackers does not make someone an attacker.

**Risk signals are inputs, not standalone authentication proof.** Systems need handling for **false positives, privacy, and alternative verification** when scoring triggers erroneous blocks.

### Monitoring Disproportionate Impact

Measure failure rates, step-up triggers, and recovery rates across **device types, connections, methods, and usage contexts** without collecting sensitive personal attributes just to segment users. Where impact analysis is necessary, establish explicit purpose and data protections.

## 14. "Remember This Device" Can Help, Yet Is Not MFA

**Remember this device** reduces repeated MFA prompts on personal devices, typically via **cookies, tokens, or device state** persisted longer than a single login.

Risks:

- Cookies/tokens can be stolen or copied.
- Devices can be sold, lost, or shared.
- Users can forget they marked a public machine as trusted.
- Device fingerprinting for recognition can invade privacy.

### Sound Design

- Allow remembering only after **full required-assurance authentication**.
- Never enable by default on shared devices; keep the choice explicit and meaningful.
- Enforce **expiration, scope, and revocation** per trusted device/session.
- Upon password change, device loss, or suspected compromise, **invalidate related trust state**.
- For sensitive operations, still **enforce step-up at required assurance**, even on remembered devices.
- Briefly explain benefits and risks without pressuring users to opt in.

**Familiar devices and locations do not belong to knowledge/possession/biometric factor categories.** They inform risk scoring, never counting as an MFA factor merely because someone checked "Remember me."

## 15. Well-Timed Step-Up: Ask Less Often Without Blind Approvals

Rather than demanding MFA on every click, target **high-impact inflection points**:

- Changing recovery email/phone.
- Adding or removing authenticators.
- Changing passwords when policy requires fresh proof.
- Granting admin privileges or creating privileged tokens.
- Transferring funds or changing recipients.
- Exporting or deleting sensitive data.

**Step-up** may require a stronger authenticator or fresher proof. **Transaction confirmation** adds another need: users must verify **the exact action and payload** about to execute.

~~~mermaid
flowchart TD
    A[Active session] --> B[Action requested]
    B --> C[Check permissions and current assurance]
    C --> D{Strong and fresh enough?}
    D -- No --> E[Step-up with compliant method]
    E --> F{Succeeded?}
    F -- No --> G[Deny / safe recovery]
    F -- Yes --> H[Display sensitive payload for confirmation]
    D -- Yes --> H
    H --> I[Re-verify payload, session, and permissions]
    I --> J[Execute exact action once]
~~~

**Authentication freshness** has no universal magic number. Timeouts and frequency should match risk, policy, and usability. When a recent step-up remains valid within an approved scope, avoid pointless repeated prompts.

**Never reuse a generic MFA success** to authorize a transaction whose recipient or amount differs from what the user reviewed.

## 16. Account Recovery Must Be Accessible Yet No Weaker Than the Front Door

Recovery is often the highest-friction stage: lost phones, changed numbers, locked mailboxes, missing pushes, or unusable biometrics.

A resilient approach includes:

1. **Encourage enrolling backups** before emergencies: backup keys, secondary credentials, protected recovery codes.
2. Show **how to regain access** from the sign-in screen without leaking account existence.
3. Provide a **dedicated recovery verification workflow** when factors are lost—not just public personal questions.
4. Never force users to share OTPs, QR seeds, or recovery codes with support staff.
5. When replacing authenticators, **revoke untrusted old methods** and related sessions/tokens per risk.
6. Send security alerts via **established trusted channels**, especially on recovery changes.
7. For high-risk cases, consider **waiting periods, independent approvals, or temporary privilege caps**.
8. Support users **who lost primary devices/channels** without treating that as grounds to turn off all checks.

### Closing the Bypass

If a privileged account uses FIDO2 to log in yet lets anyone **disable FIDO via simple secret questions**, attackers will take recovery. Designing for accessibility never means leaving an unmonitored weak backdoor.

**Backup paths may differ in interaction mechanics while still meeting assurance requirements**, or operate as high-risk exception workflows with added layers of control.

## 17. Error Messages: Clear for Users, Restrained for Attackers

Error copy should tell users **what to do next** without revealing details that aid attackers.

| Situation | Usability-oriented message | Control to preserve |
|---|---|---|
| Expired OTP | "This code has expired. Request a new code or choose another method." | Reject old codes |
| Wrong OTP | "Could not verify the code. Check it or try another method." | Rate limits, anti-disclosure |
| Push not received | "Prompt not received? Check connectivity or use another registered method." | No auto-approve or unlimited sends |
| User cancels WebAuthn | "You cancelled verification. Retry or choose another method." | No session without verification |
| Insufficient assurance | "This action requires additional verification." | Server enforces step-up, not UI alone |
| Lost authenticator | "Choose a backup method or start account recovery." | Protected recovery |
| Session expired | "Your session has expired. Please sign in again." | Never resume stale sessions past policy |
| Risk-blocked | "Unable to complete this request right now. Please use official support channels." | Avoid exposing exploitable detection rules |

**Never use coercive error phrasing** like "Enter your code immediately or lose your account." Attackers mimic urgent wording in phishing campaigns.

### Distinguish Failed Auth From Missing Authorization

Successful MFA proves identity to some assurance level, **not permission** to view other accounts' data or escalate roles. Copy should avoid conflating "authentication failed" with "not authorized to perform this action."

## 18. Enforce on the Server—Never Let UX Govern Policy

UX optimization must live **inside server-side enforcement**.

Checks you must never skip:

- Valid MFA proof bound to the right **account, credential, and session**, unexpired and unrevoked.
- For WebAuthn: signature, challenge, origin, RP ID, and user verification per policy.
- For OTP: attempt limits, replay prevention, and proper secret/time-window management.
- On step-up: securely issue or upgrade sessions/tokens so pre-MFA sessions cannot access post-MFA privileges.
- On security/recovery changes: verify authority to make the modification.
- On transactions: verify exact **recipient, amount, and confirmed action**—never treat MFA success as transaction binding.
- Across APIs and mobile apps: never rely on "hiding buttons" in the UI.
- For recovery: restrict recovery-session scope and revoke affected factors/sessions.

### Anti-Pattern Example

~~~text
Frontend:
    if otpInput.length == 6:
        showProtectedScreen()

Backend:
    never checks session MFA state
~~~

That is **display logic**, not security. Clients can be altered or APIs called directly.

### Conceptual Server-Side Pattern

~~~text
Server:
    require valid active session
    require MFA/assurance meeting endpoint policy
    require user authorized for resource
    if sensitive action:
        require fresh, appropriate step-up
        require action-bound approval when policy requires
    if all pass:
        execute; else: deny
~~~

Examples are **language-neutral pseudocode**, not copy-paste production implementations.

## 19. Measure Security, Friction, and Privacy Together

A design cannot be declared successful from **MFA completion rate alone**. Use a balanced scorecard.

| Dimension | Useful metrics | What not to infer |
|---|---|---|
| **Experience** | Enrollment completion, sign-in duration, retry count, intentional cancels | Fast completion does not prove security |
| **Accessibility** | Errors by method/device, method-switch rate, assistive-tech feedback | High error rates in a group do not mean fraud |
| **Security** | Phishing incidents, unusual step-ups, MFA bypasses, takeovers, false accepts | Low alert counts do not mean zero attacks |
| **Availability** | SMS/push delivery, retries, IdP outages, recovery times | Stretching timeouts is not the only fix |
| **Recovery** | Recovery completions, recovery duration, manual tickets, false lockouts | High recovery rates do not ensure abuse resistance |
| **Privacy** | Data types collected, log access, retention, deletion requests, leaks | A consent banner does not prove minimal collection |
| **Risk engine quality** | False positives/negatives, contextual step-up rates, appeals | A risk score is not a verdict on the user |

### Two Policy Change Examples

**Change A:** migrating compatible users from manually typed TOTP to passkeys.

Expected impact: less app switching and fewer typos; higher phishing resistance. Still verify **assistive-tech usability, older devices, and recovery flows**.

**Change B:** allowing "never ask MFA again on familiar devices."

Expected impact: fewer login prompts, yet increased risk of token theft, shared-machine exposure, and takeovers. Never judge solely by completion rates.

### Measuring Without Logging Secrets

Log **event types, timestamps, methods, statuses, normalized error codes, and pseudonymous correlation IDs** under proper access control. Never log **OTPs, TOTP seeds, private keys, raw access/refresh tokens, session cookies, or biometric images**.

## 20. Experience and Security Test Matrix

Test on **authorized accounts, devices, and environments** using synthetic data; never collect real users' codes or sensitive details.

| Area | Scenario | Expected result |
|---|---|---|
| **Sign-in** | Valid passkey on supported device | Accesses right account; verifier checks full policy |
| **Alternative method** | No smartphone | Approved option meeting required assurance works |
| **Keyboard** | Keyboard-only OTP entry / method switch | Completes smoothly with logical focus |
| **Screen reader** | Reading OTP labels and errors | Announces fields, status, and next steps accurately |
| **Cognitive support** | Pasting code or using password manager | Not arbitrarily blocked; server still validates |
| **Vision** | Screen zoom and high contrast | Confirm buttons and guidance remain visible |
| **Time limits** | Slow typing causes OTP expiry | Clear message and fresh-code/method path |
| **Weak connectivity** | SMS/push fails to arrive | Helpful status, throttled resend, alternative options |
| **MFA fatigue** | Repeated unsolicited pushes | User can deny/report; system throttles and alerts |
| **Shared devices** | Do not enable device memory | Never forced to retain trust state |
| **Risk false positive** | IP shifts via VPN/roaming | Not auto-labeled fraud; appropriate verification path |
| **Privacy** | Denying precise location | Authentication remains possible; transparent policy |
| **Biometric data** | Standard passkey login | RP requires no raw face/fingerprint upload |
| **Action sensitivity** | Changing recovery email in normal session | Server enforces step-up |
| **Transaction binding** | Changing recipient after confirmation | Old approval rejected for modified payload |
| **API bypass** | Calling sensitive endpoint directly without MFA | Denied regardless of hidden UI buttons |
| **Recovery** | Lost primary authenticator | Valid recovery works; public questions insufficient |
| **Factor revocation** | Using revoked seed/credential | Verifier rejects |
| **Sessions** | Token from lost device | Revoked/bounded per incident policy |
| **Telemetry** | Debug/analytics active on OTP screen | No OTPs, seeds, QRs, cookies, or raw tokens logged |
| **Support** | Calling support about lost MFA | Never asked to read codes or send QRs in chat |

### Interpreting Results

A flow that **PASSES functionality** yet **FAILS accessibility** is incomplete. A flow easy to use yet **bypassable via API** also fails. Every UX tweak must re-check **protection levels and data collected**.

## 21. Application Scenarios

### Scenario A — User Without a Smartphone

A system forces everyone to approve via a mobile push app.

**Problem:** smartphone-free users are locked out. **Fix:** provide another approved method such as compatible FIDO keys or policy-compliant mechanisms; do not automatically downgrade rules for non-smartphone users.

### Scenario B — Unpasteable OTP

The UI blocks paste and splits input into six auto-focusing boxes. Assistive-tech users jump back and forth repeatedly and codes expire.

**Problem:** UI friction, not anti-phishing defense. **Fix:** allow paste, design clearly labeled inputs, fix focus behavior, and offer copy-free alternatives; enforce attempt/time limits on the server.

### Scenario C — Skipping MFA on Known IPs

An app lets privileged accounts skip MFA on the office network, even when adding another admin.

**Problem:** IP is not an MFA factor and networks can be compromised or accessed via VPN. **Fix:** keep mandatory assurance for sensitive actions, using IP only as a supplemental risk signal.

### Scenario D — Fast Passkeys, Weak Recovery

A user has phishing-resistant passkeys, yet helpdesk can disable them using only birth date and a new email.

**Problem:** attackers exploit the easier recovery branch. **Fix:** risk-tier recovery verification, audit actions, alert old channels, and revoke affected factors/sessions.

### Scenario E — Device Fingerprinting Causes False Blocks

After a browser update, a user is flagged as an unknown device and forced through repeated MFA.

**Problem:** fingerprints are unstable and pose tracking risks. **Fix:** review false positives, minimize unnecessary signals, offer clean verification, and stop treating fingerprint shifts as proof of fraud.

### Scenario F — Push Prompt Says Only "Approve?"

A user assumes they are confirming login while a request actually tries to change a payment recipient.

**Problem:** missing context and transaction binding. **Fix:** display exact details, bind approvals server-side, and use trusted methods/channels suited to high risk.

### Scenario G — Unneeded Extra Biometric Collection

A passkey website still requires uploading face photos to support "for extra safety."

**Problem:** collects sensitive data unrelated to WebAuthn verification and creates new privacy risk. **Fix:** clarify purpose, drop unneeded collection, and rely on standard authenticator verification.

## 22. Self-Assessment Exercises

**Exercise 1.** Distinguish **necessary friction** from **useless friction** in MFA. State evaluation criteria rather than counting steps.

**Exercise 2.** A user has no smartphone, yet their account requires phishing-resistant MFA. Propose an assurance-compliant alternative and deployment checks.

**Exercise 3.** Why does **blocking OTP paste** usually fail to improve phishing defense? How do you reduce input errors while keeping verifier protection?

**Exercise 4.** For passkeys using local biometrics, what does the website receive and what should it never ask users to supply?

**Exercise 5.** A policy allows remembering devices forever. Analyze the risks, expiration, scope, and revocation rules needed.

**Exercise 6.** An unfamiliar IP comes from business travel. How should **risk signals** and **authenticators** be separated to avoid false lockouts?

**Exercise 7.** A screen reader user cannot find "Try another way" after a failed push. Identify the UX/accessibility flaws and design a test.

**Exercise 8.** An MFA page collects precise GPS "for security." What questions on purpose, necessity, retention, and alternatives must be answered?

**Exercise 9.** An account uses a FIDO key, yet recovery needs only secret questions. Why does overall account protection drop?

**Exercise 10.** Design a step-up before changing a recovery email: method, freshness, displayed copy, server checks, and post-change alerts.

**Exercise 11.** Compare three metrics: **login success rate, account takeover incidents, and false user lockouts**. Why can't you optimize just one?

**Exercise 12.** Build a test matrix covering **no smartphone, assistive tech, weak network, expired OTP, push fatigue, false risk triggers, API bypass, and authenticator recovery**.

### Solution Hints

- Good friction has **measurable security benefit or directly enforces risk control**; friction from data-entry barriers should be removed.
- Backup methods must meet **assurance requirements**, never acting as MFA exemptions for a subset of users.
- Standard passkeys/WebAuthn use **signatures and local verification**; websites do not need raw biometric templates.
- IP, GPS, fingerprints, and remembered-device tokens **never become MFA factors on their own**.
- Privacy demands **minimizing collection, limiting purpose, access, and retention**—not encryption alone.
- Real security spans **enrollment, sessions, step-up, recovery, and APIs**, not just the sign-in screen.

## 23. Balanced MFA Design Checklist

- [ ] Identified **threats** and minimum assurance floors per account/action.
- [ ] Avoided using OTP screen counts as a strength metric.
- [ ] Provided **phishing-resistant** methods for resources requiring them, with commensurate alternatives.
- [ ] Protected authenticator enrollment and revocation; prevented recovery from becoming a bypass.
- [ ] Ensured suitable options when **lacking smartphones, signal, or using shared devices**.
- [ ] Ensured keyboard navigation, clear labels, logical focus, and intelligible errors.
- [ ] Tested screen readers and assistive tech across enrollment, login, and recovery.
- [ ] Avoided blocking paste/password managers/autofill without evaluated security justification.
- [ ] Provided retry/alternative flows on OTP expiry without dropping safety limits.
- [ ] Included context, deny controls, and fatigue protections on push prompts.
- [ ] Explained passkeys accurately regarding local PIN/biometrics and device management.
- [ ] Avoided collecting raw fingerprints/photos for standard WebAuthn.
- [ ] Separated **signals** from **authentication factors** in risk engines and reviewed false positives.
- [ ] Processed IP, location, and fingerprints only with clear purpose and necessity.
- [ ] Enforced retention limits, access controls, and purpose locks on risk data.
- [ ] Scoped, time-bounded, and made revocable any "remember device" feature.
- [ ] Triggered step-up at the right moments and assurance levels without pointless repetition.
- [ ] Confirmed exact payload on sensitive transactions rather than treating MFA success as approval.
- [ ] Enforced authentication, authorization, and assurance in backend/APIs rather than UI logic.
- [ ] Provided verified recovery and revoked affected factors/sessions upon device loss.
- [ ] Kept OTPs, seeds, QRs, cookies, raw tokens, and unneeded biometrics out of logs/analytics.
- [ ] Tracked **security, friction, accessibility, false lockouts, support load, and privacy** together.
- [ ] Included regression checks and user-group impact reviews in policy changes.

## 24. Summary

**Balancing friction, privacy, and protection does not mean splitting the difference and weakening all three.** Systems must hold a **risk-based minimum security floor**, then make steps within that boundary **understandable, accessible, and privacy-preserving**.

Key takeaways:

- **Protection:** prioritize methods matched to threats; phishing resistance and strong recovery outweigh pointless repeated OTP prompts.
- **Experience:** cut errors and interruptions via clean UI, valid backups, clear messages, and timely step-up.
- **Accessibility:** support diverse interaction paths so users without smartphones or using assistive tech are never pushed onto weaker security.
- **Privacy:** collect only necessary risk signals; IP, location, and fingerprints are not MFA proofs.
- **Operations:** measure outcomes across the full lifecycle from enrollment to recovery and enforce controls server-side on every endpoint.

**Core message:** *Effective MFA does not inflict maximum hassle on users; it reduces the right risks, at the right moment, with the right proof—while preserving privacy and access for legitimate users.*

### Guiding References

- **W3C Web Content Accessibility Guidelines (WCAG) 2.2:** criteria for forms, keyboard navigation, timing, and Accessible Authentication.
- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator selection, assurance levels, phishing resistance, sessions, and recovery.
- **OWASP Authentication Cheat Sheet and Multifactor Authentication Cheat Sheet:** MFA design, retries, step-up, phishing risks, and recovery.
- **W3C Web Authentication (WebAuthn) / FIDO Alliance:** passkeys, user verification, authenticators, and phishing resistance.
- **Privacy by design / data minimization principles:** purpose specification, collection limits, access control, and retention per applicable rules.

In real deployments, check **current standard versions, browser/device capabilities, legal requirements, and threat models**. Tables and scenarios here guide design and testing rather than prescribing one default config for every service.
