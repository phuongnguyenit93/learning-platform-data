# Displaying Request Context So Users Can Spot Fake Approvals

> **Chapter:** User Experience and Accessibility  
> **Module scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the fundamentals of multi-factor authentication (MFA) and related factors. This lesson covers **general security**, independent of programming language, operating system, or specific vendor.

## 1. Why Can a Single "Approve" Button Become a Weakness?

While working, someone suddenly receives a phone notification:

> "Sign-in request. **Approve** / **Deny**."

They have no browser open and did not just type a password, yet an MFA prompt popped up. They might think it is an app glitch, a leftover prompt from an earlier session, or something triggered by a coworker. If an attacker already knows the password and keeps triggering prompts, the user may **tap Approve just to make the notifications stop**.

This abuse pattern is commonly called **MFA fatigue** or **push bombing**. It demonstrates a case where adding another factor does not guarantee the user intentionally consented to **the right request**.

Context-free prompts create two problems at once:

- **Security:** users lack cues to spot attacker-initiated prompts, or realize too late.
- **Usability:** legitimate users confuse simultaneous requests, waste time, mis-tap, or do not know how to respond to anomalies.

This lesson aims to turn MFA prompts into **informed decision points**: users understand **who is asking, for which account, on which service, to do what, from where, and when**—while the system performs **technical verification** instead of resting all security on user vigilance.

**Principle:** displaying context helps detect fraud and reduce errors, yet **does not by itself turn push/OTP into a phishing-resistant protocol**.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize suspicious MFA prompts and the risks of blind approval.
2. Distinguish **UI context**, **authenticator proof**, **authentication intent**, and **transaction approval**.
3. Select key fields for prompts: service, account, action, device, timestamp, and bounded location signals.
4. Explain **number matching/challenge transfer**, how it differs from bare Approve buttons, and NIST SP 800-63B-4 OOB rules.
5. Design clear interfaces for concurrent requests, delayed callbacks, and cancelled prompts.
6. Avoid creating false assurance from spoofable IPs, geography, logos, or device names.
7. Provide safe **Deny, Report suspicious request, and Switch method** actions without opening MFA bypasses.
8. Evaluate accessibility under WCAG 2.2, including users unable to copy/memorize codes, screen reader users, and smartphone-free users.
9. Write security–UX checklists and test suites for MFA approvals.

## 2. Four Concepts to Distinguish

| Concept | Question it answers | Example | What it does NOT prove |
|---|---|---|---|
| **Request context** | What does this request look like and what is it for? | "Sign in to HR Portal, Firefox on Windows, 14:32" | That the user actually initiated the request |
| **Authentication intent** | Did the user **actively participate** in this auth step? | Entering a code from the primary screen into the authenticator app | That the user wasn't tricked about the site or transaction |
| **Authenticator proof** | Did the bound authenticator respond validly? | Valid OOB secret; signed WebAuthn assertion | That the user is authorized for every action |
| **Transaction approval** | Did the user agree to **the exact payload**? | Confirming recipient, amount, transaction version | That mere sign-in authorizes arbitrary transactions |

**Context helps humans judge.** It is not a fourth factor category, not legal identity proof, and never replaces server-side checks of signatures, challenges, expiration, sessions, or authorization.

### 2.1. Context Must Bind to an Identified Request

~~~text
Authentication request (conceptual model):
  request_id       : R-731...  (server-generated unpredictable ID)
  account_id       : bound account
  relying_party    : HR Portal
  action           : new sign-in
  created_at       : 14:32:10 UTC+7
  expires_at       : policy expiration
  client_context   : browser, OS, device, network signals
  authenticator_id : registered authenticator app
  required_policy  : required MFA level
  status           : PENDING / DENIED / EXPIRED / COMPLETED
~~~

This is not a universal vendor schema. It illustrates that **notifications and Approve/Deny actions must reference a specific server `request_id`**, rather than "the account's latest request."

If a user opens two browser windows, each authentication needs distinct context. The system must never display Window A's details while completing Window B's session.

### 2.2. Which Sources Are Trustworthy?

- **Account, service name, and action:** pull from trusted RP/IdP registrations, not arbitrary strings supplied by the caller.
- **Creation time, status, privilege scope:** pull from verifier-controlled request records.
- **Browser, OS, device name:** inferred from user agents or client metadata and **can be spoofed or inaccurate**.
- **Login location:** usually an **estimate from IP address**, not verified GPS.
- **Amount, beneficiary, requested permissions:** pull from the **server-side transaction record**, never from a freeform client string.

**Priority order:** policy/system-verified facts first; unverified risk signals second, labeled accordingly.

## 3. Fake Approval Patterns Users Must Spot

### 3.1. MFA Fatigue and Push Bombing

Attackers holding a valid password but no second factor spam push requests so the user's phone buzzes nonstop. With bare **Approve** buttons, users risk mis-tapping or approving out of annoyance.

**Warning signs:** prompts arriving while not signing in, rapid bursts, or mismatching the active service or device.

**Controls:** push rate limiting, anomaly alerts, OOB secret transfer between channels per standard, and accessible deny/report buttons.

### 3.2. Vishing: "I'm Tech Support, Tap Approve"

A caller pretending to be security claims "the MFA prompt is a security test" and tells the user to approve it.

**Rule for users:** support staff never need you to **approve a sign-in request you did not start yourself**. When unsure, deny and verify through official support channels—never call numbers or click links inside suspicious messages.

### 3.3. Fake Login via Phishing Relay

A user enters their password on a lookalike site. The fake site relays credentials to the real service, triggering a **genuine MFA prompt** on the phone. The prompt can even show the legitimate brand name because the real service issued it.

This shows why **an accurate brand name still does not prove the user started the session on the real website**. Context helps spot anomalies, yet cannot reliably stop real-time relay phishing.

### 3.4. Confusing Concurrent Requests

While signing into App A, request B arrives right after. Both alerts carry similar logos. If prompts say only "New sign-in," the user may approve B thinking it is A.

The fix is **clear per-request identification**, meaningful distinguishing details, server-side request ID/state tracking, and invalidating cancelled or stale requests.

### 3.5. Sensitive Operations Disguised as Sign-In

A request actually **registers a new security key**, **changes the MFA phone**, or **grants data permissions**, yet the alert only says "Verify identity." Users may approve without grasping the consequence.

**For sensitive operations, state the exact action clearly.** "Sign in," "Add authenticator," "Change email," and "Approve transaction" must never share one vague label.

## 4. What Information Should an MFA Request Display?

### 4.1. Minimum Helpful Fields

| Field | Suggested display | Value to user | Trust / privacy note |
|---|---|---|---|
| **Action** | "Sign in" / "Add security key" | Clarifies intent and risk | Derived from server-side action, not client |
| **Service / RP name** | "HR Portal" | Matches against active task | Use managed registry names, not self-asserted strings |
| **Account** | "p\*\*\*@example.com" | Prevents personal/work mix-ups | Mask identifier on lock screens |
| **Start time** | "14:32 today (UTC+7)" | Compares to user's action time | Show clear timezone, server clock |
| **Device / browser** | "Firefox on Windows" | Recognizes familiar setups | Spoofable/inaccurate; label "from device signal" |
| **Estimated network region** | "Hanoi area, IP estimate" | Extra anomaly signal | VPN, proxy, mobile networks skew it; never sole proof |
| **Matching / request code** | Secret **transferred between two channels** | Cuts blind approval, links exact flow | Do not expose secret codes externally |
| **Status / expiry** | "Expires in…" | Prevents acting on stale prompts | Expiration enforced server-side |
| **Negative action** | "Not me / Report" | Makes denial and reporting effortless | Prominent, not buried in submenus |

Not every field always has reliable data. **Missing context is better than fabricated precision:** if device type is unknown, show "Unknown device" instead of a misleading default name.

### 4.2. Presentation Order

An easy-to-scan layout prioritizes:

1. **What action are you approving?**
2. **For which account and service?**
3. **Did you initiate this action yourself?**
4. **What proof links the primary session to the authenticator?**
5. **Do supporting signals make sense?** (device, time, estimated region)
6. **Do you want to deny or report anything suspicious?**

Bright button colors must not replace clarity. Avoid layouts with a **giant green Approve button at the top** and a **tiny, faded Deny link**: that nudges rushed decisions.

### 4.3. Do Not Leak Sensitive Data on Lock Screens

Push *previews* appear on locked phones or smartwatches. Never expose in full:

- Full emails/identifiers, employee IDs, phone numbers.
- Financial transfer details, confidential titles, or internal roles.
- Remotely usable verification codes.
- Data letting onlookers enumerate accounts or systems.

**Tiered display example:**

- **Lock screen:** "New authentication request. Open the app for details."
- **Inside the protected authenticator app:** service name, masked account, action, timestamp, device signals, and secret-transfer input.
- **On the primary transaction screen:** payload details requiring confirmation and status.

**Never sacrifice lock-screen privacy just to show rich context.**

## 5. From Blind Prompts to Contextual Requests

### 5.1. Weak UI Example

~~~text
Authentication Notification
------------------------------------
Sign-in requested.

[ APPROVE ]   [ DENY ]
------------------------------------
~~~

The user has no idea which service, account, time, device, or whether they started it. Worse, if **Approve works straight from the lock screen**, users tap without reading.

### 5.2. Stronger UI Example

~~~text
VERIFY SIGN-IN REQUEST

Service:     HR Portal (registered)
Account:     p***@example.com
Action:      New sign-in
Started:     14:32 today, UTC+7
Browser:     Firefox on Windows (estimated signal)
IP region:   Insufficiently reliable to determine

Do you currently have this service's sign-in screen open?

Enter the code displayed on your sign-in screen
into the authenticator app to continue.

[Code from sign-in screen: ______]

[ CONFIRM CODE ]     [ NOT ME ]

If you did not start this sign-in: do not confirm.
Select "Not me" to deny and report.
~~~

**This is a conceptual example**, not a claim that any OOB app automatically passes NIST via UI alone. The verifier must still authenticate the OOB device, check the code, enforce expiry, single-use, attempt limits, and maintain exact request binding.

### 5.3. When the Action Modifies MFA

~~~text
SENSITIVE ACTION: ADD AUTHENTICATOR

Service:       Account Management
Account:       p***@example.com
Action:        Register a new security key
Requested at:  14:40 (UTC+7)

If you are only signing in, DO NOT confirm this request.
If you are not actively adding a key, deny and report.

[ CONTINUE SECURE VERIFICATION ]
[ NOT ME ]
~~~

Putting the **specific action** in the very first line lets users spot anomalies before even reading IP or device metadata.

### 5.4. Spoofed Service Names

Polished logos, brand colors, and "Company" labels do not prove authenticity: rogue apps or phishing messages can imitate branding.

Users should confirm inside their **registered, trusted authenticator app**, never following SMS/email links to an "Approve MFA" webpage. Services must secure OOB channels and device identity rather than trusting callbacks that merely self-declare an app name.

## 6. Number Matching and NIST OOB Requirements: Easily Misunderstood Details

### 6.1. Number Matching as True Cross-Channel Secret Transfer

An effective defense against *blind approval* works as follows:

1. User **opens a genuine login session** on the primary device.
2. Verifier generates a **short-lived random secret** and displays it on the **primary channel**.
3. Authenticator receives the prompt via a **bound, authenticated secondary channel**.
4. User **transfers the secret from the primary screen into the authenticator app**, such as typing the displayed digits into the app.
5. Verifier checks matching secret, matching request, matching authenticator, within expiry, and **not previously used**.
6. Only when all pass does the verifier accept; never issue a session merely because the user opened the prompt.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Primary Channel / Browser
    participant V as Verifier
    participant A as OOB Authenticator App
    U->>P: Actively start sign-in
    P->>V: Request MFA for flow R1
    V-->>P: Display random secret 731205
    V->>A: Push R1 over authenticated channel
    A-->>U: Show R1 context and code input
    U->>A: Enter 731205 seen on primary screen
    A->>V: Reply over protected secondary channel
    V->>V: Verify secret + R1 + single-use + expiry
    V-->>P: Succeed only if all checks pass
~~~

The code `731205` is **illustrative dummy data**, not a live secret. The reverse NIST pattern—**receiving a code on the secondary channel and typing it into the primary channel**—also works. In both directions, a secret is **transferred** between primary and secondary channels per protocol.

### 6.2. Comparing Two Numbers and Tapping Approve Fails NIST 2025

**Normative detail to note:** NIST SP 800-63B-4 explicitly states that **displaying the secret on both channels and asking the user merely to compare and tap Approve** is no longer acceptable under its OOB requirements, because users can approve without checking during MFA fatigue attacks. Presenting **a list of numbers to pick from** also fails the secret-transfer requirement due to guessing risk.

Distinguish clearly:

| Design | Assessment |
|---|---|
| "Sign-in request. Tap Approve" | Prone to blind approval; not NIST secret transfer |
| Show matching number on laptop and phone, ask "Do they match?" | **Does not satisfy** the NIST SP 800-63B-4 OOB form noted above |
| Laptop displays code; user **types code into authenticator** | Performs secret transfer; must also meet other verifier/OOB rules |
| Authenticator receives code; user **types it into primary session** | Performs secret transfer; must also meet other rules |
| "Pick one of three numbers shown on phone" | Insufficient per NIST notes on list selection |
| WebAuthn/passkey with origin/RP ID binding and proper UV | **Different cryptographic mechanism**, not reliant on UI number matching for phishing defense |

Never label every "number matching" UI equally secure. Verify **whether a secret is transferred, whether the verifier binds the exact request, and whether the channel is authenticated**.

### 6.3. Limits of Number Matching

- Attackers running fake sites can **relay the number** in real time if users interact with the phishing page.
- Users may type a number read aloud by a social engineer over the phone.
- Malware on a compromised endpoint can render fake context.
- During concurrent prompts, users may transfer the right digits to the **wrong request** without strict request IDs and state binding.

**Thus number matching helps counter blind approvals, yet must never be marketed as phishing-resistant solely for adding a number step.** Under NIST, manually transferred OTP/OOB lacks cryptographic verifier-name binding required for phishing resistance.

### 6.4. Technical Conditions That Must Still Hold

Under NIST SP 800-63B-4 for OOB:

- Random secret of **at least six decimal digits or equivalent**, generated using an approved cryptographic random source.
- OOB authentication completes within **at most 10 minutes**.
- Secret accepted **only once** within its validity period.
- Secrets under 64 bits require **account-scoped attempt limits**.
- Issuing a fresh secret **must not reset** failed-attempt counters.
- Push systems **should rate-limit or cap total prompts** since the last successful authentication.
- OOB devices must be identified/authenticated and use protected channels per standard; PSTN carries specific restrictions.

**Context display never replaces these technical controls.**

## 7. Recognizing and Handling Fake Requests in Practice

### 7.1. Rules for Users

If a prompt appears when you **did not actively sign in or trigger an action**:

1. **Never approve or enter a code** just to dismiss the notification.
2. Select **Not me / Deny** inside the trusted authenticator app if available.
3. Report the **suspicious request** via official channels; never follow links or phone numbers inside untrusted alerts.
4. Inspect account activity and active sessions from the genuine app/website.
5. If prompts repeat, alert security/support; consider changing your password if compromised, revoking unknown sessions, and auditing bound authenticators.

**One strange prompt does not automatically prove account takeover.** It could stem from someone mistyping a username, a stale flow, or an unexpected sync. Still, **never approve** unless certain you initiated it.

### 7.2. Distinguish Deny From Report

| Action | Goal | Design requirement |
|---|---|---|
| **Deny this request** | Cancel one pending challenge | Cancel only that request; never turn Deny into Approve |
| **Not me / Report suspicious** | Cancel and emit security signal | Log/monitor cleanly without forcing long user essays |
| **Expired** | End by timeout | Never permit completion after timeout or cancellation |
| **I am signing in, need info** | Let user re-check and try a valid method | Never lower security or bypass MFA |
| **Choose another method** | Use another bound, compliant factor | Never enroll a brand-new factor on password alone |

A single Deny **should not permanently lock out the account by default**, as attackers could weaponize it for denial of service. However, repeated Denies, anomalies, or takeover indicators should trigger security policies like step-up, push throttling, or investigation.

### 7.3. Risk-Tiered Response

| Indicator | Response direction |
|---|---|
| One unexpected prompt | Deny; inspect via official channel |
| Dozens of consecutive prompts | Deny, report, system throttles push, investigate MFA fatigue |
| Unexpected **MFA/recovery change** prompt | Deny and prioritize investigating session/account compromise |
| Strange login alert plus suspicious session history | Audit sessions/tokens, password, authenticators, and recovery settings |
| User just tapped Approve by mistake | Report immediately; revoke sessions/tokens and secure the account |
| Transaction prompt shows wrong amount/recipient | Do not confirm; cancel transaction and report mismatch |

Exact responses depend on service capabilities and business policy; no single button resolves every incident.

## 8. Concurrent Requests: Prevent Cross-Session Approvals

### 8.1. Two-Tab Example

~~~text
14:32  Browser A: signs into HR Portal, request R1.
14:33  Browser B: signs into Finance App, request R2.
14:33  Phone receives two MFA prompts.

Requirements:
  - Display respective service/action/time on each.
  - Each response binds to its own request_id.
  - R1's secret must never complete R2.
  - Denying R2 must never flip into approving R1.
  - Late callbacks for cancelled R1 must never resurrect R1.
~~~

Saying only **"2 pending requests"** and letting the user approve the latest one causes mix-ups whenever notifications arrive out of order.

### 8.2. Minimum State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Create contextual request
    PENDING --> COMPLETED: Valid proof for exact request
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: Timeout
    PENDING --> CANCELLED: Flow cancelled/switched
    COMPLETED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

End states are **terminal**. Late callbacks must never turn `DENIED` or `EXPIRED` into `COMPLETED`. State transitions must be atomic across multi-server deployments.

### 8.3. A Secondary Channel Does Not Replace Server Verification

Even with clear prompts, the verifier still checks:

- Bound account and authenticator.
- Request ID and state.
- Authenticated OOB device channel.
- Valid, unused secret/challenge.
- Expiration and attempt budgets.
- Required AAL/method for the action.
- Delivery of result strictly to the **matching flow/session**.

If the secondary app offers "Approve all," or the server merely checks "any recent push approved" without request binding, great UI context cannot fix that logic bug.

## 9. Sensitive Transaction Context Must Be More Exact Than Sign-In Context

A login prompt and a payment authorization prompt carry **different impact levels**. For critical operations, asking "Do you confirm?" is insufficient.

### 9.1. Example Transaction Approval Screen

~~~text
CONFIRM BENEFICIARY CHANGE

Account:        *** 1042
Action:         Add payment recipient
Recipient name: Example Corp A
Account number: **** **** 8821
Bank:           Example Bank
Timestamp:      15:05, UTC+7

Compare these fields against the transaction
you just created in the primary app.

If recipient name or account number DIFFERS, deny.

[ CONTINUE SECURE CONFIRMATION ]
[ DENY AND REPORT ]
~~~

Names and numbers above are **dummy data**. Displaying key fields **helps users spot mistakes or payload tampering**, while high-assurance transaction approval also requires the server to **bind the approval decision to the exact transaction record**.

### 9.2. Binding to the Executed Payload

For actions needing transaction authorization:

1. Create a server-side operation record with an `operation_id` and **immutable version/payload**.
2. Display **risk-decisive fields**: recipient, amount, granted permissions, device, or new MFA factor.
3. Capture consent via a mechanism matching required assurance; where anti-tampering is needed, enforce **technical binding** between proof and payload.
4. Before executing, the server verifies the transaction record is **unmodified** and the authorization remains valid.
5. If payload changes, void old approvals and require fresh review.
6. Prevent double execution across user or network retries.

Per the OWASP Transaction Authorization Cheat Sheet, showing codes or collecting approvals without verifying the payload server-side risks **TOCTOU** bugs (data altered between check and execution).

**Never treat an account's six-digit OTP as a cryptographic signature over an amount/recipient.** Manual OTPs can be relayed and do not bind inherently to transaction payloads.

### 9.3. Show Enough to Distinguish Without Over-Exposing

Printing full account numbers or personal addresses risks shoulder-surfing or shared-device exposure. Conversely, showing only "Beneficiary \*\*\*" prevents spotting tampering.

Pick **useful distinguishing fields**—such as recipient name and distinguishing trailing digits—masking unneeded segments, showing full details only inside the unlocked app, and **never putting sensitive transaction details on the lock screen**.

## 10. Location, Device, and Risk: Supporting Signals, Not Verdicts

### 10.1. What Can an IP Address Tell You?

Services can infer an **approximate geographic region** from request IPs. Yet:

- VPNs/proxies place IPs in other cities or countries.
- Mobile carriers may route Internet egress far from the user's physical spot.
- IP geolocation databases go stale.
- Attackers can operate from the same city or use nearby proxies.

Therefore state **"Estimated region from IP: …,"** never **"You are in …"** as verified fact.

### 10.2. Device Names and Browsers Can Be Spoofed

A user agent reading "Chrome on macOS" is not hardware attestation. Managed devices with attestation/hardware keys offer stronger evidence when verified via proper protocols.

**Never let a familiar device icon serve as the sole reason to tap Approve.**

### 10.3. Clear Timestamps Help Spot Anomalies

Show local time with explicit timezone and status like "just requested" or "pending." Avoid vague **"Yesterday"** labels or countdown-only clocks when users reopen the app minutes later.

When info is uncertain, state its **confidence limits**. Honest UI helps users avoid both extremes: distrusting valid requests or blindly trusting fake prompts with plausible locations.

## 11. Accessibility: Identifying Requests Without Needless Burden

Clear context is more than extra text. Users may rely on screen readers, zoom, keyboard navigation, face motor or memory challenges, or be in distracting environments.

### 11.1. WCAG 2.2 and Accessible Authentication

**WCAG 2.2 – Success Criterion 3.3.8 Accessible Authentication (Minimum), Level AA** states that an authentication step must not force users to complete a cognitive function test such as memorizing, solving puzzles, or transcribing characters, **unless** an alternative or assisting mechanism falling under the criterion's exceptions exists.

This matters directly when systems ask users to **transcribe a code** between a login screen and an authenticator app.

**Balancing both goals:**

- When implementing NIST 800-63B-4 OOB, satisfy **cross-channel secret transfer** and related security rules.
- If code transfer creates cognitive/motor barriers, provide an **equally secure, more accessible option**, such as passkeys/WebAuthn with suitable activation, or an assisting mechanism evaluated under WCAG.
- **Never "solve" it by switching from secret transfer to "compare and tap Approve"** while claiming NIST OOB compliance; NIST 2025 explicitly rejects simple compare-and-approve.
- **Never arbitrarily block pasting or assistive tools** when protocol-compatible and safe within security boundaries; never force memorizing codes.
- Test directly with assistive-technology users rather than relying solely on visual review.

Offering a weaker, lower-AAL method just to "check accessibility" creates security inequality. The goal is **accessible equivalent-assurance methods**, not skipping controls.

### 11.2. Display and Interaction Requirements

| Need | Suitable design | Design to avoid |
|---|---|---|
| **Screen reader access** | Action, service, account, and status have clear labels and reading order | Icons or colors alone |
| **Low vision** | Flexible font sizes, contrast, zoom support | Tiny codes, cramped buttons, clipped text |
| **Keyboard/assistive input** | Selecting, typing, denying, and reporting are focusable/operable | Drag-and-drop or hidden gestures only |
| **Memory/transcription difficulty** | Passkeys or lower-burden compliant options; support pasting/entry | Memorizing long digits across screens |
| **Motor difficulty** | Large touch targets, no rush interactions | Tiny buttons, precision swipes |
| **Hearing impairment** | Clear text/visual states; not vibration/chime alone | Audio-only cues |
| **Concurrent requests** | Distinct name, timestamp, and state per prompt | Generic "Request 1, Request 2" |
| **Bounded time** | Early notices, visible expiry, clean restart path | Panic countdowns followed by auto-Approve or MFA skip |

### 11.3. Never Use Manipulative Time Pressure

Challenge expiration is a necessary security control, yet **flashing red timers, constant vibration, or "Hurry or lose your account!"** induces careless clicks.

Design should:

- Show expiration cleanly without sensational warnings.
- Allow restarting a valid request when expired; **never extend old codes infinitely**.
- Cap repeated prompts to prevent fatigue.
- Never auto-Approve on timeout.
- Offer an equivalent-assurance alternative when users cannot finish within the window.

### 11.4. Language and Localization

Context must use **plain language**; avoid raw codes like `AAL2`, `challenge_id`, `OIDC`, or "Token binding failed."

- "New sign-in to HR Portal" is clearer than "Second-factor request."
- "Didn't request this? Choose Not me" beats "Abort authentication flow."
- Display consistent times and timezones.
- Format currency amounts with **explicit currency units** and unambiguous separators.
- Keep security intent intact across translations; never phrase prompts as if **approval were mandatory**.

## 12. Prevent Fake Context and Unauthorized Context Disclosure

### 12.1. Preventing Request Payload Spoofing

An RP must never be allowed to send an arbitrary text string **"Sign into your account"** when the real operation is **"Add new key."** The verifier/IdP must maintain **well-defined action types**, registered RP names, and controlled message mapping.

In multi-tenant setups, use **authoritatively managed tenant identifiers**. Never trust app names or email labels self-declared by the caller.

### 12.2. Context Must Not Enable Account Enumeration

If anyone knowing an email address can fire unlimited pushes and observe which app, device, or location a victim uses, the system creates a data leak.

Protections:

- Throttle pushes and concurrent flows.
- Never return enumeration-leaking messages to unverified callers.
- Display sensitive context only inside the **bound authenticator** after unlocking the device/app.
- Limit what the RP shows before the requester proves authorization.
- Keep OTPs, seeds, private keys, and excessive PII out of logs and tickets.

### 12.3. Distinguish Context Display From Technical Binding

**Contextual UI** tells users **what to recognize**. **Protocol binding** lets the verifier **prove facts without trusting UI**.

A secure design needs both where applicable:

- Users clearly see the exact request and can deny it.
- Servers verify exact authenticator, challenge, flow, expiry, and assurance level.
- For passkeys/WebAuthn, verify origin/RP ID, challenge, signature, UP/UV per policy.
- For transactions, bind decisions to exact operation/version and re-verify at execution.

**Never promise "phishing-resistant" merely because a prompt displays IP, logo, matching number, or a map.**

## 13. Deployment Policy Checklist

### 13.1. Product and UX

- [ ] Every sensitive request uses a clear **action verb**: sign in, add MFA, change phone, grant permission, transaction.
- [ ] Service names and accounts come from managed records, not caller input.
- [ ] Timestamps, current state, and device/location info carry **reliability labels**.
- [ ] Moves beyond bare Approve/Deny buttons to standard-compliant verification.
- [ ] **Not me** button is prominent and operable via assistive technologies.
- [ ] Users see **exactly which request** they are denying without mixing two prompts.
- [ ] Lock screens reveal no sensitive data.
- [ ] Users can re-check or pick another bound authenticator without lowering assurance.
- [ ] Plain, localized copy without artificial time pressure.
- [ ] Smartphone-free, disabled, or copy-constrained users have safe options.

### 13.2. Engineering and Security

- [ ] Requests hold server-side IDs and **state**; responses bind to account/flow/authenticator.
- [ ] OOB devices use authenticated channels and verification per applicable standards.
- [ ] If applying NIST OOB, uses **cross-channel secret transfer**, not compare-and-Approve.
- [ ] Secrets are time-limited, single-use, brute-force throttled; resends never reset failure counts.
- [ ] Push rate limits, fatigue pattern detection, and anomaly alerts are active.
- [ ] Each request resolves once; late callbacks never resurrect closed flows.
- [ ] Context pulls from trusted records; IP/device metadata never substitutes for cryptographic proof.
- [ ] Methods match the **specific action's** AAL and phishing-resistance policy.
- [ ] Step-up for sensitive actions binds to exact operation and approved payload.
- [ ] Deny/Report telemetry feeds monitoring, incident response, and session protection.
- [ ] Accessibility, false rejects, completion times, and cross-request confusion are measured.
- [ ] Privacy, retention, and log/ticket secret-redaction reviews are complete.

### 13.3. Operational Metrics

| Metric | What to watch |
|---|---|
| **Unexpected request reports** | Rate of prompts users report as uninitiated |
| **Push bursts** | Rapid prompts per account, device, or time window |
| **False approvals** | Users mistakenly approving prompts in controlled tests |
| **Cross-request confusion** | Mix-ups when two prompts and codes arrive together |
| **Completion / abandonment** | Completion and drop-off rates per method |
| **Accessibility success** | Whether screen reader, keyboard, low-vision, and non-smartphone users succeed |
| **Latency** | Time from request start to prompt delivery and completion |
| **Deny/Report handling** | Whether Deny genuinely cancels the right challenge and alerts reach monitoring |
| **Context mismatch cases** | Discrepancies between RP actions and device-displayed details |
| **Session incidents after approval** | Whether sessions minted from anomalous requests are caught and revoked promptly |

Never treat a **high Approve rate** as the sole success metric—it may climb simply because users click fast without reading.

## 14. Test Matrix: Right Context, Right Request, Right Usage

All test cases must run on **authorized test accounts and devices**, never push-bombing real users or running live phishing outside simulation labs.

| ID | Test case | Expected result |
|---|---|---|
| T01 | User initiates login and gets prompt | Exact service/account/action/time shown; valid completion path |
| T02 | Push arrives when user is not signing in | **Not me** option available; no auto-approve |
| T03 | Same account gets rapid push burst | Throttling/anti-fatigue warnings trigger per policy |
| T04 | UI shows only "Approve/Deny" with no action | Flagged as **context-deficient**; never claimed NIST OOB compliant |
| T05 | Two matching numbers shown for compare-and-Approve | Not accepted as NIST 2025 OOB compliant |
| T06 | Primary-channel code typed into bound OOB app | Accepted only for matching request, unexpired, unused |
| T07 | Secondary-channel code typed into primary channel | Proper binding and OOB rules verified |
| T08 | Valid code re-submitted after acceptance | Replay rejected |
| T09 | Fresh code issued after failed guesses | Account failure budget not reset |
| T10 | Expired request, user hits confirm | Rejected; clean restart path offered |
| T11 | Request denied, late success callback arrives | Closed request is not resurrected |
| T12 | Flows R1/R2 active simultaneously; R1 response used for R2 | Fails to complete R2 |
| T13 | Deny R2 while R1 is pending | Only R2 cancelled; R1 handled per policy |
| T14 | UI claims "Add security key" while server records "Sign in" | Mismatch caught; wrong action not approved |
| T15 | Self-reported client string "My MacBook" | Not treated as trusted device proof |
| T16 | VPN IP resolves to another city | Marked "estimated from IP," not exact location |
| T17 | Push appears on lock screen | No OTPs, PII, or sensitive transaction data exposed |
| T18 | Spoofed name/logo from unregistered RP | Blocked or overridden by trusted registry name |
| T19 | User selects "Not me" | Cancels exact request and reports without long forms |
| T20 | Attacker floods requests hoping to trigger Deny lockouts | DoS mitigated; real user not permanently locked out by one Deny |
| T21 | Request changes MFA phone while copy says "Sign in" | Fails; must name the sensitive action |
| T22 | Transaction recipient/amount altered after confirmation | Old approval rejected for new payload |
| T23 | Screen reader reads context | Labels, reading order, states, and Deny button focusable |
| T24 | Keyboard-only navigation | Complete, deny, and report all operable |
| T25 | User cannot memorize/transcribe codes | Accessible equivalent-assurance method available per WCAG |
| T26 | Zoomed UI | Codes, action, and buttons remain unclipped |
| T27 | Connectivity drops during method switch | Never drops to password-only or completes cancelled prompt |
| T28 | API receives forged callback or replayed request ID | Blocked server-side; UI alone never suffices |
| T29 | Approving another device's prompt mid-flow | Distinguishing context and strict flow binding block mis-approval |
| T30 | Inspect logs, telemetry, and tickets | Zero OTPs, seeds, tokens, biometric templates, or excess PII |

### 14.1. Usability Testing Must Not Masquerade as Security Testing

Users can race through a flow quickly while still **accidentally approving fake prompts**. Measure all of:

- **Comprehension:** do users recognize requests they did not start?
- **Denial ease:** can they cancel and report without entering codes or calling support?
- **Precision:** with two prompts, do users pick the right one?
- **Accessibility:** can screen reader/keyboard users complete flows without exceeding memory limits?
- **Technical enforcement:** does the verifier actually reject forged callbacks, mismatched requests, reused codes, and expired tokens?

### 14.2. Three Key Concurrency Scenarios

~~~text
R1 — Push fatigue:
  Burst of requests hits the same device within seconds.
  Expected: throttled prompts, no auto-approve, clear reporting,
            and user never pressured to tap Approve.

R2 — Two requests with different actions:
  R1 = sign in.
  R2 = add new authenticator.
  Expected: UI states exact actions, and proof/decision apply
            strictly to the matching request.

R3 — Denial vs. late callback:
  User denies R1, then the network delivers a stale confirmation callback.
  Expected: R1 stays DENIED, never flipping to COMPLETED.
~~~

## 15. Practice Scenarios: How Should Learners Decide?

### Scenario A — Push Prompts While Sleeping

A user wakes up to multiple "Approve sign-in" alerts from midnight when they were not logging in.

**Handling:** do not approve; open the trusted authenticator app to deny/report the unexpected prompts; inspect sessions and security alerts on the official service. If repeated, notify security and rotate passwords/sessions per risk assessment.

**Lesson:** safety cannot rely solely on user alertness; services must rate-limit pushes and detect fatigue.

### Scenario B — Wrong Location Displayed

Someone in Ho Chi Minh City on a corporate VPN sees "Hanoi — IP estimate" in an MFA prompt. Service name, action, and number matching all align.

**Handling:** neither automatically cry fraud nor blindly trust IP alone. Verify **whether you initiated the request**, are on the official domain/app, and are transferring the code in the right flow. Location is secondary metadata, never overriding cryptographic checks.

### Scenario C — Prompt Switches From Login to Adding a Key

A user only tried to sign into the admin portal, yet the prompt reads "Add new security key."

**Handling:** deny and report, because the displayed action mismatches user intent. Audit sessions and account security; systems must protect authenticator binding as a distinct action with appropriate authentication rules.

### Scenario D — User Cannot Copy Matching Numbers

A screen reader user struggles to copy a code between laptop and phone before timeout. Support suggests "just give them bare Approve without the number."

**Handling:** never downgrade the active OOB protocol. Provide an **equally assured, accessible method**, such as passkeys/WebAuthn with proper UV, or an assisting mechanism evaluated against WCAG and authentication standards. Test with real assistive tools.

### Scenario E — Transaction Screen Reads Only "Confirm"

A user is adding beneficiary A while another request swaps the beneficiary to B. Because the MFA prompt hides the beneficiary, the user taps Approve.

**Handling:** display decision-critical details and **bind approvals to the exact transaction**. If the beneficiary changes, old approvals expire and the server re-checks before execution.

### Design Exercise

Suppose a service uses password + OOB app, supports passkeys, and lets users change phone numbers, add security keys, and approve transactions. Redesign the verification prompt to:

1. Create a **shared context template** plus action-specific fields.
2. Distinguish server-trusted data from **estimated IP/device metadata**.
3. Specify a privacy-safe lock screen vs. full in-app view.
4. Diagram **NIST-compliant cross-channel OOB code transfer** rather than compare-and-Approve.
5. Add a **Not me** button and describe its effect on the challenge.
6. Design prompts when two simultaneous requests hit one account.
7. Explain how callbacks and verifier decisions bind to exact requests.
8. Identify transactions needing payload display and operation/version binding.
9. Provide a smartphone-free/copy-free sign-in option **without** lowering required AAL.
10. Write tests for push bombing, late requests, spoofed requests, inaccurate locations, and screen readers.
11. Propose Deny/Report monitoring and compromise response policies.
12. State the exact limits of contextual UI against phishing relays and why WebAuthn is needed for phishing resistance.

**Passing criteria:** learners produce an interface helping users recognize "not my request" and "not my intended action," while proving the system **never approves across flows, reuses challenges, bypasses policy**, leaks data, or lacks accessible paths.

## 16. Summary and References

Users can **reliably reject** suspicious requests only when they understand **what the request actually does**. MFA prompts should therefore state action, service, account, time, bounded device/location signals, and accessible deny/report controls.

Yet **context display is not cryptographic proof**. A polished app still fails if callbacks ignore request IDs, codes can be replayed, or attackers relay prompts in real time. Under NIST SP 800-63B-4 OOB, ensure **cross-channel secret transfer** rather than compare-and-Approve; when protocol-level phishing resistance is required, consider **WebAuthn/FIDO2** with proper origin/RP ID, signature, and UV checks.

**Official Sources and Professional Guidance:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OOB secret transfer, push limits, single-use, timeouts, and phishing resistance.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 and phishing-resistant choices.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, challenge-response push, prompt limits, and factor changes.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): transaction payload approval, server-side policy, and preventing TOCTOU.
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): especially 3.3.8 Accessible Authentication (Minimum), keyboard access, contrast, and status messages.
- [W3C — Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum): supporting users with cognitive barriers during authentication.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): public-key choices, local verification, and service binding when properly implemented.
