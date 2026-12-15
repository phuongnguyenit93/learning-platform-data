# Safe Error Responses Without Account Enumeration or Internal Cause Leakage

## 1. An Error Message Can Reveal More Than Intended

Suppose someone tries logging into a service with another person's email address. They see two distinct messages:

- "Account does not exist" if the email is unregistered.
- "Wrong password" if the email exists.

Simply by sending multiple requests, that person can **compile a list of valid accounts** without knowing any password. Then they focus phishing, credential stuffing, or takeover attempts on those confirmed accounts. This is **account enumeration**.

In Multi-Factor Authentication (MFA) systems, leaked details can also include:

- Whether someone has MFA enabled.
- Whether the account uses **SMS, email, TOTP, push, FIDO2 keys**, or another method.
- Recovery phone/email, devices, or recent locations.
- Whether an authenticator was revoked, expired, or temporarily locked.
- Which identity provider, OTP sender, or internal service is currently failing.

These details help attackers while being **unnecessary** for legitimate users to complete their task.

This lesson belongs to the **Secure Authentication Flow Design** chapter of general MFA security knowledge, independent of programming language or specific vendor.

**After this lesson, you will be able to:**

1. Recognize identity and auth-state leaks across text content, HTTP codes, timing, redirects, and side channels.
2. Design error messages **helpful enough for users without confirming sensitive info to unauthenticated callers**.
3. Distinguish business errors, authentication failures, anti-abuse limits, and system outages.
4. Safely handle login, OTP/MFA, password reset, account recovery, and SSO flows.
5. Log events, return reference IDs, and support investigations without leaking secrets or internal architecture.
6. Build a test matrix countering account enumeration and common side channels.

> **Principle:** parties who have not proven identity control must not be given details about **whether an account exists, account status, registered authenticators, or which internal verification check failed**.

## 2. Defining What Information May Be Revealed at Each Stage

Not every error message has to look identical. Weigh **how far the requester has been verified** and whether the info is truly needed for the current task.

| Stage | What Does the System Know? | Appropriate Information Level |
| --- | --- | --- |
| **Unauthenticated** | Only a caller-claimed username/email. | Generic response covering nonexistent identifier, wrong secret, or ineligible auth state. |
| **Passed first factor, awaiting MFA** | One valid proof exists yet **authentication is incomplete**. | Display instructions matching the just-issued challenge; avoid exposing full factor lists, contact info, or internal causes. |
| **Authenticated per policy** | User holds a session meeting the action's assurance level. | May provide specific guidance, e.g., managing factors or why a modification is disallowed. |
| **Sensitive operation** | May require reauthentication/step-up. | Reveal sensitive details only after meeting assurance and authorization checks for that action. |
| **Support/operations staff** | Separate role with approved lookup privileges. | Access details via audited internal tools, never through public login screens. |

**Passing a password does not mean full login.** An incomplete MFA step may still be driven by an attacker holding a leaked password. Therefore avoid exposing the entire authenticator list or recovery details just because the password matched.

### 2.1. Three Response Layers to Separate

- **Presentation layer:** clear messages that do not confirm sensitive data.
- **Protocol/API layer:** status codes and response structure supporting proper client behavior without creating account-state side channels.
- **Internal diagnostics layer:** detailed error codes, traces, audit events, access controls, and proper retention.

For example, the system can log `AUTH_ACCOUNT_NOT_FOUND` or `AUTH_PASSWORD_MISMATCH` internally while mapping both to the same public message: **"Unable to verify your login credentials. Please check and try again."**

Crucially, **all externally observable signals** must be evaluated, not merely the displayed text string.

## 3. Error Categories to Distinguish in Design

A system typically has at least these error groups:

| Group | Internal Cause Examples | Principled Public Response |
| --- | --- | --- |
| **Unverified credentials** | Account missing, wrong password, account ineligible to authenticate. | Generic message without confirming whether email exists. |
| **MFA challenge failed** | Wrong OTP, expired, already used, canceled challenge, or wrong session. | "Unable to verify this code or request. Please follow instructions and try again." |
| **Insufficient proof or level** | Missing mandatory factor, step-up needed, session below policy. | "Additional verification required to continue" if context permits; never list secret factors. |
| **Unauthorized action** | Authenticated account lacks permission for task. | Deny permission without explaining sensitive internal data. |
| **Anti-abuse limit** | Too many attempts, frequent resends, high risk signals. | Policy-aligned retry guidance without revealing details that aid tuning around locks. |
| **Dependency outage** | Identity service, SMS, email, push, or state store failing. | "Temporarily unable to complete verification. Please try again or use a permitted backup method." |
| **Unexpected operational error** | Timeout, misconfiguration, exception. | Generic message with reference ID; never return stack traces, hostnames, or secrets. |

**Identical public messages** do not mean **identical internal handling**. The system must still detect targeted accounts, log expired OTP events, block replay, support recovery, and investigate outages.

Conversely, **never disguise every technical outage as "wrong password."** When the entire MFA service goes down, showing "wrong password" pushes users into needless password resets and floods support. Global outage notices that reveal nothing about any specific account are safer and far more helpful.

## 4. Where Does Account Enumeration Occur?

An application may get the login screen right yet still leak account existence on secondary screens.

| Entry Point | Common Leak Pattern | Defensive Direction |
| --- | --- | --- |
| **Login** | "Email does not exist" vs. "Wrong password." | Equivalent responses for failures that do not verify identity. |
| **Forgot password** | "We sent an email" only when account exists; "User not found" otherwise. | Generic message that **instructions will be sent if the account is valid**. |
| **Account registration** | "Email already in use" in apps that need not expose member lists. | Context-fit messaging and confirmation flows guarding against bulk probing. |
| **OTP resend/MFA recovery** | Button or API returns success only when a registered phone/device exists. | Challenge-state flows and non-disclosing responses for under-verified callers. |
| **Account activation or lock** | "This account is locked" appears only if username exists. | Generic response until sufficiently trusted; specific notices over proper channels. |
| **Organization invite** | "Employee has no account yet" or distinct redirect behavior. | Check inviter permissions, curb membership probing. |
| **SSO/discovery page** | Redirects to a different IdP based on internal email. | Assess what info is public, apply rate limits and discovery policies. |
| **API/mobile app** | Distinct JSON `errorCode`, HTTP status, or `accountExists` field. | Check machine-readable responses and UI alike, not web UI alone. |
| **Support tools/chatbots** | Replies "no record found" to unverified callers. | Look up/disclose only after appropriate authentication and authorization checks. |

### 4.1. Not Every Account Existence Is an Absolute Secret

In a social network with public profiles, users may search member names. That **does not mean** the login screen should reveal wrong passwords, MFA methods, or lock status.

In HR, healthcare, finance, or enterprise administration, the mere fact that an address has an account can itself be sensitive. Policy must reflect **threat model, privacy, and service purpose**, rather than applying identical wording to every product.

## 5. Comparing Unsafe vs. Safer Responses

| Situation | Leaky Response | Public Response to Consider |
| --- | --- | --- |
| Login failed | "This account does not exist." | "Unable to verify login credentials. Please check and try again." |
| Wrong password | "Incorrect password for registered account." | Use the **exact same** message as for missing accounts. |
| Account disabled pre-auth | "This employee has left the company." | Non-confirming response; route support through controlled channels. |
| Forgot password request | "Email not found in system." | "If a matching account exists, we will send instructions via the registered channel." |
| Unverified MFA recovery request | "You have key A and phone 09…". | "Complete verification to continue the recovery process." |
| Rejected OTP code | "Code right yet already used from another IP at 10:30." | "Unable to verify this code. Please use a valid code for the current request." |
| Push notification failed | "Push provider X returned error for device token Y of Z." | "Currently unable to complete verification. Please follow instructions and retry." |
| Server error | "SQLException at auth-db-02, table credential…" | "Temporarily unable to process request. Reference ID: …" |

**Safe messaging does not mean lying.** "If a matching account exists…" is conditional phrasing; never claim "email sent successfully" when no message was actually dispatched.

### 5.1. Watch Out for Multi-Language Messaging

The same security state must stay consistent across languages and clients. If the Vietnamese UI says "Cannot verify," while the English UI or mobile app says "User not found," testers can still enumerate accounts through the overlooked client.

Manage messages via **stable public response codes**, localized translations, and automated tests. Never pipe raw `exception.message` or database errors straight into display text.

## 6. Identical Wording Can Still Leak via HTTP and Response Structure

Suppose two login requests both display "Invalid credentials," yet:

- Account missing → HTTP `404`.
- Wrong password → HTTP `401`.
- Account locked → HTTP `403` with `lockReason` field.

Attackers can call the API directly, ignoring the UI. Account enumeration still succeeds via **HTTP status or payload**.

### 6.1. There Is No Single Mandatory HTTP Status for All Failures

Typically:

- `401 Unauthorized` relates to unmet authentication requirements in protocol context.
- `403 Forbidden` applies when access is disallowed, potentially even when authenticated.
- `429 Too Many Requests` reflects rate limiting where appropriate.
- `5xx` reflects service/dependency outages, depending on error handling.

Follow protocol/application semantics properly, yet **within the same sensitive failure class**, evaluate and minimize observable differences. Never force every endpoint to return `200 OK` on errors, as that breaks clients, caching/monitoring, and retry logic.

**Example:** "missing account" and "wrong password" can share the same auth-rejection response on the login endpoint. Conversely, an **authenticated** user lacking permission to open a resource may receive `403`, provided the response leaks no resource secrets.

### 6.2. Fields and Signals to Audit

- `status` and machine-readable codes like `USER_UNKNOWN`, `PASSWORD_WRONG`.
- JSON property names: `accountExists`, `mfaMethods`, `phoneNumber`, `disabledReason`.
- Headers: `Location`, `WWW-Authenticate`, retry headers, cache headers, and framework-generated headers.
- Cookies created or cleared differently based on account status.
- Response size, templates, assets, images, or unique links.
- Redirects or URLs encoding account status parameters.
- Differences across web, mobile APIs, SSO protocols, and legacy endpoints.

For tokens/sessions, avoid returning internal details helping attackers spot which sessions were revoked, which accounts are flagged, or which methods might bypass MFA.

## 7. Response Timing Is a Side Channel

An endpoint can return identical status and text yet **take different amounts of time**:

- Account missing: lookup returns error immediately.
- Account exists: runs expensive password hash verification, calls risk engine, then returns error.

If the gap stays consistent across repeated measurements, attackers can distinguish the two branches.

### 7.1. Reasonable Timing-Leak Mitigation

When designing password verification:

1. Avoid **early exits** creating stark timing gaps between missing accounts and wrong passwords.
2. Use secure password verification and, where appropriate, **dummy password hash verification** with matching cost parameters for missing accounts.
3. Use **constant-time secret comparison** where appropriate; never compare character-by-character stopping at the first mismatch.
4. Keep failure branches roughly comparable in computational cost where feasible.
5. Rate-limit and monitor repeated requests to reduce measurement precision.
6. Test latency distributions across many samples rather than concluding from a single request.

**Nothing guarantees identical execution times** across distributed networks. Caches, networking, OS scheduling, and concurrency add noise. The goal is reducing exploitable signal; never rely on "adding random delay" as a sole fix. Random delays do not fix a **hash-skipping branch**, and can raise load or enable DoS.

### 7.2. Do Not Create New Side Channels While Equalizing Timing

Dummy hashes or padded lookups must **not leak other artifacts**, such as response size, OTP provider call counts, log behavior, or unbounded resource consumption.

Do not send real SMS, email, or push messages to fake addresses solely to "match latency." That creates other leaks, incurs costs, and turns into a spam vector. Uniform external responses can pair with internal **policy-governed queues/dispatchers**.

## 8. MFA Errors: Know Internally, Share Appropriately

MFA responses are trickier than initial login because multiple causes produce the same rejection:

| Internal Cause | Risk If Exposed Directly | Response Guidance |
| --- | --- | --- |
| Wrong OTP | Helps attackers distinguish near-guesses or valid methods. | "Unable to verify this code." |
| Expired OTP | Helps pinpoint exact timing windows and improve guessing. | "Unable to verify this code. Request a new code if needed." |
| Already-used OTP | Can reveal user or third-party activity on the account. | Reject replay; never disclose specific usage history. |
| Revoked credential | Exposes account/defense status. | Guide to permitted methods or appropriate support, based on auth level reached. |
| Challenge belongs to another session | Aids probing session structure. | Generic response, log session-binding violation. |
| Push device offline | Reveals device, vendor, and address info. | "Unable to complete verification right now"; offer safe backup options if available. |
| Policy requires stronger factor | Reveals privilege tier and registered methods. | If already authorized to view action, request **stronger authentication** without unnecessary details. |
| Too many attempts | Reveals exact limiter thresholds. | Policy cooldown notice and safe next steps. |

### 8.1. Never Send Factor Details Before Sufficient Authority

For example, after a stranger enters an email, an API must not return:

```json
{
  "accountExists": true,
  "mfaEnabled": true,
  "factors": ["totp", "sms", "security_key"],
  "phone": "+84...1234",
  "lastLoginCity": "..."
}
```

These fields are **examples of responses to avoid**, not recommended API patterns. They reveal account existence, enrolled factors, targeting channels, and history.

Only after passing **appropriate authentication/authorization conditions** may the UI display needed account-management info, such as registered keys. Even when authenticated, mask contact targets and never return seeds, recovery codes, or private keys in responses.

### 8.2. "Wrong Code" and "Disconnected" Have Different Remediations

You can use **the same non-disclosing denial message** across similar OTP failures, yet during a broad verification outage display helpful guidance: "Temporarily unable to complete verification; try again or use an authorized backup method."

Crucially, regardless of displayed wording, the verifier **must never accept MFA without valid proof**, even if the SMS/push provider or state store fails.

## 9. Forgot Password and Recovery: Generic Reply, Real Internal Handling

The **"Forgot password"** flow is a prime account-enumeration test point. If an unauthenticated caller enters an email and gets "Email has no account," the system becomes a membership lookup tool.

A useful public message:

> "If the details you entered match a valid account, we will send instructions through the registered channel. Check your inbox and try again later if needed."

This neither confirms account existence nor promises a message was **actually sent** for every input.

### 9.1. Principled Safe Processing Flow

```mermaid
sequenceDiagram
    participant U as Requester
    participant W as Website / API
    participant A as Identity Service
    participant N as Notification System
    U->>W: Enter recovery address
    W->>A: Request recovery with rate limiting
    A->>A: Check internal status and send eligibility
    alt Valid and eligible account
        A->>N: Generate/send time-limited instructions to registered channel
    else Ineligible or missing account
        A->>A: Reveal no outcome via public response
    end
    A-->>W: Non-enumerating public result
    W-->>U: If applicable, instructions will be sent
```

**Never skip internal controls just because the public message is generic:** rate limiting, anti-spam, recovery token protection, expiration, channel checks, and event logging must all run.

### 9.2. Traps to Check

- **Send counts:** existing account returns "Try again in 60 seconds," missing account returns immediately "Request received" → distinguishable.
- **Latency:** long synchronous work runs only when account exists → timing leak.
- **Redirects:** existing account goes to `/check-email`, missing account stays on `/forgot-password`.
- **Recipient details:** only existing account displays "Sent to `a***@example.com`."
- **Outbound email:** someone controlling an email address may receive valid messages. That grants no right to probe other accounts; protect email content, curb abuse, and clarify purpose.
- **Compromised email:** email recovery may sit below the assurance level protecting resources; never let email automatically strip all MFA factors off privileged accounts.

**For account registration**, duplicate-email UX may still be needed. Where account existence is private, consider neutral wording, protected email ownership verification, and anti-bulk-probing rules. Never apply identical rules to a public forum and a healthcare system without reviewing business needs.

### 9.3. MFA Changes Are Separate, Not Just an Email Link Page

A recovery code or link **does not automatically** prove phishing resistance or meet the account's target assurance level. When all factors are lost, run a commensurately protected **account recovery** workflow; only after conditions pass should new authenticators be bound and old ones revoked.

Recovery errors must not leak "this account has three FIDO2 keys, one TOTP app, and phone number X" to unverified callers. Once sufficiently verified, the system can show specific guidance.

## 10. Rate Limiting and Anti-Abuse Can Also Leak Account Status

**Rate limiting, anti-brute-force, and OTP send controls** are mandatory for security design, yet if applied inconsistently they can accidentally become an account-enumeration oracle.

Example:

- Existing account: after three wrong guesses, returns `429` and "Account locked."
- Missing account: hundreds of requests keep returning the generic error.

Attackers measure the difference without knowing any password.

### 10.1. Control Principles

1. Rate-limit **across multiple dimensions**: account/identifier, IP, device, session, API route, and other risk signals.
2. Avoid a single limiter branching directly on "account exists or not" in ways easily observed externally.
3. Never expose **exact remaining attempts, internal counters, unlock rules, or security tiers** unless necessary.
4. Apply cooldowns, backoff, or supplemental challenges by risk level; ensure OTP resends cannot bypass limits.
5. Distinguish anti-abuse from **permanent account locks**, since attackers may deliberately trigger DoS against legitimate users.
6. Provide controlled support/recovery paths for falsely throttled users without leaking identity info to unauthenticated callers.

When returning `429` and `Retry-After`, test whether **their triggers and values** form a reliable signal of account existence. Returning `429` when genuinely throttled is sound; the bug is **correlating differences directly to account existence**.

### 10.2. Never Rely on CAPTCHA Alone

CAPTCHA or extra challenges slow automation yet cannot fix a "User not found" message or differing HTTP codes. They can also burden users with disabilities.

Treat CAPTCHA, bot detection, rate limits, generic responses, and timing checks as **complementary defense layers**, not replacements for one another.

## 11. Handling System Outages Without Leaking Internal Details

Applications can fail at many layers:

- Identity database connection fails.
- SMS/push provider rejects requests.
- Cryptographic key service, verifier, or challenge store becomes unavailable.
- IdP/SSO enters maintenance.
- Certificate, CA, or revocation-checking config breaks.

Public messages should state **what the user can do**, never describe internal architecture. Examples:

- "Temporarily unable to process verification. Please try again later."
- "Unable to complete this verification step right now. If you have a registered backup method, select an eligible option."
- "Cannot continue right now. Please contact support with reference code."

Never display:

- Stack traces, source/directory paths, database names, or queries.
- Hostnames, internal IPs, library versions, or failing vendor names unless intentionally disclosed.
- Secret risk policy/rule names, account factor lists, exact lock/unlock state.
- Seeds, OTPs, private keys, tokens, cookies, or sensitive identifiers.
- Raw SDK exceptions or provider error JSON.

### 11.1. What to Do When MFA Is Unavailable?

**Never treat "provider timed out" as "user passed MFA."** The system must hold its authentication floor: never grant privileged sessions simply because an OTP failed to send or lock status could not be fetched.

Options include:

- Ask the user to retry later.
- Offer a **registered backup authenticator** satisfying the same policy.
- Permit tasks at a **lower privilege tier** when existing proof suffices for that tier, never labeling it strong MFA.
- Route to controlled account recovery if all methods are unavailable.
- Trigger operational incident runbooks for broad outages.

A **system-wide** outage can be communicated publicly at an appropriate level (e.g., service status page) without disclosing whether a **specific account** exists or is locked.

### 11.2. Safe Reference Codes

A helpful support reference code:

- Is generated **randomly or unpredictably**, containing no username, phone number, secret timestamp, or infra ID.
- Maps to **internal logs** under proper access control.
- Grants no account access, password reset, or auth bypass.
- Has bounded retention, anti-abuse guards, and proportionate internal detail.

Example message: "Unable to complete request. Please try again later. Support code: `R7Q9-N2K4`." That code is only an **illustrative example**, not an auth secret or token.

## 12. Separating Internal Error Codes, Public Error Classes, and User Guidance

A practical pattern defines an **error mapping table**.

| Internal Reason (Privileged Logs Only) | Public Error Class | User-Facing Content | System Action |
| --- | --- | --- | --- |
| `ACCOUNT_NOT_FOUND` | `AUTH_NOT_VERIFIED` | Unable to verify login. | Log failed attempt; enforce appropriate limits. |
| `PASSWORD_MISMATCH` | `AUTH_NOT_VERIFIED` | **Same message** as above. | Record failure, return no details. |
| `ACCOUNT_DISABLED` pre-auth | `AUTH_NOT_VERIFIED` | Generic response per policy. | Grant no session, handle account lifecycle. |
| `OTP_MISMATCH` | `CHALLENGE_NOT_VERIFIED` | Unable to verify code. | Limit attempts, check challenge. |
| `OTP_EXPIRED` | `CHALLENGE_NOT_VERIFIED` | Same message, prompt requesting new code. | Reject stale code. |
| `OTP_REPLAY` | `CHALLENGE_NOT_VERIFIED` | Same message, never reveal who used it. | Block reuse and alert as appropriate. |
| `AUTHENTICATOR_REVOKED` | `CHALLENGE_NOT_VERIFIED` or authenticated support flow | Unable to complete verification. | Reject old credential, disallow unverified re-enrollment. |
| `RATE_LIMIT` | `RETRY_LATER` | Requests temporarily limited. | Enforce cooldown per policy. |
| `MFA_PROVIDER_TIMEOUT` | `TEMPORARILY_UNAVAILABLE` | Verification temporarily unavailable. | Fail closed; try permitted backup method. |
| `UNEXPECTED_EXCEPTION` | `TEMPORARILY_UNAVAILABLE` | Temporary error, with reference code. | Alert, log with secrets masked, issue no session. |

**Illustrative table, not a mandate that every system use these exact code strings.** What matters is that a single public error class conceals sensitive distinctions while internal diagnostics stay clear for operations.

### 12.1. Language-Agnostic Decision Logic

```text
On receiving login request:
  validate request format and anti-abuse limits
  execute verification through proper workflow

  if identity not verified:
      write detailed reason to access-controlled security log
      return AUTH_NOT_VERIFIED class with generic message
      return no account status, factors, or internal metadata

  if MFA required:
      create only challenge matching identity and context
      never issue full session while challenge unverified

On verifying MFA:
  check challenge, authenticator, expiry, replay, and policy
  if unmet:
      log internal reason under access control
      return CHALLENGE_NOT_VERIFIED or TEMPORARILY_UNAVAILABLE
      never disclose seed, expected OTP, or detailed cause

On unexpected error:
  never default to authentication success
  generate non-sensitive reference code
  log and alert via operational channel
  return safe message with next steps
```

Details like HTTP status, SSO protocol flows, and timing checks must be specified per endpoint. **Never copy this example logic straight into production without threat modeling and testing.**

## 13. Security Logs: Detailed Enough to Investigate, Never a Secret Vault

Public messages should withhold details, yet ops teams must know why denials happened.

**An appropriate record may contain:**

- Event ID, timestamp from trusted source, service/endpoint, and correlation ID.
- Event type: failed login, MFA mismatch, rate limit, challenge expired, session revoked.
- Internal reason under a stable taxonomy.
- **Appropriately protected** account identifier, e.g., access-controlled internal ID or pseudonym; plaintext emails need not enter every log.
- Minimum technical metadata needed for investigation, with retention and access controls.
- Policy outcome, without dumping full secret rule definitions to unprotected channels.

**Do not log:**

- Passwords, PINs, TOTP seeds, enrollment QRs, submitted OTPs, or expected OTPs.
- Access tokens, refresh tokens, session cookies, private keys, recovery codes.
- Full HTTP bodies carrying credentials, `Authorization` headers, or `Cookie` headers.
- Personal data beyond investigative need, e.g., full phone numbers when a reference ID suffices.

### 13.1. Role-Based Visibility

Frontline support may need to know "request denied due to auth issue, route to recovery," yet **need not read raw security logs, device lists, detailed IPs, or risk thresholds**.

Design **internal visibility tiers** by duty: user support, service operations, security investigations. Audit all access to sensitive data.

### 13.2. Monitoring Enumeration Indicators

Useful signals:

- Many login/reset requests from one source cycling through many usernames.
- Abnormally high account-miss ratios.
- Repeated code resend requests lacking matching successful verifications.
- Probing secondary endpoints to inspect account/MFA state.
- Anomalous request distributions across IP, ASN, device fingerprint, or accounts.

**Never treat every user typing errors as an attacker.** Correlate signals, respect privacy, and avoid wrongly locking legitimate users.

## 14. Clear Messages Without Confirming Sensitive Data

Generic wording must not become so vague that legitimate users get stuck. Design **actionable guidance** instead of disclosing **internal root causes**.

| Flow | Usable Message | Next Step |
| --- | --- | --- |
| Login failed | "Unable to verify your login credentials." | Check details, use official recovery if needed. |
| OTP rejected | "Unable to verify the code for this request." | Verify exact request; if expired, request a new code within limits. |
| Throttled request | "Too many requests in a short period." | Retry per allowed window/conditions, contact support if needed. |
| Forgot password | "If a matching account exists, instructions will be sent." | Check registered channel; never confirm account presence. |
| Primary method unavailable | "Temporarily unable to complete verification." | Pick an authorized registered backup method, or retry later. |
| Sensitive action needs reauth | "Re-verification required before continuing." | Complete step-up per policy; never lower protection. |
| Unexpected error | "Temporarily unable to process request. Reference code: …" | Retry or provide reference code to support. |

Messages should be **contextual, readable, and accessible**: clear text, never relying on color alone for errors, proper status roles for assistive tech, and equivalent guidance on mobile.

### 14.1. When Can Messaging Be More Specific?

Once the user **has authenticated at an appropriate assurance level**, such as inside account security settings, you may show:

- "This security key has been revoked. Please use an active factor."
- "You cannot remove your last factor before registering a replacement."
- "The selected device session has been signed out."

Even then, avoid exposing **seeds, private keys, plaintext recovery codes, or secret risk details**. Allowed detail still depends on **authorization** for that exact resource, not merely holding any session.

### 14.2. Respect Privacy and Avoid Confirming via Secondary Notices

Even if the website replies generically, a warning email to a legitimate mailbox tells the mailbox owner someone triggered a request. That can serve safety intentionally, **not proof to reveal to the website requester**.

Keep sensitive details out of email subjects, URL queries, lock-screen push notifications, or preview panes where unnecessary. In particular, a notice sent to a recovery channel **does not elevate the recipient to the auth level required for the action**.

## 15. Testing Against Account Enumeration and Cause Leakage

Tests should compare states that **differ internally yet should appear equivalent externally**. Run in authorized environments with test accounts; never probe real user accounts.

| Scenario | Two Branches to Compare | Acceptance Criterion |
| --- | --- | --- |
| **Login missing account / wrong password** | Unregistered name vs. test account wrong password. | Indistinguishable across message, payload, status, redirects, and exploitable side signals. |
| **Disabled account** | Disallowed credential vs. matching login failure state. | Does not disclose lock reason or HR status to unauthenticated callers. |
| **Forgot password** | Test-account email vs. non-existent email. | Public response confirms neither; dispatches messages per internal policy only. |
| **Resend OTP** | Valid, expired, missing, or canceled challenge. | Does not leak channel/device or account status against policy. |
| **Wrong/expired/used OTP** | Rejected challenge states. | Response reveals no expected OTP, counter, prior user, or internal state. |
| **Insufficient MFA assurance** | First-factor-only session vs. MFA-complete session. | No pre-verification privileges; details appear only once authorized. |
| **Revoked authenticator** | Valid key vs. revoked key. | Old credential fails authentication without exposing sensitive metadata. |
| **Rate limit** | Existing vs. non-existent test account under throttling. | Limiter differences do not create a reliable account-enumeration oracle. |
| **Timing** | Existing vs. missing account with wrong credentials. | No easily exploitable systematic gap across large samples and network noise. |
| **API vs. UI** | Web, mobile, direct endpoints, legacy protocols. | No forgotten client returns `USER_EXISTS` while others mask it. |
| **HTTP/headers** | Equivalent failure branches. | No sensitive leakage via status, `Location`, headers, cookies, or `Retry-After`. |
| **SSO/discovery** | Simulated ID belonging vs. not belonging to an IdP. | Response follows identity-disclosure and anti-enumeration policy. |
| **OTP provider outage** | Provider unresponsive or timed out. | Exposes no hostname, key, stack trace; never bypasses MFA. |
| **Internal exception** | Database or security component error. | Safe message with reference code, access-controlled internal logs. |
| **Multi-language** | Vietnamese/English UI and mobile copy. | No disparity in disclosed info when switching languages. |
| **Helpdesk recovery** | Caller with vs. without adequate identity proof. | Agents cannot confirm details or reset before meeting policy. |

### 15.1. Inspect Often-Overlooked Side Channels

Do not compare only `message` in JSON. Inspect:

1. **Response size** and latency across repeated trials.
2. **HTTP statuses/redirects** and cacheable fields.
3. Temporary cookies or tokens minted differently despite identical error text.
4. Secondary notification channels or callbacks firing differently by account status.
5. CAPTCHA triggers, risk challenges, or rate-limit outputs leaking implicitly.
6. Behavior of older installed apps, mobile clients, or un-updated APIs.

Timing measurements need **large enough sample sizes and controlled conditions**. Results never prove absolute "un-enumerability"; the aim is spotting practical exploitable signals and managing them per risk.

### 15.2. Test Both Safe Errors and Good Usability

A system can mask every cause yet become unusable. Acceptance must confirm:

- Users making typos have **official recovery paths**.
- Users entering OTPs near expiration get clear guidance without internal leaks.
- Provider outages are not misreported as wrong passwords.
- Users with permitted backup factors can still use them.
- Users with disabilities can read, hear, or navigate error messages safely.
- Support teams get reference codes and logs to troubleshoot without asking users for OTPs/secrets.

## 16. Three Analysis Scenarios

### Scenario A – Identical Message, Different HTTP Status

Two test emails are tried with the same wrong password. UI always shows "Cannot verify." Yet the API returns `404` for unregistered emails and `401` for existing accounts.

**Questions:** can attackers still enumerate accounts? What must be checked beyond text content? Must every error change to HTTP `200` to fix this?

**Analysis direction:** status codes remain a leakage channel; unify externally observable behavior within equivalent failure classes while preserving sound protocol semantics. Switching all errors to `200` is not required.

### Scenario B – Generic Recovery Reply, Different Latency

"Forgot password" returns identical copy for every email. Yet existing accounts wait for synchronous email sending taking seconds, while missing accounts return near-instantly.

**Questions:** what can be inferred via timing? Should fake emails be sent for missing accounts to equalize latency? Which options balance privacy and operations?

**Analysis direction:** evaluate asynchronous dispatch, comparable-cost branches, rate limiting, empirical measurement, and anti-spam. Never send meaningless messages to third parties solely to pad timing.

### Scenario C – MFA Provider Outage

Push service fails. In a session after a valid password, the system prints verbatim: "Push provider P error: device token `abc123`, host `push-node-07`." Another client version lets login proceed "to avoid disruption."

**Questions:** how many distinct security bugs exist? Which response makes sense? When may backup authenticators be used?

**Analysis direction:** the first bug is **leaking internal infrastructure and sensitive data**; the second is **MFA bypass/fail-open**. Return a safe message and permit another method only if already registered and **meeting the resource's assurance level**.

### Design Practice Exercise

Pick **a hypothetical system** and build a matrix for `/login`, `/forgot-password`, `/verify-mfa`, and `/recover-account`. For each endpoint document:

- Internal states to distinguish in logs.
- Which states must share equivalent public responses.
- HTTP statuses, payload sizes/formats, and timing to test.
- Next-step guidance usable by legitimate users without leaking data.
- Anti-abuse policy and provider-failure handling.
- One test proving the system never bypasses MFA automatically.

Never use real accounts, probe usernames outside authorized test environments, or harvest others' authentication secrets.

## 17. Error-Handling Flow Acceptance Checklist

- [ ] Never confirm account existence to unauthorized callers via login, reset, recovery, or MFA discovery.
- [ ] Equivalent failures are indistinguishable across message, status, payload, redirect, headers, and cookies.
- [ ] Evaluated timing differences and branches skipping password checks.
- [ ] Never return authenticator lists, contact numbers, lock status, or last login time before sufficient verification.
- [ ] Wrong, expired, used, or cross-session OTPs never expose seeds, counters, or expected OTPs.
- [ ] Rate limits, cooldowns, and CAPTCHAs do not create new easily exploited enumeration channels.
- [ ] Forgot password uses conditional phrasing, never claiming delivery to non-existent addresses.
- [ ] System errors return safe guidance with reference codes, free of stack traces or internal infrastructure details.
- [ ] When an MFA provider or verifier fails, the system **never fails open**.
- [ ] Backup/recovery paths grant privileges only at permitted assurance levels.
- [ ] Internal error codes and logs are access-controlled, audited, and mask all passwords/OTPs/PINs/tokens/seeds.
- [ ] APIs, web, mobile, SSO, legacy clients, and localized translations tested for parity of non-disclosure.
- [ ] Support teams have tracing tools without asking users for authentication secrets.
- [ ] Messages remain understandable, accessible, and provide clear next actions.
- [ ] Monitoring covers enumeration, password spraying, OTP abuse, and broad outages without falsely branding all typos as attacks.

## 18. References and Conclusion

The following sources provide principles to cross-check when building real authentication policies:

- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): generic auth responses, anti-account-enumeration, timing, anti-guessing, and reauthentication.
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): consistent responses, recovery tokens, request limits, and protecting accounts in password reset flows.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA challenges, factor switching, recovery, and phishing risks.
- [OWASP – Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): separating public messages from internal diagnostics, preventing exception or sensitive data exposure.
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): structured security logging, access control, and avoiding credential logging.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator management, verification, attempt limits, lifecycle, and assurance levels.
- [IETF RFC 9110 – HTTP Semantics](https://datatracker.ietf.org/doc/html/rfc9110): HTTP status semantics and client behavior.
- [IETF RFC 9457 – Problem Details for HTTP APIs](https://datatracker.ietf.org/doc/html/rfc9457): structured API error details; still avoid putting internal causes or sensitive account status into public fields.

**Conclusion:** safe error handling in MFA is more than swapping "account does not exist" for "invalid credentials." It requires **unifying observable signals** across sensitive failures—including API/HTTP, timing, redirects, and side channels—while keeping internal logs clear enough to investigate and operate.

The goal is dual: **never help unauthenticated parties discover accounts or defense internals**, and **never leave legitimate users stranded without remediation**. When mandatory authentication proof is missing, the system must deny or route to proper recovery, **never granting access simply because an authentication component failed**.
