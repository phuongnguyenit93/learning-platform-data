# Error Messages and User Support Without Leaking Sensitive Information

A user enters a one-time password (OTP), yet the screen only shows "Error 401." They do not know whether the code was wrong, expired, or interrupted by the network, so they keep clicking resend and call support. On another system, the screen reveals too much: "This account has phone number 09… and uses an authenticator app on iPhone," even though the caller has not proven they own the account. The first experience leaves the user stuck; the second leaks data that helps attackers target victims.

**Good MFA error messaging must simultaneously be helpful, accessible, and prevent leaking secrets or account state to the wrong person.** The system should explain the next step in clear language, while disclosing only information commensurate with the caller's verified authorization level.

This lesson belongs to the **User Experience and Accessibility** chapter, module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the fundamentals of multi-factor authentication and related factors**. Its scope is general information security, **independent of programming language, framework, or MFA vendor**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify sensitive information that can accidentally leak through login errors, recovery flows, code-delivery notices, and support interactions.
2. Write messages that are **helpful without confirming account existence, MFA methods, or recovery channels** to unverified callers.
3. Explain proper handling for wrong/expired OTPs, missing push notifications, unavailable passkeys, lost devices, and attempt limits.
4. Design accessible notifications for screen reader users, keyboard users, assistive devices, and users needing extra time.
5. Structure helpdesk workflows to **verify authority for factor changes** without asking users to disclose OTPs, seeds, QR codes, recovery codes, or passwords.
6. Create support reference IDs, logs, and tickets useful for troubleshooting without turning them into secret stores.
7. Test both legitimate user task completion and risks of information leakage or support-flow abuse.

## 2. Three Goals to Balance

| Goal | What the system must do | Common mistakes |
|---|---|---|
| **Helpful** | Explain what failed to complete and the safe next step | Showing only "Error" or unexplained internal codes |
| **Security & privacy** | Gate details by verified privilege; protect secrets in UI, emails, logs, and tickets | Showing "This email is not registered" or full recovery addresses |
| **Accessibility** | Provide text messages, screen reader announcements, keyboard operation, adequate time, and alternatives | Relying only on red borders; tight timers; blocking OTP paste |

Avoid both extremes—"every error says one vague sentence" and "every error dumps technical details." **Detail level must match verification state and data sensitivity**, while actionable guidance remains clear in both cases.

For example, someone not signed in should never learn whether an email is registered; yet someone actively on a valid challenge's code-entry screen still needs to know **how to retry, request a fresh code, switch methods, or contact support**.

## 3. Information That Can Leak Through Messages

Passwords and OTPs are not the only sensitive data.

| Information | Risk example | Mitigation |
|---|---|---|
| **Account existence** | "No account found for email X" vs. "Wrong password" | Use neutral messages in public flows |
| **Account security posture** | Telling a stranger "MFA is not enabled on this account" | Reveal details only at appropriate authorization |
| **Enrolled methods** | "User A uses SMS, not FIDO2" | Do not list factors before sufficient verification |
| **Contact/recovery channels** | Full phone numbers, secondary personal emails | Mask details where appropriate; reserve for verified users |
| **OTPs, recovery codes, seeds, setup QRs** | Recording codes in logs, support screenshots, or tickets | Never redisplay or store raw secrets unnecessarily |
| **Challenge state** | Disclosing that a code was right but already used, or exact remaining counter | Return minimal needed detail; enforce server-side replay checks |
| **Infrastructure data** | Stack traces, internal paths, hostnames, secret references | Use public error codes; keep diagnostics in protected logs |
| **Sessions and tokens** | URLs with access tokens, session cookies, secret callbacks | Strip from errors, analytics, tickets, and screenshots |
| **Personal and device data** | Exact location, device list, IPs, and serial numbers | Restrict to support purpose and viewing rights |

Even screen names or error codes can create a side channel if only existing accounts trigger a specific state. Evaluate the **entire response**, not just the visible sentence.

## 4. Permitted Disclosure Depends on Verification State

A practical rule is dividing flows into three levels:

| Requester state | Safe guidance to provide | Never disclose by default |
|---|---|---|
| **Unverified account state**: entering email, forgot password, requesting code | Confirm request receipt; state next steps and how to report errors | Whether the account exists, which methods are used, full email/phone, whether locked |
| **Passed one step, MFA pending**: pending login session | Status of the current task like "could not verify code," how to retry or pick a policy-allowed path | Treating them automatically as full owner able to view all factors or alter MFA; unnecessary sensitive info |
| **Authenticated at sufficient assurance for the action** | Enrolled methods, device status, and specific errors needed to manage the account | Raw seeds, private keys, recovery codes after initial issuance, other accounts' data |

**Entering the right password does not grant access to view all MFA settings.** Passwords can be compromised; a session passing only the first step remains **insufficient assurance**. When changing factors or viewing sensitive info, require reauthentication with a sufficiently strong, fresh method.

```mermaid
flowchart TD
    A["User submits request"] --> B{"How far verified?"}
    B -->|Unverified| C["Neutral message + next step"]
    B -->|MFA pending| D["Guide current challenge without leaking sensitive config"]
    B -->|Sufficient privilege and assurance| E["Details needed for account task"]
    C --> F["Recovery/support via official channel"]
    D --> G["Retry, resend, switch method, or recover"]
    E --> H["Manage factors and role-gated diagnostics"]
```

**Disclosure must be enforced on the backend**, not merely hidden in UI text. If an API returns the full phone number and JavaScript masks a few digits, the secret is already exposed to the client.

## 5. Preventing Account Enumeration

### 5.1. What Can an Error Reveal?

Compare two responses in a "Forgot access" flow:

```text
Registered email:   "A code has been sent to your account."
Unregistered email: "This email was not found."
```

A stranger can probe an email list to map who uses the service, fueling targeted phishing, credential stuffing, or user-focused attacks.

A more neutral message:

> "If this information matches an eligible account, we will send instructions through your registered channel. Check your contact channel or view support options."

This reply **does not confirm whether a code was sent to a specific account**. Internally, the workflow must still check eligibility, enforce rate limits, and send real notifications only when valid.

### 5.2. Text Is Not the Only Signal

| Signal channel | Example | Control |
|---|---|---|
| **Copy** | "Account exists," "MFA not enabled" | Neutral messages prior to verification |
| **HTTP status / API error code** | Existing account returns `200`, missing returns `404` | Normalize public behavior where appropriate; inspect APIs, not just UI |
| **Timing** | Existing account takes 800 ms to send email; missing returns instantly | Design processing and responses to avoid reliable timing differences |
| **Screen routing** | Accounts with MFA always route to SMS selection; others stop immediately | Do not reveal factor configuration prematurely |
| **Resend availability** | Only valid emails show a resend button | Maintain neutral UX and server-side abuse prevention |
| **Attempt limits or lockout alerts** | Only existing accounts return "Account locked" | Do not give strangers an account-state oracle |
| **Integration responses** | SDK or mobile API exposes `mfa_methods` unauthenticated | Enforce security policy across every client and protocol |

You do not need every path to have **mathematically identical response times**—hard to guarantee over real networks. The goal is preventing reliably exploitable differences, paired with **rate limiting, anti-abuse, and monitoring**.

### 5.3. Avoid Being So "Neutral" That Users Get Stuck

An "If an account exists…" notice should include practical steps:

- Check contact channels **the user already has access to**, never allowing strangers to supply a new destination.
- Check spam folders where relevant, wait the indicated interval, then request again.
- Allow going back, trying another **already-permitted** method, or starting official recovery.
- Provide an accessible support channel without forcing OTP or QR disclosure.

Usability **does not require leaking** whether an account exists.

## 6. Message Templates by MFA Scenario

These templates are **content suggestions**, not mandates that every system use identical strings. Adapt them to verification level and true challenge state; never claim a delivery succeeded before knowing the outcome.

| Scenario | User-facing guidance template | Avoid |
|---|---|---|
| OTP rejected | "Could not verify the code. Check it and try again, or choose another method if available." | "Your code is 123456," "Current HOTP counter is 8142" |
| Known expired code in valid pending request | "This code is no longer valid. Request a new code to continue." | Hinting a code for another account used to work |
| Already-used code | "This code cannot be used. Generate or request a new code and try again." | Revealing when or which session used the code to unverified callers |
| Resend OTP | "Request received. If eligible, new instructions will be sent to your registered channel." | Exposing full email or phone number |
| Too many attempts | "Unable to verify right now. Try again later or choose an appropriate support option." | Publishing exact block thresholds that aid automated guessing |
| Push not arriving | "No confirmation received yet. Check connectivity and notifications on a device you control; approve only requests you started." | "Just tap Approve on any prompt that appears" |
| Push denied or expired | "Authentication request did not complete. You can start again when ready." | Creating a session from a late approval |
| Passkey unavailable on this device | "No compatible passkey option found here. Try another registered device or method." | "You have never enrolled a passkey" when unauthorized |
| User cancels WebAuthn prompt | "You closed the verification step. Choose Try again to continue." | Misreporting as "fingerprint failed" or "device compromised" |
| Cannot reach auth service | "Unable to complete verification due to a connection issue. Try again when your connection is stable." | Showing internal hostnames, stack traces, or secret paths |
| Lost authenticator device | "Don't have your device? Use a registered backup method or start account recovery." | "Send your seed/QR image to support to unlock" |
| Recovery check failed | "We could not confirm your recovery request. Review the next support steps." | Revealing matching data or how to pass checks |

If the issue is an **actual service outage**, do not tell users to re-enter codes repeatedly as if they erred. When an infrastructure failure is detected, report a processing issue and safe next steps without leaking architecture details.

### Structure of a Good Message

A brief pattern usually has three parts:

```text
1. What the user needs to know: "Verification could not be completed."
2. Next action: "Try a new code or choose another registered method."
3. Support path: "If the problem persists, contact support with this reference code."
```

Never blame the user when the cause is unknown, and never declare an account hacked solely from a single failed attempt.

## 7. Messages Must Reflect Real OTP, Push, and Passkey Mechanics

### 7.1. OTP: Wrong Codes, Expiration, Resends, and Single-Use

TOTP uses a seed and time; HOTP uses a seed and counter; SMS/email codes are issued per request by the service. Because mechanisms differ, **never give advice for the wrong mechanism**:

- For **TOTP**, advise checking device date/time once known to be time-based; never ask users to read seeds or photograph QRs.
- For **HOTP**, pressing generate repeatedly can skew the counter; if resync is needed, use a controlled official flow rather than asking for two codes in support chat.
- For **SMS/email codes**, clarify codes have limited lifetimes and requesting a new one may invalidate the prior code per policy.
- For **all OTPs**, enforce attempt limits and replay protection at the verifier; polished copy never replaces security controls.

**An OTP can be phished in real time.** Interfaces and support staff should remind users: enter codes only into official interfaces you opened yourself; never read codes to callers, even those claiming to be security staff.

### 7.2. Push: Prevent Reflexive Approval Habits

A generic "Sign-in requested, Approve?" alert encourages **MFA fatigue**: attackers flood users with prompts until they approve just to silence them.

The UI should:

- Display the verified service or context when available to the system.
- Give users a **Deny / Not me** option alongside approval.
- Use number matching or another correlation mechanism when supported so users match against the request **they initiated themselves**.
- Never ask users to approve over a support call or because someone claims "this is a system test."
- Show expiration or cancellation clearly; late approvals must never revive old requests.

**Number matching helps reduce accidental approvals**, yet does not turn push into FIDO2-level phishing resistance.

### 7.3. WebAuthn/Passkeys: Do Not Guess Biometric Causes

A passkey request can fail because the user cancelled, no authenticator is available, no matching credential exists, the key was revoked, RP ID/origin mismatched, or backend verification failed.

The UI **should not blame every error on "wrong fingerprint."** In standard WebAuthn, the service receives no raw biometric templates; local user verification may use a PIN, biometric, or another authenticator mechanism.

Good message:

> "Could not complete using a passkey on this device. Try again or choose another registered method."

After sufficient authorization, apps can offer targeted tips like **connect your security key**, **unlock your device**, or **check another device holding your passkey**. However, browser diagnostics should not be treated as proof that a user owns no passkeys.

## 8. Accessibility Is a Security Requirement, Not Polish

An MFA flow unusable with screen readers, keyboards, or extra time pushes users to bypass security, share accounts, or ask others to read codes. **Alternatives must be sufficiently assured and practically usable.**

### 8.1. Error Messages and Assistive Technology

| Need | What the design should include |
|---|---|
| Keyboard use | Reach error fields, retry buttons, back links, and method switchers without a mouse |
| Screen reader use | Errors labeled, described, announced on appearance, and bound to relevant fields |
| Color differentiation | Errors include icons or clear text; **never rely on red alone** |
| Low vision | Readable under zoom without clipping buttons or instructions |
| Extra time needed | Warn before expiration where feasible; allow requesting fresh codes or continuing safely |
| Unable to use biometrics | Equivalent-assurance local verification such as PIN/passkey or compatible key |
| Difficulty using phones | Reviewed security key or backup methods; avoid forcing SMS everywhere |
| Multilingual users | Consistent terms, concise instructions, accurate translations of "code," "request," "device," "recovery" |

For example, when a code fails, announce the error via an **assistive-tech status region** and retain user input if doing so poses no design risk. Avoid losing focus or redirecting pages unexpectedly.

### 8.2. OTP Entry Step

- Allow **pasting codes** and platform one-time-code autofill where appropriate; blocking paste adds little real security.
- Label inputs clearly, e.g., "6-digit verification code"; avoid poorly implemented split digit boxes that confuse screen readers.
- Communicate time limits calmly; **do not read per-second countdown ticks aloud** to screen readers.
- When a code expires, offer a way to request a fresh code, go back, or switch methods instead of trapping users in a loop.
- Handle typos and slow networks gracefully; the server still enforces expiration, attempt limits, and replay protection.

Example content-level labels and messages:

```text
Input label: "Verification code"
Description: "Enter the code shown in your authenticator app."
Error:       "Could not verify the code. You can try again."
Actions:     "Try again" | "Choose another method" | "Need help?"
```

Never let example templates encourage users to paste real codes into support tickets.

### 8.3. Security and Time Limits Are Not Mutually Exclusive

TOTP and push prompts expire by protocol and policy. Accessibility **does not mean removing expiration checks or allowing unlimited guesses**. Improve usability by:

- Issuing a fresh challenge on expiration while preserving safe navigation state.
- Letting users start verification when ready instead of starting timers prematurely.
- Offering registered alternatives and protected recovery paths.
- Reducing manual typing via passkeys/FIDO2 where appropriate and user-accepted.

[W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) defines criteria for input errors, keyboard operation, timing, and accessible authentication; evaluate against **the applicable criteria and version**, rather than claiming WCAG compliance just for adding an `aria-live` attribute.

## 9. Support Desk: Helping Users Without Becoming an MFA Bypass

Error pages often end with **"Contact support."** That path must be engineered as securely as the rest of the authentication lifecycle. Attackers impersonate struggling users or support staff to extract secrets.

### 9.1. Things Support Staff Must Never Ask For

| Never ask users to send | Why |
|---|---|
| Full passwords or secret answers | Enables account takeover |
| Valid OTP codes | Can be relayed to complete an active login |
| Recovery codes | Can unlock unauthorized recovery or sign-in |
| TOTP/HOTP seeds or provisioning QR codes | Lets anyone generate future OTP codes |
| Session cookies, access/refresh tokens | Enables hijacking authenticated sessions |
| Passkey/FIDO2 private keys | Core cryptographic material that must stay private |
| Screenshots showing codes, QRs, or token URLs | Persisted in tickets, emails, and support tools |
| Push approvals "so support can test" | May approve an attacker-initiated sign-in |

Support staff may ask for **non-secret event reference IDs**, approximate timestamps, general method type, and sanitized error messages.

**If a legitimate resync or recovery flow requires entering a code, the user enters it only into the service's protected official flow**, never reading it aloud to support over phone or chat.

### 9.2. Runbook for "I Cannot Sign In" Requests

```mermaid
flowchart TD
    A["User reports login failure"] --> B["Intake via official support channel"]
    B --> C["Collect reference ID, time, error type; never ask for secrets"]
    C --> D{"General technical guidance only?"}
    D -->|Yes| E["Guide retry, connectivity, clock check, other methods"]
    D -->|No, account view/edit needed| F["Verify requester authority per policy"]
    F --> G{"Sufficient assurance for action?"}
    G -->|No| H["Do not leak config; route to recovery/escalated verification"]
    G -->|Yes| I["View/edit strictly in scope with approvals as needed"]
    I --> J["Notify via trusted channel, log audit, and review"]
    E --> J
```

A solid runbook:

1. **Secret-free intake:** ask for reference ID, error timestamp, symptom summary, and whatever device/method info the user chooses to share.
2. **Triage incident:** wrong/expired code, missing push, unavailable authenticator, network/service outage, lost device, or suspected attack.
3. **General troubleshooting first:** suggest non-security-altering steps like checking connectivity, restarting the challenge, or trying a backup authenticator.
4. **Before viewing details or modifying factors, verify authority** proportionally to risk; never rely solely on easily found personal data.
5. **If recovery is required**, use only an approved recovery workflow hardened against social engineering; independent approval or limited recovery permissions may apply.
6. **Never disable MFA** as a "temporary unlock" unless policy permits; if an exception exists, enforce scope, expiry, approver, auditing, and revocation.
7. **Notify changes** via an established channel, not solely the newly requested channel.
8. **Close tickets cleanly:** record outcome and events, avoid logging OTPs/tokens, and inspect related sessions or credentials if takeover is suspected.

### 9.3. Owner Verification Means More Than Asking a Birth Date

Details like full name, birth date, manager name, or email address may be public or leaked. Those questions **do not match the assurance of a registered authenticator**.

Measures can include a registered backup method, pre-established contact channels, organizational in-person checks, or multi-step approvals depending on risk. If an email account is suspected compromised, **never simply send a reset code to that same email and consider the issue solved**.

Authorized support staff should see **verification outcomes and permitted actions**, not necessarily every secret on the account.

## 10. Supporting Users Who Lost or Cannot Use MFA Factors

Users in this state feel urgent pressure—and urgency is exactly what attackers exploit.

| Situation | Safe guidance |
|---|---|
| Phone battery dead, no signal | Try security key/passkey or another registered method if available |
| Lost physical key or phone | Report loss and revoke uncontrolled factors; review device sessions |
| OTP app deleted | Never ask user for seed; use recovery and enroll a fresh seed once verified |
| Cannot use biometrics | Use local alternative verification if supported by authenticator/policy |
| User cannot use SMS | Offer an equivalent-assurance method without forcing phone-number reliance |
| No backup method left | Route to risk-tiered account recovery with authority verification |
| Request to turn off MFA for speed | Refuse by default; evaluate backup options or formally approved exceptions |

**Recovery and account protection are separate flows**, never granted simply because a caller's story sounds convincing. Upon issuing a new factor, evaluate revoking old factors, sending security alerts, and invalidating existing sessions.

## 11. Support Reference Codes and Technical Diagnostics

Users do not need stack traces for engineers to locate errors. Instead, applications can return a **public reference ID** linked to the server-side event.

Illustrative response:

```json
{
  "error": "verification_not_completed",
  "message": "Could not complete verification. Try again or choose another registered method.",
  "support_reference": "SUP-EXAMPLE-7K2P"
}
```

`SUP-EXAMPLE-7K2P` is an **illustrative string only**, not a secure generator. Real identifiers must be unpredictable or non-derivable for account, timestamp, or user identity; enforce lookup throttling and retention limits.

### Data Tiering

| Location | Should contain | Must never contain |
|---|---|---|
| **Public screen** | Neutral message, next actions, safe support reference | Account existence, full phone number, seed/OTP, stack trace |
| **Sufficiently authenticated screen** | Status of manageable factors, targeted tips, change history | Raw secrets, tokens, or other accounts' data |
| **Support ticket** | Reference ID, approximate time, error class, support actions, completed verification | Passwords, OTPs, recovery codes, session cookies, QR screenshots |
| **Protected security logs** | Event ID, request ID, policy decision, categorized factor, challenge state, sanitized internal cause | Raw tokens, seeds, recovery codes, or unnecessary PII |
| **Authorized incident investigation** | Scoped, time-bound data needed for investigation, access-audited | Bulk harvesting of secrets "just in case" |

### Example Minimized Event Log

```json
{
  "event_id": "EVT-EXAMPLE-1042",
  "support_reference": "SUP-EXAMPLE-7K2P",
  "event_type": "mfa_verification_failed",
  "method_family": "otp",
  "request_state": "expired",
  "decision": "deny",
  "account_reference": "opaque-internal-reference",
  "timestamp": "server-recorded-time",
  "raw_otp": "NOT_LOGGED",
  "session_token": "NOT_LOGGED"
}
```

The keys `raw_otp` and `session_token` exist here solely to **illustrate omitted fields**; in production systems, **omit both keys completely** rather than writing `"NOT_LOGGED"`. Logging `account_reference` requires access control, retention caps, and a defined processing purpose.

**A public event ID is not a key to read logs.** Support portals must enforce authorization checks on lookup endpoints so searching by ID never leaks account details.

### Public vs. Internal Error Codes

Pattern:

```text
Public category:  verification_not_completed
Internal cause:    otp_replay_detected
Support reference: random non-secret correlation identifier
```

The user can be told "Please use a new code" when appropriate; protected backend logs store the deeper cause for investigation. **Never return raw `internal cause` strings to arbitrary clients**, especially in unverified flows.

## 12. Risks That Commonly Occur Outside the UI

Masking text on screen does not suffice if details leak elsewhere:

- **APIs returning more data than UI displays:** response contains the full phone number while the UI masks characters with `*`.
- **Auto-capturing analytics:** recording OTPs, recovery emails, URLs with codes, or overly detailed device attributes.
- **Browser or mobile SDK crash logs:** capturing request bodies, Authorization headers, cookies, or token URLs.
- **Support screenshots and screen recordings:** capturing provisioning QR codes, recovery codes, or other people's account names.
- **Factor-change notification emails:** sent to a suspected compromised channel or embedding raw secrets.
- **Third-party chatbots/helpdesks:** storing OTPs pasted by users without deletion workflows or access restrictions.
- **HTTP status or timing:** confirming account existence to automated scripts despite neutral UI copy.

Audit the **full data lifecycle** across clients, APIs, logs, observability tools, tickets, and backups/retention. Apply masking, redaction, role-based access, collection minimization, and leak testing with synthetic data.

## 13. Suspected Phishing or Fake Support

When a user reports "Someone called telling me to read my OTP code," it is no longer just a UX problem.

### User Guidance

1. **Never share OTP codes, recovery codes, passwords, QR codes, or seeds** with anyone asking for them.
2. **Never approve push prompts** unless you initiated the login yourself.
3. Open the official app/website directly from trusted bookmarks—never follow unfamiliar links sent in support messages.
4. Report suspicious requests via official support channels, sharing **non-secret reference IDs** if available.
5. If a code was already disclosed or an unknown prompt approved, report immediately so the service can review sign-ins, sessions, factors, and recovery channels.

### Support and Security Team Response

- Distinguish **exposure of one OTP code** from **exposure of an OTP seed**: a seed may need revocation and re-issuance.
- Check recent sessions, unusual locations/devices, factor changes, recovery updates, and API keys as appropriate.
- Revoke sessions/credentials or temporarily lock based on evidence and risk; never assume every MFA failure is an attack.
- Investigate the incident source and notify affected users per procedure.
- Preserve minimized evidence; avoid asking users to resend the compromised code.

Do not train users to "read codes only to real support staff." Safer guidance is: **support staff will never ask for login codes over phone or chat**.

## 14. Sample Policy for Error Messages and Support

Illustrative policy intent—**not production-ready configuration to paste directly**:

```yaml
# Vendor-neutral example; requires dedicated implementation and verification
mfa_error_and_support_policy:
  public_flows:
    avoid_account_enumeration: true
    avoid_disclosing_registered_factors: true
    offer_safe_next_steps: true
    rate_limit_and_monitor_abuse: true

  mfa_pending_flows:
    bind_feedback_to_current_request: true
    explain_retry_resend_or_fallback: true
    never_expose_otp_seed_or_counter: true

  authenticated_flows:
    show_details_only_with_sufficient_assurance: true
    protect_factor_management_with_reauthentication: true

  accessibility:
    keyboard_operable: true
    screen_reader_announcements: true
    no_color_only_errors: true
    reasonable_timeout_and_alternatives: true
    allow_safe_otp_paste: true

  support:
    never_request_password_otp_seed_qr_or_recovery_code: true
    verify_identity_before_sensitive_changes: true
    least_privilege_and_approval: true
    reference_id_without_sensitive_data: true

  telemetry:
    redact_secrets_from_logs_and_tickets: true
    restrict_access_and_retention: true
    test_api_and_timing_leaks: true
```

Policy documents must be backed by **verifier/API enforcement, helpdesk procedures, UI implementation, and testing**, not merely a paper checklist.

## 15. UX, Security, and Accessibility Test Matrix

Use test accounts and authorized environments; **never probe real users' accounts** and never ask users for live secrets during testing.

| Scenario | Expected result |
|---|---|
| Password reset with existing vs. non-existent email | Account existence not leaked via text, API, routing, or exploitable timing |
| Resend request for non-existent account | Neutral notice shown; backend neither sends spurious mail nor allows abuse |
| Multiple wrong OTP guesses | Attempt limits and clear message enforced without leaking threshold config |
| Expired OTP | Guidance to request a new code; backend rejects expired code |
| Replayed or concurrent identical OTP | Replay blocked and state consumed atomically |
| Push denied or late | No session opened; UI gives safe next steps |
| Push not initiated by user | Deny/report option available; no pressure to Approve |
| Cancelled passkey | Clear error without falsely blaming fingerprint failure |
| No suitable authenticator available | Permitted alternative or official recovery path presented |
| Unauthenticated call to list MFA methods | Does not return phone numbers, recovery emails, or factor types |
| Valid password, incomplete MFA | Cannot manage or remove factors beyond verified scope |
| Keyboard-only or screen reader device | Errors read cleanly, logical focus movement, alternative selection works |
| User pastes OTP code | Works smoothly without obstructive multi-box barriers |
| Timeout for users needing more time | Can start a fresh challenge; expiration enforcement remains intact |
| Helpdesk asked for OTP/recovery code | Procedures and training block agents from requesting secrets |
| Caller requests MFA removal with public personal info | Factor unchanged without proper verification |
| MFA error logs or support tickets | Contain no OTPs, seeds, QR codes, cookies, or session/access tokens |
| Guessed or unauthorized reference ID lookup | Log/user details denied without proper role access |
| Backend failure producing stack trace/hostname | Public response leaks no infrastructure info |
| Language switch and UI zoom | Messages stay intelligible and support controls remain visible |

**Message testing must inspect actual backend behavior.** Screenshot reviews alone cannot catch an API leaking full phone numbers or a verifier missing attempt limits.

## 16. Three Real-World Scenarios

### Scenario A — Recovery Email and Account Enumeration Risk

An app returns:

```text
Email A: "Recovery link sent."
Email B: "Email does not exist."
```

A stranger can use this difference to enumerate registered emails. Beyond changing the copy, engineering must inspect **HTTP status codes, latency, APIs, rate limits, and actual email dispatch**.

**Better design:** identical neutral intake message for public requests; send instructions only when account and eligibility pass; provide official support paths without confirming account status.

### Scenario B — Helpdesk Asks User to Photograph TOTP QR Code

A user switches phones and cannot log in. An agent asks for a photo of the enrollment QR code to "inspect it." Because the QR can hold a **long-term seed**, the image could generate future OTPs.

**Right approach:** never ask for QR images. Guide the user to a backup method; if all methods are lost, run protected recovery, **enroll a new seed**, and revoke the old binding appropriately. Tickets log only the support event and outcome—no seeds.

### Scenario C — Screen Reader Misses Visual Error

A blind user enters a TOTP code. The system turns the input border red without announcing an error to the screen reader; unsure what happened, the user retries until locked out.

**Right approach:** display a text error bound to the OTP field and announced via appropriate accessibility primitives; support keyboard use, code pasting, and switching methods. Verifier attempt limits remain active—improving accessibility never means removing defenses.

## 17. Scenario Questions

**Q1 — Forgotten account notice.** A public screen states "No account linked to this phone number." What leaked?

**Suggested answer:** The phone number's registration status. Return a neutral notice, verify API/HTTP status/timing, and apply anti-abuse limits.

**Q2 — Masked number notice.** Before verifying identity, a system shows "Code will be sent to +84 9\*\* \*\*\* 72." Does partial masking guarantee safety?

**Suggested answer:** No. A masked number can still leak that the account uses SMS and partial contact digits; check whether the viewer is authorized to see it yet.

**Q3 — OTP not arriving.** Users spam resend. How should UX respond without increasing abuse risk?

**Suggested answer:** Show helpful status and when another request is allowed per policy; throttle resends/attempts, manage prior code validity, and hide secret configuration.

**Q4 — Suspicious push.** A user gets a push without signing in. What should the UI advise?

**Suggested answer:** Deny, never approve to "stop prompts," report through official channels, and inspect account activity if needed.

**Q5 — Passkey error.** A page reports "Wrong fingerprint" even though the user simply clicked Cancel on the WebAuthn prompt. Why is this wrong?

**Suggested answer:** The service lacks proof to blame biometrics; state that verification did not complete and allow retrying.

**Q6 — Support screenshot.** A support ticket contains an OTP, QR code, and session cookie sent by a user. What needs to happen?

**Suggested answer:** Restrict/purge copies per security procedure, assess exposed secrets and revoke/rotate as needed; fix intake, redaction, and helpdesk training.

**Q7 — Reference ID.** An unauthenticated person enters someone else's support reference ID and views their contact phone number. Where is the bug?

**Suggested answer:** Missing authorization check on ticket/log lookup. Reference IDs correlate events; they never prove account ownership.

**Q8 — Screen reading.** An error displays only a red background and icon with no text. Which control is missing?

**Suggested answer:** The error is not conveyed via text or assistive technology; provide proper labels, descriptions, and announcements rather than color alone.

**Q9 — Helpdesk recovery.** A caller knows an employee's birth date and email and asks to delete FIDO2 immediately. Is that enough proof?

**Suggested answer:** No. Easily discoverable info cannot substitute for recovery ownership verification; use independent workflows, assurance levels, and risk-based approvals.

**Q10 — Already-used OTP.** The backend exposes the timestamp and IP address of the session that used an OTP to an unverified caller. Is this appropriate?

**Suggested answer:** No. Advise "this code cannot be used, get a new one" without leaking session/account metadata.

**Q11 — Technical failure.** A service returns a stack trace on OTP verification timeout, while the UI says "wrong code." What needs fixing?

**Suggested answer:** Separate infrastructure failures from input errors; public responses hide stack traces, technical logs stay in role-restricted channels, and a reference ID is provided.

**Q12 — Short code lifetime.** A screen reader user repeatedly times out before completing verification. Should code expiration be permanently removed?

**Suggested answer:** No. Improve when the challenge starts, easy restart flows, code entry/pasting, and compliant alternative methods while preserving expiration and replay checks.

## 18. Design and Operations Checklist

| Item | Verification question |
|---|---|
| **Viewer state** | Does the system distinguish public, MFA-pending, and sufficiently authenticated states? |
| **Anti-enumeration** | Are text, APIs, status codes, timing, and resend flows free of account-existence leaks? |
| **Helpful messages** | Does every error give a safe next step instead of raw 401/500 codes? |
| **OTP** | Does guidance cover retry/expiry/resend without leaking seeds, codes, or counters? |
| **Push** | Does the UI explain how to deny, spot unexpected prompts, and avoid MFA fatigue? |
| **Passkeys** | Does copy avoid falsely blaming biometrics and offer alternative auth methods? |
| **Accessibility** | Are keyboard, screen readers, error labels, contrast, zoom, and timing properly handled? |
| **Support workflow** | Does helpdesk refrain from requesting passwords, OTPs, recovery codes, seeds, QRs, and tokens? |
| **Recovery verification** | Does changing/removing MFA require risk-appropriate proof beyond public personal data? |
| **Reference IDs** | Are IDs non-identifying and are ticket/log lookups access-controlled? |
| **Logs and tickets** | Are secrets redacted and collection, access, and retention bounded? |
| **Contact channels** | Is there a trustworthy support path that never forces secret sharing in chat? |
| **Factor management** | Is reauthentication required before sensitive changes, with session/credential revocation as needed? |
| **Testing** | Are errors and side channels tested across web/mobile/API, assistive tech, and helpdesk processes? |

## 19. Key Takeaways

1. **MFA messages must guide the next step without leaking data beyond the viewer's privilege.**
2. **Preventing account enumeration goes beyond wording**: check APIs, statuses, timing, screen transitions, resends, and abuse limits.
3. **A user pending MFA is not yet authorized to inspect full security settings** of the account.
4. **Never ask users for OTPs, seeds, QR codes, recovery codes, passwords, or session tokens** via helpdesk.
5. **Errors must reflect reality:** wrong/expired codes, cancelled pushes, unavailable passkeys, and infrastructure errors should be distinguished internally with safe public copy.
6. **Accessibility is part of authentication security:** readable announcements, keyboard operation, OTP pasting, and compliant alternatives stop users from working around security.
7. **Reference IDs only locate events**; they never prove identity or authorize reading logs.
8. **Backend/verifier, UI, logs, and helpdesk must share the same trust boundaries.** Masking a phone number in UI does nothing if the API returns the full string.
9. **When support leads to MFA changes or recovery, verify ownership strongly, send alerts, and handle related sessions/credentials.**

### References

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, anti-enumeration, reauthentication, and login controls.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): neutral responses, recovery, and abuse limits.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA UX, fallbacks, recovery, and attack paths.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): separating public messages from technical diagnostics.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): what to log/omit and security event controls.
- [W3C Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): error announcements, timing, keyboard access, and accessible authentication.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication assurance levels, authenticators, attempt limits, and recovery.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key authentication flows and client/RP context.

The example phrasing in this lesson must be adapted to your **specific authentication flow, authorized data scope, accessibility requirements, and system risk level**. The ultimate objective is that legitimate users know **how to proceed safely**, while unauthorized parties cannot turn error screens or support calls into reconnaissance tools or MFA bypasses.
