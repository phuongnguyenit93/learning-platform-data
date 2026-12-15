# One-time code — Single-use verification codes

> **Chapter:** Passwordless  
> **Topic:** One-time code  
> **Scope:** Security Authentication Fundamentals — using single-use codes in passwordless login flows, additional verification, delivery channel binding, phishing/replay protection, and account lifecycle security.

## Learning objectives

After this lesson, you can:

1. Explain what a **one-time code (OTC/OTP)** is and distinguish server-issued codes from codes derived from a shared secret.
2. Describe HOTP, TOTP, SMS/email codes, and code-based passwordless flows.
3. Design the code lifecycle: generation, purpose binding, delivery, verification, attempt limits, single-use consumption, and expiration.
4. Identify risks of short codes such as phishing, replay, brute force, SIM swap, mailbox compromise, enumeration, and race conditions.
5. Choose one-time code usage appropriate to assurance needs and recognize when passkey/WebAuthn should be preferred.

## 1. What is a one-time code?

A **one-time code** is a verification value accepted only within a defined usage scope and prohibited from reuse after successful consumption. Users typically enter a short numeric string, such as 6 digits, to prove they control an authenticator or a registered delivery channel.

The term **OTP (one-time password)** is commonly used for single-use verification codes. In practice, distinct mechanisms produce similar-looking codes:

- **HOTP:** code computed from a secret and an incrementing counter.
- **TOTP:** code computed from a secret and the current time step.
- **Server-generated code:** the server randomly generates a value, stores verification state, and sends it over SMS, email, or another channel.
- **Push/approval code:** a challenge or code tied to a specific request, confirmed via a registered app.

These mechanisms **do not share the same security properties**. They differ in where secrets reside, synchronization requirements, replay defenses, and transport channel reliability.

### What question does a one-time code answer?

A code can help verify that the requester:

- controls the device/app holding a registered TOTP/HOTP secret;
- received a message or email sent to a registered channel;
- has access to a device or app linked to the account;
- is completing a specific active verification transaction.

A code **does not by itself prove** the person typing it is a real-world legal subject, does not guarantee the delivery channel is uncompromised, does not authorize all actions, and does not become phishing-resistant merely because it expires quickly.

## 2. Distinguishing types of one-time codes

| Code type | Where generated | Primary trust anchor | Characteristics and limits |
| --- | --- | --- | --- |
| **HOTP** | Computed identically by authenticator and verifier | Shared secret and counter | Clock-independent; requires counter synchronization and replay prevention |
| **TOTP** | Computed identically by authenticator and verifier | Shared secret and time | Convenient offline; has a validity window with phishing/replay risk inside that window |
| **SMS OTP** | Server | Server-generated code and phone number/telecom channel | Easy to deploy; exposed to SIM swap, message interception, phishing, and carrier availability |
| **Email code** | Server | Server-generated code and mailbox | Accessible; depends on email security, forwarding, email sessions, and phishing resistance |
| **Recovery code** | Server during setup or method changes | Backup secret issued to and stored by the user | Typically few-time or single-use; must be protected like a high-value credential |
| **Magic link** | Server | Random token in URL and mailbox/receiving channel | A bearer token; whoever holds the link can complete sign-in unless further bound |

The label "OTP" should not obscure how verification works. For instance, an app-generated TOTP needs no server message, whereas an SMS code is typically a server-issued random value. A magic link is not a short digit string yet can still serve as **single-use proof**.

## 3. HOTP: counter-based codes

**HOTP (HMAC-based One-Time Password)** uses a shared secret between authenticator and verifier together with a counter. Conceptually, the algorithm computes an HMAC and dynamically truncates the result to a configured number of digits.

`````````
HOTP(secret, counter):
    hmac_result = HMAC(algorithm, secret, counter)
    binary_code = dynamic_truncate(hmac_result)
    return binary_code mod 10^digits
`````````

The authenticator increments the counter whenever it generates a code. The verifier searches within a bounded **look-ahead window** to handle cases where a user generates multiple unused codes or counters drift.

### Advantages

- Requires neither an accurate clock nor network connectivity when generating codes.
- Fits certain hardware tokens or standalone code-generating devices.

### Risks and operations

- If the verifier accepts an already-used counter, the same code can be replayed.
- If the look-ahead window is too wide, attackers gain more guessing opportunities.
- If counters drift too far, legitimate users get rejected; bounded resynchronization is needed.
- The secret must be protected, since anyone holding the secret and counter can generate valid codes.

Upon successful verification, the verifier must update the accepted counter **atomically**. Two concurrent requests must never consume the same counter.

## 4. TOTP: time-based codes

**TOTP (Time-based One-Time Password)** is HOTP using a time value divided into fixed steps instead of a user-incremented counter. Authenticator and verifier must share the same secret, algorithm, digit count, and time-step parameters.

Overview:

`````````
time_counter = floor((current_unix_time - T0) / time_step)
code = HOTP(shared_secret, time_counter)
`````````

Many common apps use a 30-second time step, though that is a frequent configuration rather than a universal rule. Codes may be accepted across a window covering the current step and adjacent steps to tolerate clock drift.

### TOTP verification flow

1. At enrollment, the server generates a sufficiently strong random secret and delivers it over a secure enrollment channel.
2. The user scans a QR code or enters the secret into an authenticator app.
3. The server stores the secret in protected storage; do not store current TOTP outputs as if they were password hashes.
4. At sign-in, the server identifies the account and retrieves the secret for the registered authenticator.
5. The verifier computes codes within the allowed time window and compares against the submitted code.
6. If valid, the server checks whether that code/time step was previously accepted, records atomic consumption, and updates the authentication transaction.

### Pseudocode example

`````````
verifyTotp(account, submittedCode, transaction):
    require(transaction.accountId == account.id)
    require(transaction.purpose == LOGIN)
    require(transaction.state == PENDING)
    require(not transaction.expired)
    require(account.status == ACTIVE)
    enforceAttemptLimit(account, transaction)

    secret = loadProtectedTotpSecret(account)
    matchedStep = findMatchingStep(secret, submittedCode, allowedClockSkew)
    if matchedStep is null:
        recordFailure(transaction)
        return DENIED

    atomically:
        if stepAlreadyConsumed(account.authenticatorId, matchedStep):
            return REPLAY_DENIED
        markStepConsumed(account.authenticatorId, matchedStep)
        markFactorVerified(transaction, "totp")

    return FACTOR_VERIFIED
`````````

This is pseudocode; choose and test an established TOTP library rather than writing cryptographic algorithms yourself. In distributed systems, marking a step consumed must be atomic or equivalently synchronized so two nodes do not accept the same code.

### Why can TOTP still be phished?

Users can be tricked into typing a TOTP code into a spoofed website. Attackers immediately relay the code to the real website before it expires. Thus:

- TOTP helps mitigate basic password-only theft;
- TOTP reduces risk compared to passwords alone;
- TOTP **does not bind proof to the website's origin** the way WebAuthn does;
- short expiration does not automatically make TOTP phishing-resistant.

## 5. Server-generated codes: SMS and email

With SMS OTPs or email codes, the server generates a random value, binds it to the account and purpose, and sends it over a registered channel.

### Code lifecycle

1. The user requests sign-in or verification of an action.
2. The server generates a challenge ID and random code using a **cryptographically secure random number generator (CSPRNG)**.
3. The code is bound to account, purpose, transaction, expiration timestamp, and max attempts.
4. The server sends the code to a registered channel—never treat an arbitrary client-entered address/phone number as proof of ownership.
5. The user enters the code; the verifier checks matching transaction, expiration, unused status, attempt limit, and code match.
6. On success, the code is consumed atomically and the transaction moves to verified.

### Pseudocode

`````````
issueServerCode(account, purpose):
    require(account.status == ACTIVE)
    require(channelIsVerifiedAndEligible(account, purpose))
    enforceSendRateLimit(account, purpose)

    code = secureRandomDigits(6)
    challengeId = randomUnpredictableId()
    storeChallenge(
        id=challengeId,
        accountId=account.id,
        purpose=purpose,
        codeVerifier=protectedCodeVerifier(code),
        expiresAt=serverNow() + configuredTTL,
        maxAttempts=configuredAttemptLimit,
        consumed=false
    )
    sendToRegisteredChannel(account, code)
    return challengeId

verifyServerCode(account, challengeId, submittedCode, purpose):
    challenge = loadChallengeForUpdate(challengeId)
    require(challenge.accountId == account.id)
    require(challenge.purpose == purpose)
    require(not challenge.expired and not challenge.consumed)
    require(challenge.attempts < challenge.maxAttempts)

    if not constantTimeCompare(
        protectedCodeVerifier(submittedCode),
        challenge.codeVerifier
    ):
        incrementAttemptsAtomically(challenge)
        return DENIED

    consumeChallengeAtomically(challenge)
    return FACTOR_VERIFIED
`````````

This is conceptual pseudocode. For a short 6-digit code with only one million possibilities, a plain unsalted hash will not protect stored data if the database is leaked and an attacker tests offline. Consider HMAC/pepper kept outside the database, short TTLs, strict attempt limits, and protecting service secrets. Never log codes at any step.

### SMS OTP: known limitations

- **SIM swap/port-out:** Attackers seize control of a phone number by manipulating carriers or number-porting workflows.
- **SMS forwarding/interception:** Messages can be forwarded, read on a compromised device, or exposed via backups.
- **Phishing/AiTM:** Users enter codes on spoofed pages and attackers relay them immediately.
- **SS7/telecom weaknesses:** Telecom routing and signaling infrastructure carry risks outside application control.
- **Delivery failure:** Dead zones, roaming, delayed messages, or changed phone numbers.

SMS can be useful as a fallback or in constrained device environments, but should not be treated as the strongest option for administrative accounts or high-risk actions.

### Email codes: known limitations

- The email account may already be compromised via password reuse or stolen email sessions.
- The mailbox may auto-forward codes elsewhere.
- Links/codes in emails can leak through devices, browser extensions, notification previews, or analytics.
- If an email was recently changed via a weak flow, it should not immediately serve as a trusted recovery channel.

An email code proves mailbox access at that moment under the system's model; it **does not by itself prove legal identity** and should not replace stronger controls for sensitive operations.

## 6. Passwordless sign-in with one-time codes

**Passwordless** means the user does not have to supply a password during that login flow. A one-time code can complete login if the receiving channel is already registered and the verifier enforces proper validation.

For example, the user enters an email, the server sends a code to the verified mailbox, and the user enters the code to receive a session. This reduces password creation and memorization, but assurance depends on **mailbox security, enrollment flows, code protections, and session management**.

### Email one-time code flow

`````````
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant A as Authentication service
    participant DB as Account / challenge store
    participant M as Email provider
    U->>B: Enter email
    B->>A: Request code
    A->>DB: Check account, status, and rate limits
    A->>DB: Create challenge bound to account + purpose + TTL
    A->>M: Send code to registered email
    M-->>U: Email containing code
    U->>B: Enter code
    B->>A: Submit challenge ID and code
    A->>DB: Verify code, expiry, attempt count, and consumed status
    A->>DB: Consume challenge once
    A->>DB: Verify account is still ACTIVE
    A-->>B: Create secure session cookie
`````````

### Required bindings and conditions

- Bind the code to **one account and one specific purpose**, such as login, email verification, recovery address change, or action confirmation.
- Challenge IDs must be unpredictable and must not reveal or derive the code.
- Enforce an appropriate short TTL, maximum attempts, resend limits, and spam protection.
- Resending must create a fresh challenge or replace the prior challenge under clear rules; never leave unlimited codes active simultaneously.
- Success must perform **single-use consumption** and never mint two sessions from the same challenge.
- After verification, the server checks account status and risk policy, issuing a session only if all conditions pass.
- Never allow changing a delivery email and immediately using the code sent there as proof that the new email is securely linked.

### How do magic links differ from manually entered codes?

A magic link embeds a token in a URL. When clicked, the browser sends the token to the server. The token is a **bearer credential**: anyone holding it can use it while unexpired/unconsumed. Some systems run email-scanner prefetching or link previews that may accidentally open the link before the user does.

To reduce risk:

- Make tokens sufficiently random, short-lived, single-use, and bound to the right account/purpose.
- Consider an extra confirmation step on the landing page to avoid consuming tokens on an automated GET request.
- Keep tokens out of analytics, referrers, access logs, or third-party pages.
- Use HTTPS, restrict scripts/third-party resources on token-handling pages, and set an appropriate referrer policy.
- Upon completion, create a fresh session and scrub the token from the URL.

## 7. Preventing brute force, replay, and code-sending abuse

Short codes have a small guessing space. With 6 digits, there are only 1,000,000 possible values; if an attacker can submit many guesses or repeatedly request fresh codes, risk climbs quickly.

### Layers of limits

| Control | Purpose | Notes |
| --- | --- | --- |
| **Per-challenge attempt limit** | Caps guesses against a single code | Never reset simply by reloading the page |
| **Per-account throttling** | Limits repeated attempts against an account | Avoid permanent lockouts easy to abuse for DoS |
| **Per-IP/device/risk throttling** | Detects distributed and automated attacks | Never rely solely on IP due to NAT/VPN/mobile |
| **Send rate limit** | Prevents SMS/email bombing and cost exhaustion | Limit resends and active channels |
| **Challenge expiration** | Shrinks the window where a code can be abused | Short TTL yet tolerant of UX and delivery lag |
| **Single-use consumption** | Blocks replay after success | Requires atomic update/transaction |
| **Purpose binding** | Stops login codes from authorizing other actions | Distinct challenge/transaction per action |
| **Risk-based step-up** | Adds protection on anomalous signals | Never rely on an unexplainable risk score as the sole justification |

### Replay and race conditions

A common bug looks like this:

1. Request A reads the challenge and sees it unconsumed.
2. Request B reads the same state.
3. Both verify the code as valid.
4. Both create sessions before the consumed flag is saved.

The fix is checking and consuming the challenge inside an atomic transaction or compare-and-swap, ensuring **only one request can transition `PENDING -> CONSUMED`**. Subsequent requests receive a replay/already-used rejection.

### Don't limit only code entry

Attackers can abuse code-sending endpoints to:

- Flood victims with thousands of SMS messages or emails.
- Exhaust SMS provider budgets.
- Probe whether an email or phone number has an account.
- Trigger lockouts or pollute security telemetry.

Therefore, rate limits must cover **issue, resend, and verify**, paired with cost monitoring and consistent responses to prevent account enumeration.

## 8. One-time codes and phishing resistance

Standard one-time codes are **phishing-vulnerable**: users can be tricked into typing codes into spoofed sites. Attackers can relay codes to the real site before expiration, then capture the session or complete sign-in.

| Method | Protocol-level phishing resistance? | Reason |
| --- | --- | --- |
| Password + SMS OTP | No | Credentials/codes can be relayed |
| Password + TOTP | No | TOTP codes are not bound to the website's origin |
| Email code / magic link | Not by default | Tokens/codes can be relayed or seized via the mailbox |
| Generic push approval | Not by default | Users may accidentally approve attacker-triggered requests |
| Properly configured passkey/WebAuthn | Strong phishing resistance | Assertions bind to RP ID/origin and challenge |

For administrative accounts, financial systems, or sensitive operations, prefer phishing-resistant methods like passkeys/WebAuthn or compliant security keys. When OTP must remain as a fallback, restrict privileged capabilities, monitor risk, and never claim the method is phishing-resistant.

**Number matching** in push MFA helps users match the displayed prompt to their login screen, reducing accidental approvals; however, it does not turn every push flow into a phishing-resistant protocol. **Transaction signing** or explicit intent-binding mechanisms may be required for high-value operations.

## 9. Enrollment, channel changes, and recovery

A one-time code is only as trustworthy as **how securely the channel or authenticator was linked** to the account.

### TOTP enrollment

1. Require the user to authenticate with an existing method or a trusted account-creation flow.
2. Generate a sufficiently strong random secret and display the QR/secret inside a protected enrollment session.
3. Require the user to submit their first TOTP code to prove the authenticator is configured properly.
4. Mark the authenticator active only after the code validates.
5. Send a notification about the new authenticator; provide management and revocation controls.

TOTP secrets are **shared secrets**: the server needs them to verify codes. Store them in protected secret storage, restrict access, encrypt at rest, and never log them. Enrollment QR payloads also contain the secret, so keep them out of analytics, screenshot services, or untrusted channels.

### Changing phone numbers/emails

Never rely solely on sending a code to the **newly entered address/number** as sufficient proof to swap channels. A safer flow:

- Verify account control using an existing method or appropriate step-up.
- Verify the new channel and bind it to the right account.
- Notify the old channel or an independent channel where appropriate.
- Apply waiting periods/risk checks for sensitive changes if policy requires.
- Revoke the old channel once the change is confirmed and record an audit log.

### Recovery codes

Recovery codes are typically generated once and given to the user for safekeeping. Each code must:

- Be sufficiently random and unpredictable;
- Bind to the specific account and recovery purpose;
- Be single-use and consumed atomically;
- Be stored server-side as an appropriately protected verifier;
- Be revocable/regenerable as a new set after use;
- Never be displayed in full again after initial issuance and never logged.

Recovery codes are **backup credentials**. If leaked, attackers can take over the account; therefore send alerts when used, monitor anomalies, and recommend rotating the code set afterward.

### Disabled accounts

A valid code must never bypass account status. Verifiers must check current account state before issuing sessions/tokens. Password resets, email codes, SMS OTPs, or recovery codes must not automatically flip `DISABLED` to `ACTIVE`; reactivation requires a separate authorized decision.

## 10. Managing sessions after a valid code

Verifying a one-time code is strictly an authentication event. The application usually sets a **session cookie** or issues tokens for subsequent requests.

For web sessions:

- Session IDs must be random, unpredictable, and regenerated after successful authentication.
- Cookies typically need `Secure`, `HttpOnly`, appropriate `SameSite`, and narrow `Domain`/`Path` scope.
- Enforce idle and absolute timeouts aligned with risk.
- Support revocation on logout, credential changes, lost devices, account disablement, or suspected session compromise.
- Enforce CSRF protection when cookies are auto-sent by browsers; `SameSite` helps in some scenarios but does not replace all controls.

For access tokens:

- Constrain audience, scope, and lifetime.
- Never place bearer tokens in URLs or logs.
- Use appropriate refresh rotation/revocation strategies.
- APIs must verify signature, issuer, audience, expiration, account status, and per-resource permissions.

**Do not send OTP codes with every API request.** One-time codes serve only the authentication/step-up transaction; downstream sessions/tokens have their own lifecycle and protections.

## 11. Designing messages and error handling

| Scenario | User-facing response | Server-side handling |
| --- | --- | --- |
| Wrong code | "Invalid or expired code" | Increment attempt counter, enforce rate limit |
| Expired code | "Please request a new code" | Mark challenge expired |
| Reused code | May return generic message | Record replay/consumed attempt and reject |
| Requests too frequent | "Please wait before requesting another code" | Enforce send throttle and monitor abuse |
| Channel no longer valid | Direct to recovery per policy | Avoid revealing excessive account/channel details |
| Disabled account | Message per policy | Do not issue session, do not auto-reactivate |
| SMS/email provider error | "Unable to send code right now" | Bounded retry, monitor delivery and cost |
| Verifier/database error | "Unable to verify right now" | Fail closed (do not allow by default); log operational error |

Messages must not reveal to attackers whether a specific email or phone number exists in the system. However, once a user has authenticated with sufficient authority, the product may show more detailed support guidance per policy.

## 12. Design scenario: passwordless login for an employee portal

An enterprise deploys an employee portal with two options: email one-time codes and passkeys. New hires are invited via email; existing employees can add passkeys from their security settings. The system includes sensitive operations such as changing payroll bank accounts.

### Requirements

- No traditional passwords in the default login flow.
- Email codes must bind to the invited account and the login purpose.
- Never allow a code to be used twice or mint multiple sessions on parallel requests.
- Changing payroll details requires strengthened authentication and business authorization checks.
- Users who lose email access must have an approved recovery workflow.

### Proposed flow

1. The user enters an identifier; the system responds consistently to limit account enumeration.
2. If the account already has a passkey, prefer WebAuthn and issue a fresh challenge.
3. If using an email code, the server creates a random challenge bound to account/purpose, TTL, and attempt limit, sending it to the verified email.
4. When the code is entered, the server validates it, consumes the challenge atomically, and checks that the account remains active.
5. Only after verification succeeds does it create a secure session cookie.
6. For changing payroll bank accounts, require step-up via passkey or another policy-approved method; standard email OTP may be insufficient.
7. If email access is lost, recovery verifies the requester commensurate with risk and notifies via an independent channel.

### Metrics to monitor

| Metric | Meaning |
| --- | --- |
| Code issue rate / resend rate | Indicates code-sending abuse or spam |
| Code verification success/failure | Tracks completion, wrong codes, expirations, and technical errors |
| Replay rejection count | Shows requests attempting to reuse challenges |
| Delivery latency/failure | Tracks email provider speed and reliability |
| Recovery completion and abuse | Checks whether valid users can recover and whether bypasses exist |
| Passwordless method mix | Share of logins using passkeys vs. email codes |
| Sensitive action step-up coverage | Which sensitive actions have sufficiently strong evidence |

High completion rates alone do not prove security. If email codes are used for every administrative operation, the system may be convenient yet fall short of phishing-resistant assurance goals.

## 13. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| **Valid code** | Enter correct code within TTL and matching purpose | Verification succeeds; challenge is consumed |
| **Wrong code** | Submit another value | Rejected and attempt count increments |
| **Expired code** | Submit after TTL | Rejected |
| **Reused code** | Resubmit a previously succeeded code | Rejected as replay |
| **Two concurrent requests** | Submit the same valid code simultaneously | Only one request consumes successfully |
| **Wrong account** | Use account A's code for B | Rejected |
| **Wrong purpose** | Use login code for email change | Rejected |
| **Resend** | Request a new code then try the old code | Per policy, old code is invalidated or state is clearly handled |
| **Brute force** | Exceed attempt limit | Rate-limited/blocked temporarily |
| **SMS/email bombing** | Send continuous code requests | Send rate limit triggers and alerts |
| **Account enumeration** | Compare responses for existing vs. non-existing identifiers | No obvious leak via content or timing |
| **Phishing simulation** | Enter code on spoofed page and relay | Clarifies method's phishing limit; never claim OTP is phishing-resistant |
| **TOTP clock drift** | Skew authenticator clock within bounds | Behaves per configured window |
| **TOTP replay** | Resubmit same code/time step | Rejected per anti-reuse policy |
| **Recovery code reuse** | Reuse a consumed recovery code | Rejected |
| **Account disabled** | Submit valid code for disabled account | No session/token issued |
| **Provider outage** | Simulate SMS/email provider failure | Never bypass verification; bounded error and retry |
| **Session after OTP** | Verify code then inspect cookie/session | Fresh session, secure cookies, TTL, and revocation |

Testing must run in authorized environments with authorized accounts. Concurrency, replay, and rate-limit scenarios must be tested server-side, not just manually through the UI.

## 14. One-time code implementation checklist

- **Purpose:** Is the code for login, MFA, channel verification, recovery, or transaction confirmation? Is each purpose strictly bound?
- **Generation source:** HOTP/TOTP or server-generated? Are secrets and CSPRNG protected?
- **Enrollment:** Was the receiving channel or authenticator linked to the account in a trustworthy manner?
- **Binding:** Does the code bind tightly to account, transaction, purpose, and challenge ID?
- **TTL and attempts:** Are expiration, attempt caps, resend caps, and anti-enumeration enforced?
- **Single-use:** Is consumption atomic and resistant to races/replay?
- **Delivery channel:** Have SMS/email risks—SIM swap, mailbox compromise, forwarding, and phishing—been assessed?
- **Phishing resistance:** Can the method be relayed? Should sensitive actions require passkey/WebAuthn instead?
- **Session/token:** Are sessions issued only after full verification, with protected cookies/tokens, TTL, revocation, and separate authorization?
- **Recovery:** Do recovery codes and channel changes have appropriate assurance, notifications, and audits?
- **Account lifecycle:** Are disabled accounts and revoked credentials rejected?
- **Telemetry:** Are outcomes and reason codes logged without storing raw OTPs, secrets, links, or tokens?

### Self-check questions

1. How does HOTP differ from TOTP in terms of counter-driven vs. time-driven inputs?
2. Why can a TOTP code still within its 30-second window be replayed?
3. For server-sent email codes, which attributes must bind to the challenge to prevent cross-account or cross-purpose misuse?
4. Why is SMS OTP not considered a phishing-resistant method?
5. If two concurrent requests submit the exact right code, what must the system guarantee during consumption?
6. Why must magic links account for email scanners or link previews automatically opening URLs?
7. An account is disabled, yet the user enters a valid recovery code. Should the system create a session?
8. When should passkey/WebAuthn be preferred over one-time codes?

## Conclusion

**One-time codes are a useful verification mechanism, but their protection depends on code generation, account and purpose binding, delivery channel, lifetime, attempt limits, and single-use consumption.** HOTP, TOTP, SMS/email codes, and magic links carry different trust models and must not be lumped into a single assurance tier. Short codes can be guessed, replayed, or relayed through phishing, requiring server-side controls, race-condition defenses, session/token protection, and strong recovery. For accounts or actions demanding strong phishing resistance, **passkey/WebAuthn is generally the better choice** when devices and supporting workflows meet requirements.
