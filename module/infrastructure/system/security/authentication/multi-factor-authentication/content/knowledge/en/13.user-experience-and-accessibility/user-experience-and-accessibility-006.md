# Method Switching, Code Expiration, and Disconnections During Authentication

A user enters the right password and chooses to receive an OTP via SMS, but the text arrives late. They switch to an authenticator app, only for the app to show that **the code just expired**. At the same time, the phone loses network connectivity while a push prompt is still pending. If a system is built only for the happy path—"receive code → enter correctly → sign in"—users easily get stuck, mash resend, accidentally approve requests they did not initiate, or abandon the flow.

**A secure MFA experience** must also protect the messy moments: **switching methods**, **expired or undelivered codes**, **dropped connections**, **moving across devices**, and **users relying on assistive technologies**. The goal is not to turn every error into a successful login, but to ensure users **know the current state, have valid options, do not lose non-sensitive work, and are never funneled into weaker security**.

This lesson belongs to the **User Experience and Accessibility** chapter of **multi-factor authentication security**, applicable across all systems regardless of programming language, framework, or vendor.

> **Principle:** When authentication hits trouble, the system should **recover the user's journey**, never automatically **lower security requirements**. Method switching may choose only among registered, policy-approved factors; if no valid factor remains, direct the user into a **separate account recovery workflow**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **re-selecting an MFA method**, **resending a challenge**, **retrying a code**, **cancelling a request**, and **account recovery**.
- Model the state of a pending authentication step, including **expiration, disconnects, device changes, and user cancellation**.
- Craft messages for **expired codes**, **incorrect codes**, **missing notifications**, and **pending connectivity** that stay helpful without leaking sensitive info.
- Explain differences among **server-issued SMS OTPs**, **offline-generated TOTP**, **HOTP**, **push/OOB**, and **FIDO2/passkeys** during failures.
- Identify defenses against **phishing, replay, brute-force guessing, notification flooding, method downgrades, and session confusion**.
- Apply **WCAG 2.2** accessibility principles, including password manager support, pasting codes, keyboard access, screen readers, and time limits.
- Design test flows for flaky networks, disconnected devices, mid-flow method switches, and users with accessibility needs.

## 2. First, Distinguish Five Actions

| User action | Meaning | Security consequence to handle |
|---|---|---|
| **Retry** | Enter another code or repeat the action within the same request | Keep attempt limits; never revive old codes |
| **Resend code/prompt** | Generate a fresh challenge or resend per the method's mechanism | Define which code remains valid; rate-limit and prevent race conditions |
| **Switch method** | Pick another **already-registered**, policy-allowed authenticator | Bind to the same account/session/purpose; never auto-lower assurance |
| **Cancel authentication** | Stop the current request without granting access | Invalidate the pending challenge and block late callbacks |
| **Account recovery** | No valid factor remains usable; must prove ownership via a different workflow | Never treat as ordinary method switching; verify identity and re-bind factors/privileges |

For example, choosing **"Use registered security key"** instead of SMS is method switching. Saying **"I lost all my devices; email me to turn off MFA"** is high-risk **recovery**, not a peer option.

## 3. Standard Journey and Failure Points

A typical flow may run as follows:

1. User provides an identifier and passes initial authentication if required by policy.
2. Service determines the required **assurance level and currently valid methods** for the account/action.
3. User picks a permitted method, or the service selects a registered default.
4. Verifier creates a pending request bound to **account, session, purpose, authenticator/method, expiration, and state**.
5. User receives a code, confirms on a device, or completes a passkey prompt.
6. Verifier validates **right challenge, right authenticator, within lifetime, not replayed**.
7. Only when all policy checks pass does the service complete authentication or authorize the action.

**Fragile points** sit in steps 3–6: missing notifications, picking the wrong device, elapsed deadlines, unreadable QR codes, losing network after tapping Confirm, or screen readers missing updated error messages.

### Incident Map

| Incident | State user needs to know | Safe continuation path |
|---|---|---|
| SMS not yet arrived | Pending; can resend after cooldown | Wait, throttled resend, or switch to another factor |
| TOTP mismatch | Code invalid or stale; never expose seed | Check device clock, use current code, retry within budget |
| Push does not appear | No confirmation yet; device may be offline | Open official app / check network, retry, or switch factor |
| Code just expired | Challenge is no longer valid | Request fresh challenge; do not re-enter old code |
| Network drops while submitting | Outcome may be uncertain | Query server state; avoid triggering duplicate transactions |
| Switch method | Previous method no longer valid for this step | Fresh challenge bound to same purpose and assurance |
| Lost all devices | Normal MFA cannot complete | Dedicated recovery flow; never grant full session |

## 4. State Machine for an MFA Step

The system needs a **verifier-side state machine** rather than relying solely on the open webpage.

```mermaid
flowchart TD
    A["PRIMARY_STEP_DONE"] --> B["CHOOSE_ALLOWED_FACTOR"]
    B --> C["CHALLENGE_PENDING"]
    C -->|"Valid proof"| D["VERIFIED_ONCE"]
    C -->|"Wrong code, budget left"| C
    C -->|"Expired"| E["EXPIRED"]
    C -->|"Switch method"| F["SWITCHING"]
    C -->|"Cancel"| G["CANCELLED"]
    C -->|"Network error"| H["RESULT_UNKNOWN_OR_WAITING"]
    H -->|"Safe status check"| C
    H -->|"Server completed"| D
    H -->|"Expired / cancelled"| E
    F -->|"Another allowed factor"| B
    E -->|"New challenge within limits"| B
    D --> I{"Meets policy and right purpose?"}
    I -->|"Yes"| J["AUTHENTICATED_OR_AUTHORIZED"]
    I -->|"No"| K["DENIED_OR_STEP_UP_REQUIRED"]
```

**A UI disconnect does not prove the verifier never processed the request.** A lost HTTP response can make the screen say "failed" even though the server accepted the OTP. When connectivity returns, **reconcile request state** rather than accepting the same code twice or issuing duplicate sessions/transactions.

### Attributes to Track

```text
request_id          : unprivileged request identifier
account_ref         : verifier-resolved account
session_ref         : pending login/step session
purpose             : LOGIN or STEP_UP or AUTHORIZE_ACTION
required_assurance  : required level and method properties
selected_factor_ref : currently active authenticator
challenge_ref       : active challenge / OTP transaction
expires_at          : server-enforced expiration
state               : PENDING / VERIFIED / EXPIRED / CANCELLED...
attempt_budget      : overall retry throttling policy
```

This is a **conceptual model**, not a mandated schema. Never write OTPs, seeds, recovery codes, private keys, or live session tokens into logs.

## 5. Switching Methods Mid-Flow: Keep Intent, Replace Challenge

When a user waiting on SMS switches to a passkey, the service must **preserve critical security context** while **replacing method-specific state**.

**Preserve:**

- Account/subject and authenticating session/request.
- **Purpose:** sign-in, enrollment, reauthentication, or action approval.
- Minimum assurance floor, phishing resistance, and UV rules if mandated by policy.
- Abuse-prevention budgets scoped to the account and flow—never reset unconditionally.

**Recreate or update:**

- Selected authenticator and **permitted method subset**.
- Fresh challenge/OTP transaction for the new method.
- Expiration, resend count, state, and link to the prior request.
- Pending state of the old method, preventing two paths from both completing.

### Safety Rules

1. Display only methods that are **registered, active, and satisfy the assurance level**.
2. Users switch via the **official interface**; never obey method-switch prompts sent via unfamiliar messages.
3. The verifier marks the old challenge **no longer valid to complete this request** before opening the new one.
4. Late results from the old push/SMS must **never complete** the switched request if policy allows only one active challenge.
5. If no allowed factors remain usable, show **recovery** instead of lowering requirements.
6. Audit switch events while avoiding leaking the full factor list to unverified callers.

**Switching methods is not enrolling a new factor.** Adding a new key or phone number requires a **dedicated authenticator-binding workflow**, not an inline choice on the MFA prompt.

## 6. Assurance Equivalence: Fallbacks Must Not Undercut Policy

A screen may put **"Use another method"** beside **"Lost your device?"**, yet those two options cannot share the same privileges.

| Action policy | Safe to switch to | Must never accept by default |
|---|---|---|
| Standard two-factor MFA | Another bound, compliant authenticator | Password alone or secret questions |
| **Phishing-resistant** required | Compliant FIDO2/passkey or other truly phishing-resistant method | TOTP/SMS simply because available |
| **UV** required in WebAuthn | Credential with verifier-checked UV | UP-only key or "tap to confirm" |
| Reauthentication to change MFA | Policy-allowed, sufficiently fresh backup factor | Long-lived old session or newly typed contact email |
| Specific transaction approval | Compliant method plus payload binding | An OTP from a different login request |

**A method can satisfy MFA without resisting phishing**, such as password + TOTP, yet cannot automatically substitute where policy requires **phishing resistance**.

For users unable to use biometrics, a **passkey/key with a PIN** can offer an equivalent path if compliant. Accessibility support **does not mean weakening security**.

## 7. Designing the Selection and Switching Interface

The UI should answer four questions: **What am I doing? What am I waiting on? What can I switch to? What happens when I switch?**

Recommendations:

- Show a task-focused heading: **"Verify to sign in"** or **"Verify before changing your recovery email."**
- Describe the current method and destination in **masked form** when doing so does not leak identity.
- Label **"Use another method"** clearly so keyboards and screen readers operate it cleanly.
- List only **still-permitted methods** with clear names: "Security key," "Authenticator app," "Phone ending in ••42."
- Upon switching, clarify **"Your previous SMS request will no longer work for this sign-in"** if that reflects actual policy.
- Do not force re-entering unrelated profile or transaction details merely because the user switched MFA methods.
- Provide clear **"Cancel sign-in"** and **"I no longer have any of these"** links leading to official recovery.

### Caution With Account Details

Before sufficient verification, listing "You enrolled a FIDO key and +84…" leaks account details. Protect against **account enumeration** contextually; disclose specifics only once the flow holds appropriate trust.

## 8. Expired OTPs: Explain the Right Kind of Timing

An OTP can expire because:

- A verifier-issued **SMS/push challenge** exceeded its TTL.
- A **TOTP** time step rolled into the next window.
- A **recovery code or OTP transaction** was consumed, cancelled, or revoked.
- The overall **authentication request** expired even if the user's code looked right.
- Attempt-limit policy or account status changed.

**Do not reuse a generic "Wrong code" message for every case** when safer diagnostics help, while avoiding internal hints that aid guessing or enumeration.

### Behavior on Expiration

1. The verifier is the **sole authority on validity**, never trusting client countdowns.
2. Give simple copy: **"This code has expired. Enter the current code or request a new one."**
3. Offer the next action suited to the method type.
4. Ensure old codes **cannot be accepted after cancellation or consumption**.
5. Keep non-sensitive context so users need not restart the entire workflow.
6. Avoid auto-resending codes repeatedly, causing spam or accidental lockouts.

**Code lifetime** and **session lifetime** are two separate clocks. An SMS challenge can expire while the pending login flow still lets the user choose another method.

## 9. "Resend Code" Means Different Things by Method

| Method | When users ask to "resend" | What to do |
|---|---|---|
| **Verifier-issued SMS/voice OTP** | Generate/deliver a fresh secret for the request | Clear policy on **whether old codes expire immediately**, TTL, send caps, single-use |
| **Verifier-issued email OTP** | Send a message code to a mailbox | Assess suitability; **email is not an OOB authenticator under NIST SP 800-63B-4** |
| **TOTP** | **Server has no code to resend**; app computes from seed and clock | Instruct opening the app for the current code and checking time sync |
| **HOTP** | Authenticator steps by counter, not pushed messages | Manage counter window/resynchronization per policy |
| **Push/OOB** | Can issue a new push request | Cancel/limit old requests; stop push fatigue and accidental approvals |
| **Passkey/WebAuthn** | Can issue a **fresh challenge** for the ceremony | Re-verify RP/credential/UP/UV and context; never "send OTP" |
| **Recovery codes** | No normal "resend same set" action | Route to controlled recovery if codes are lost |

### Pick a Clear Policy for Server-Issued Codes

A clear, safe rule: when issuing a new SMS OTP for **the same request**, the verifier **invalidates the old SMS code**, sets a TTL, and accepts the new code only once. If your system keeps prior codes briefly valid, document that accurately in UI copy so users aren't confused.

**Note:** Invalidating a server-issued OTP for **one request** does not erase an account's TOTP seed. For TOTP, the verifier manages **time windows, replay prevention, and attempt limits** per its own rules.

## 10. Offline TOTP: Codes Generate Locally, Yet Verification Still Needs Rules

TOTP normally generates **right on the device**, even without Internet, provided the app holds the seed and an accurate clock. Still:

- Websites/verifiers must **receive and check the code server-side** for remote login.
- Clock skew on the device can make a user-visible code **miss the verifier's accepted window**.
- TOTP uses **short intervals**; copying/typing delays can cause rotation right before submission.
- TOTP codes can be phished in real time; they **do not bind to RP/origin** like WebAuthn.
- Accepted codes within a time step need **replay protection** rather than unlimited reuse.

### Helpful Prompt

> **App code not accepted.** Open your authenticator app and enter the **newest displayed code**. Check your device's automatic date and time settings. If it still fails, choose **Use another method**.

Never tell users to **manually shift their clock** to "match codes" or send QR/seed screenshots to support. If clock drift hits many users, operations should analyze time sync and window policy; **widening windows too far** increases guessing exposure.

## 11. Push MFA: Connectivity Loss, Late Prompts, and Prompt Floods

Push relies on the secondary device/app reaching the verifier over an appropriate channel. Failure causes include:

- Disabled data, battery saver modes, or blocked background notifications.
- Network handoffs, roaming, or delayed push providers.
- Signed-out authenticator app or unbound device.
- Expired request whose push arrives **late**.
- Competing push prompts leaving users unsure which one they created.

### Proper Design

1. Primary app displays **"Waiting for confirmation on your registered device."**
2. If push does not pop up, let users **open the official authenticator app** directly to view pending prompts where supported.
3. Cap **request rate and total pending prompts** to defeat *MFA fatigue/push bombing*.
4. Bind every push response to **exact request, account, authenticator, and purpose**.
5. Reject "Approve" for any **cancelled, expired, or superseded** request.
6. Upon switching methods, late push responses **must never complete** the switched flow.
7. Let users tap **Deny / Not me** and trigger security incident handling.
8. For OOB compliance, check the exact protocol; **generic "Approve" taps do not satisfy secret transfer or full request binding**.

**Repeated prompts never mean "tap Approve to clear them."** UI copy should teach users to confirm only requests **they just initiated**.

## 12. Primary Device Disconnects: Uncertain Outcome

Suppose a user types a valid OTP and hits **Verify**, then Wi-Fi drops right after the request leaves.

Two possibilities exist:

- The server **never received** the verification request.
- The server **verified successfully**, but the response got lost in transit.

If the client blindly resubmits the same OTP, it may receive "code already used" even though **the first attempt succeeded**. If the client blindly assumes success without asking the server, it creates a **verification bypass**.

### How to Handle

- Show neutral status: **"Connection interrupted. Outcome uncertain. We will check once reconnected."**
- Where safe status lookup exists, **query request state from the server** upon reconnection.
- If the server reports completion, restore UI to the **server-confirmed session**.
- If still pending, let the user retry within real state and attempt budgets.
- If expired, let the user start a fresh challenge.
- Never auto-replay **sensitive business actions** on network timeouts; use request/transaction IDs and idempotency checks.

**The server is always the source of truth.** An offline UI never proves authentication or grants access.

## 13. Retries, Idempotency, and Concurrent Requests

Flaky networks tempt users to tap **Resend**, **Verify**, or **Switch method** repeatedly. Systems need rules so concurrent actions cannot corrupt state.

**Race condition example:**

1. User awaits SMS OTP for request A.
2. User clicks **Switch to passkey**.
3. Just then, SMS A auto-fills and submits.
4. Passkey request B also completes.

If both A and B can mint sessions or approve transactions independently, the system risks **double execution** or unintended authorization.

**Safeguards:**

- Transition `pending → switched/cancelled/verified` using **atomic updates** or equivalent locking.
- Track a single **active challenge**, never trusting arrival order at the UI.
- Use request IDs/idempotency keys where appropriate so retries return **the settled state** instead of re-executing.
- Mark accepted OTPs **consumed** immediately to block replay.
- Enforce both **resend cooldowns** and **total attempt budgets**, even across method switches.
- Invalidate related pending challenges on logout, session expiry, or suspected compromise.

**Never reset failure counters infinitely when users switch methods.** Attackers will hop between methods to multiply guessing attempts unless budgets apply across account/request scopes.

## 14. Accessibility Is Part of Authentication Security

An MFA design that blocks screen reader users or people with motor, memory, or visual limitations pushes them to **avoid MFA, share codes with helpers, or depend on weak recovery**.

Groups to consider:

- **Vision:** blind/low-vision users, text zoom, contrast, screen readers.
- **Motor:** tiny targets, fine precision, rapid device switching, fast typing.
- **Cognition/memory:** memorizing/copying strings, solving CAPTCHAs, unclear multi-step flows.
- **Hearing:** audio-only phone verification.
- **Device/network limits:** no smartphone, older hardware, poor coverage, roaming.
- **Temporary situations:** injured hands, dead battery, phone replacement, travel.

**Never assume biometrics are the only user-friendly option.** A security key with a PIN, passkeys with alternative activation, or compliant hardware authenticators work without needing a specific sensor.

## 15. WCAG 2.2: Accessible Authentication

WCAG 2.2 specifies web accessibility criteria including **3.3.8 Accessible Authentication (Minimum)** and **3.3.9 Accessible Authentication (Enhanced)**.

Relevant principles:

| Topic | Application in MFA |
|---|---|
| **No mandatory memory tests without support/alternatives** | Allow password managers, autofill/paste, or compliant alternative methods |
| **Keyboard operability** | Select methods, enter OTPs, resend, and cancel without a mouse |
| **Screen readers perceive errors/states** | Expose "Code expired" or "Pending" via assistive-tech status messages |
| **Clear labels and instructions** | Bind name, format, requirements, and errors directly to code inputs |
| **Timing and screen changes** | Avoid losing non-secret data; guide users when timers affect input |
| **Zoom / contrast / target size** | Method switchers and resend buttons remain readable and tappable on small screens |
| **No color-only or audio-only cues** | Verification results use clear text rather than color or sound alone |

**Handle timing carefully:** OTPs have TTLs for security; WCAG defines specific requirements and exceptions for time limits. Do not assume all code timers are automatically exempt, nor make OTPs live forever for "accessibility." Instead, **design a clean restart path upon expiry** and check against applicable WCAG criteria.

Reference: [W3C – WCAG 2.2](https://www.w3.org/TR/WCAG22/), especially 3.3.8, 3.3.9, 2.1.1, 2.2.1, 2.2.6, and 4.1.3.

## 16. OTP Inputs: Assist Users Instead of Setting Traps

Some UIs split codes into six tiny boxes, block paste, and run aggressive countdowns, creating **needless barriers**.

### Recommendations

- Use a **full label**: "6-digit verification code" and identify the active method.
- Allow **pasting the full code** and platform autofill where supported with appropriate user action.
- Consider a **single numeric-friendly field**; if using split boxes, verify keyboard navigation, paste, and screen reader behavior work seamlessly.
- Never arbitrarily disable **password managers, copy/paste, or assistive tools**.
- Do not clear the entire form or transaction on a code typo.
- On error, highlight the affected field and next step without **resetting attempt budgets**.
- When an OTP expires, let users request a new code or switch methods within policy.

**SMS autofill does not by itself prove high-assurance MFA.** The verifier still checks code, expiry, account, request, single-use, and attempt limits. Autofill must also be evaluated for message-access permissions and phishing context.

## 17. Timers and Time Notices for Everyone

A red countdown updating every second can overwhelm assistive-tech users.

**Do:**

- Show **clear milestone text** like "Code valid for about 1 minute" when accurate, while letting **the server enforce actual expiry**.
- Never require watching every second tick down to know what to do.
- Avoid announcing every second via screen reader live regions; prefer **brief milestone announcements**.
- Upon expiration, show **"Get new code"** or **"Use another method."**
- Preserve non-secret user input across code expiration.
- Never rely solely on color shifts or clock icons.
- For tasks needing extra time, offer an **equivalent-assurance MFA method** suited to the user rather than dropping assurance.

**Client timers are strictly UX aids**; never enforce security TTLs from phone or browser clocks that can drift or be manipulated.

## 18. Switching Between Apps and Devices: Preserve Context

Some users run websites on a laptop and authenticators on a phone; others run both on one phone and **switch apps**.

UX pitfalls:

- Returning to the browser **reloads the page** and wipes the pending challenge.
- Deep links open the wrong account or session.
- The browser closes the tab or the OS kills the background app.
- Another login tab is open on the same device; user types the code into the wrong screen.
- Late push alerts arrive for an already-superseded prompt.

**Sound design:**

1. Persist **request ID and state server-side**, not just in frontend memory.
2. On return, look up the pending state for the current session; explain cleanly if expired.
3. Display **purpose and service** being verified so users can cross-check.
4. Never accept responses across mismatched tabs or accounts.
5. For QR/number matching, follow standard- and policy-compliant ceremonies; two devices alone do not prove MFA.
6. Provide keyboard/accessible alternatives when QR scanning is impossible.

**Same-device flows do not automatically lack separation**, yet require evaluating threat models and protocols—a compromised device can become a single point of failure.

## 19. Error Messages: Clear to Users, Careful Around Attackers

| Scenario | Recommended phrasing | Avoid |
|---|---|---|
| Wrong OTP | "Invalid code. Check the current code and try again." | Revealing exact remaining guesses if that aids policy probing |
| Expired OTP | "This code has expired. Use a new code or choose another method." | "Login failed" with no continuation path |
| SMS not received | "Messages may be delayed. Wait briefly or resend once available." | Automatically blasting 10 SMS messages |
| Delayed push | "No confirmation received yet. Approve only prompts you just started." | "Just tap Approve on your phone" |
| Network drop | "Connection lost. Result uncertain; reconnect to verify." | Saying "wrong code" when server never replied |
| Method switch | "Switching to security key. The prior prompt will no longer work for this attempt." | Leaving multiple live challenges capable of granting access |
| No valid method left | "Cannot continue with current methods. View account recovery options." | Showing a "Skip MFA" button |
| Too many failures | "Unable to verify right now. Wait and retry or contact official support." | Exposing anti-brute-force algorithm thresholds |
| Suspected unknown request | "If you did not start this login, deny and report it." | Encouraging users to read OTPs to support |

Never turn neutrality into **useless vagueness** that leaves users hammering retry. At the same time, before sufficient verification, avoid messages that enable account enumeration or leak enrolled factors.

## 20. Anti-Abuse Without False Lockouts

**Tension:** overly strict limits lock out users on poor networks; overly loose limits invite OTP guessing, push spam, or method-hopping abuse.

Layered controls:

- **Verify rate limits** scoped per request, account, and relevant signals.
- **Resend limits** per destination channel and window to stop SMS/email flooding.
- **Push caps** to prevent MFA fatigue.
- **Preserve failure counters** across method switches and page reloads.
- Use progressive backoff for anomalies while avoiding mechanisms where strangers can **permanently lock out** legitimate accounts.
- Maintain **official support/recovery** for false lockouts or lost devices.
- Monitor repeated method switches for policy-evasion attempts without assuming every switch is malicious.

Both NIST SP 800-63B-4 and OWASP treat **attempt limits, OTP protection, authenticator lifecycle, and replay prevention** as core controls. Exact numeric thresholds must follow **applicable standards and policy**, never hardcoded UX examples.

## 21. Three Real-World Scenarios

### Scenario A — SMS Arrives After Switching to Passkey

**Context:** User enters password, requests SMS; after 40 seconds with no text, clicks **Use passkey**. The SMS arrives while WebAuthn is open.

**Expected flow:**

1. Verifier marks the SMS challenge for **this pending attempt** invalid for completion.
2. Creates a fresh WebAuthn challenge keeping account/session/purpose and assurance level.
3. UI clearly shows **passkey** is active and does not auto-submit SMS into leftover fields.
4. If the late SMS is submitted, verifier **rejects it per request state**.
5. If passkey passes, verifier completes exactly once; no duplicate session/transaction from the late SMS.

**Lesson:** method switching requires **server-side state synchronization**, not just swapping UI views.

### Scenario B — TOTP Rotates Mid-Typing

**Context:** User opens TOTP near the end of an interval, types slowly, and the code fails.

**Expected flow:**

1. Show **"Code invalid or expired"** and guide entering the newest displayed code.
2. Do not tell the user to reinstall the app or rescan the QR code.
3. Do not arbitrarily widen TOTP acceptance windows to hide the error.
4. If failures persist, advise checking automatic time sync and offer another valid factor.
5. Maintain guessing budgets and safe state tracking.

**Lesson:** offline TOTP avoids SMS delays, yet **device and verifier clock alignment** governs acceptance.

### Scenario C — Push Approved While Laptop Loses Wi-Fi

**Context:** User starts step-up on a laptop, approves push on phone, and laptop loses Wi-Fi before receiving the response.

**Expected flow:**

1. App displays **"Connection interrupted, checking status"** instead of failing outright.
2. Once online, client **polls/checks status** for the active request.
3. If verifier recorded success and the session remains valid, UI proceeds for the exact purpose.
4. If unprocessed or expired, offer a valid retry path; reject expired late pushes.
5. Never let one push response authorize **twice** or approve a different transaction.

**Lesson:** network recovery must uphold **single-use, session binding, and transaction binding**.

## 22. When Must the Flow Escalate to Account Recovery?

**In-session method switching** applies only when a **registered, policy-compliant authenticator** remains usable.

Dedicated recovery is required when:

- The user **lost all devices** or has no valid credentials left.
- Authenticators are locked, revoked, or physically broken.
- Recovery phone/email changed or is no longer controlled by the user.
- Remaining methods cannot satisfy the required assurance level.
- Compromise is suspected and current contacts or factors are untrusted.

Recovery must verify **account ownership** via alternative evidence and manage **binding new authenticators**, rather than simply turning off MFA. Review **existing sessions/tokens**, send alerts, and require fresh authentication at the required assurance level.

**Never "help" users by letting them register a brand-new phone number straight from the method switcher**, as attackers could supply a number they control.

## 23. Functional, Security, and Accessibility Testing

Run tests only in **authorized environments, accounts, and devices**.

| Test case | Expected result |
|---|---|
| Late SMS OTP submitted after switching to passkey | Old code cannot complete the switched request |
| Repeated method switching | Only the current permitted challenge stays active; spam and state drift blocked |
| Switching to a factor weaker than policy | Not offered or rejected by verifier |
| Attempting to switch to an unregistered authenticator | Disallowed; directed to recovery where appropriate |
| Replaying an already-used OTP | Replay rejected |
| Two simultaneous verification submits | Accepted/consumed at most once per policy |
| Server-issued OTP expired | Fresh-code path works; expired code rejected |
| "Resend TOTP" | UI directs checking the app rather than pretending server resends seeds/codes |
| Skewed TOTP clock | Safe guidance; acceptance window not stretched overly wide |
| Push approved after request cancelled | Stale approval cannot succeed |
| Push bombing | Rate-limited; deny/report controls available |
| Network drops before submit reaches server | Incomplete state preserved with clean retry |
| Network drops after server accepts code | Reconnect displays server result; OTP not accepted a second time |
| Logout while MFA pending | Prior request cannot grant access |
| Account locked/revoked mid-flow | MFA success does not override account status |
| Tab A session tries using Tab B MFA result | Cannot cross-complete wrong session/purpose |
| Screen reader announces OTP expiry | Clear status notice without per-second spam |
| Keyboard-only factor selection and verification | Entire journey operable without mouse |
| Pasting full code into input | Works cleanly without arbitrary paste blocking |
| Zoomed text and narrow viewport | Buttons/copy unclipped and operable |
| User unable to use biometrics | Compliant activation/login option available |
| SMS unreachable while roaming | Another registered, permitted method selectable |
| Spamming resend | Does not flood channel or reset failure budgets |
| No methods left | Safe recovery guidance; no "Skip MFA" button |
| Error message with suspicious link | Never tricks users into typing OTPs on fake domains |
| API called directly bypassing MFA UI | Server still enforces assurance, freshness, and purpose |

**Test with real assistive technologies**—at minimum keyboard, screen reader, and zoom on target platforms; visual inspection or automated scans alone cannot prove accessible usability.

## 24. Self-Check Questions

**Q1.** A user waiting on SMS switches to passkey, then receives the late SMS. Should both be accepted for "better UX"?

**A:** No. The verifier must track a single valid method/challenge state and reject late responses once the prior method was cancelled.

**Q2.** Can a phone without network access still generate TOTP codes?

**A:** **Usually yes**, because TOTP uses the seed and local clock. However, remote login verification still requires sending the code to the verifier, and clock drift can cause rejection.

**Q3.** Why shouldn't OTP pasting be blocked to "force manual typing"?

**A:** Blocking paste harms assistive-tech users and people with motor or cognitive barriers without stopping phishing or replay. Enforce defenses server-side while supporting safe copy/paste.

**Q4.** User clicks Verify and the network drops; the client doesn't know the outcome. Should the client assume wrong code and decrement retries locally?

**A:** No. Determine **whether the server received and verified the code** and sync state from the server rather than guessing pass/fail on the client.

**Q5.** An app mandates phishing-resistant FIDO2, yet "Use another method" lets users switch to SMS OTP. What is the flaw?

**A:** That creates a **downgrade**. Switchable options must uphold required assurance floors; if none qualify, deny or route to a separate controlled recovery/exception process.

**Q6.** A user cannot scan QR codes due to low vision. Should MFA be disabled for them?

**A:** No. Provide an equivalent, accessible authentication path—such as keyboard/PIN-capable methods or suitable authenticators. Accessibility never means lowering assurance.

**Q7.** A user retries SMS three times then switches to push, and the system resets the full failure budget for the new method. What is the risk?

**A:** Attackers can **bypass attempt limits** by hopping across methods. Manage budgets at appropriate scopes (account, request, channel) without resetting arbitrarily.

## 25. MFA Journey Design Checklist

### State and Security

- [ ] Distinguished **retry, resend, method switch, cancel, and recovery**.
- [ ] Verifier stores **account, session/request, purpose, required assurance, and challenge state**.
- [ ] Method switching selects only from **registered, active, policy-compliant factors**.
- [ ] Switching, cancellation, and expiry define rules for **late callbacks/responses**.
- [ ] TTL and single-use are enforced **server-side**, never trusting client clocks.
- [ ] Replay and concurrent requests prevented via atomic state updates or equivalent.
- [ ] Attempt and resend budgets are not unconditionally wiped on method switches.
- [ ] No silent downgrade from phishing-resistant methods to weaker OTPs against policy.
- [ ] No "Skip MFA" bypass on network loss or missing codes.
- [ ] Recovery is separate, identity-verified, and controls binding new factors.

### Experience and Accessibility

- [ ] Users know **what purpose they are verifying for** and which method is active.
- [ ] **Use another method**, **Retry**, or **Cancel** appear at appropriate states.
- [ ] Expiration and network messages specify **clear next steps**.
- [ ] Resend behavior matches SMS, TOTP, push, and passkey mechanics accurately.
- [ ] **Copy/paste and password managers/autofill** work where appropriate.
- [ ] Keyboard navigation, screen readers, zoom, and touch targets are tested.
- [ ] Status never relies on color, audio, or per-second timer ticks alone.
- [ ] Avoids unnecessary memorization/transcription; checked against WCAG 2.2.
- [ ] Compliant options exist for users without smartphones or unable to use biometrics.
- [ ] Non-secret transaction inputs are preserved when OTPs expire.

### Operations

- [ ] UI **reconciles server state** when connectivity returns.
- [ ] Idempotency prevents duplicate execution of impactful actions.
- [ ] Push includes rate limits, deny, and suspicious-request reporting.
- [ ] Logs capture request ID, method type, state/error, and timestamp **without leaking OTPs/seeds/tokens**.
- [ ] Tested flaky networks, delayed codes, tab switching, session revocation, and direct API calls.
- [ ] Official support guidance avoids secret sharing or untrusted links.
- [ ] Security impact of **every fallback path** is evaluated alongside the primary path.

## Key Takeaways

- **Method switching is not account recovery**; switch only among bound, assurance-compliant factors.
- **Code expiration is a normal state** needing clean continuation, never an excuse to disable MFA.
- **TOTP generates offline, yet verifiers still check proof**; SMS, push, and WebAuthn each retry differently.
- **Lost connectivity proves neither success nor failure.** Re-sync state from the verifier.
- **Replay defense, rate limits, session binding, and method assurance** must hold no matter how often the UI switches methods.
- **Accessible UX sustains strong MFA:** support pasting, screen readers, keyboards, reasonable timing, and proper alternatives.
- **Never let a weaker fallback undermine the entire policy.** When no compliant factor remains, escalate to protected recovery.

### References

- [W3C – Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication, keyboard access, timing, status messages, target size, and assistive-technology support.
- [W3C – Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): reducing cognitive function tests during authentication, assisting tools, and alternatives.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): OTP, OOB, restricted methods, attempt limits, reauthentication, and authenticator lifecycle.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor choices, MFA fatigue, factor replacement, and recovery.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, login throttling, reauthentication, and abuse prevention.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): sessions, timeouts, token protection, and revocation.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenges, RP/origin binding, UP/UV, and passkey verification.

**Scope:** Timing values, state models, and sample copy here guide UX–security design and review. WCAG conformance and MFA assurance must be verified against the **applicable standard version, target technologies, organizational policy, and testing with real users/assistive tools**—never claim compliance merely because a "Use another method" button exists.
