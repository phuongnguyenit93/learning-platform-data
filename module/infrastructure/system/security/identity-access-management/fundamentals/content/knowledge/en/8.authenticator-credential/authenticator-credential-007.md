# One-Time Password

A **one-time password (OTP)** is an authentication code designed to be accepted only once within a specified scope of use. Unlike long-lived passwords that users typically memorize, an OTP is short-lived or tied to a changing state, such as a counter.

A six-digit code does not automatically become a secure OTP. The system must also verify the code for the right subject, the right authentication attempt, valid timing/state conditions, and guarantee that a successful use cannot be replayed.

In IAM, OTPs commonly appear in additional authentication steps, sensitive change confirmations, or account recovery. This article focuses on how OTP works and the conditions required for an application to genuinely enforce "one-time" semantics.

## 1. Distinguishing an OTP Code from the Code-Generation Secret

An OTP system typically involves at least three distinct kinds of data:

| Component | Meaning | Consequence if Compromised |
| --- | --- | --- |
| Long-lived secret, often called seed or key K | Data used to generate and verify a sequence of OTPs | Can allow generating many future codes |
| Currently displayed OTP code | Short-lived output entered by the user | Can be used while still within its valid time or state |
| Binding record | Indicates which authenticator is bound to which account and its current state | Altering the binding improperly can cause an attacker's code to be accepted for another account |

For example, the code-generator app on Lan's phone holds a seed registered to Lan's account. The number currently displayed on screen is merely one output of that seed.

An expired code does not mean the seed has lost value. If the enrollment QR image or a copy of the seed is stolen, an attacker can continue generating new codes. Changing codes over time does not cure exposure of the underlying secret.

You must also distinguish the **authenticator** from the **authenticator output**. The app or device together with the secret it controls participates in the authentication mechanism; the OTP the user sees is the output supplied during an authentication attempt.

## 2. HOTP: Changing by Counter

HOTP is an OTP mechanism based on HMAC and a counter. Both sides share secret key K and maintain compatible counter states.

Conceptual representation:

```text
K = shared secret key
C = counter
d = number of digits in the code

hmacValue = HMAC-SHA-1(K, encodeCounter(C))
binaryValue = dynamicTruncate(hmacValue)
otp = decimal(binaryValue mod 10^d), left-padded with 0s to d digits
```

Counter encoding, dynamic truncation, and synchronization requirements are specified in [RFC 4226](https://www.rfc-editor.org/rfc/rfc4226.html). Do not replace those steps by concatenating the seed with a counter and hashing arbitrarily.

On the device side, a code-generation event advances the counter. The server accepts a code at a matching state and then advances its own state. If the user taps generate multiple times without logging in, the two sides can drift out of sync.

Lesson-constructed example:

```text
Server is expecting counter 120.
User generated codes at counters 120 and 121 without submitting them.
Submitted code belongs to counter 122.

If policy permits searching within an allowed counter window:
    server locates counter 122;
    after acceptance, the next expected counter is 123.
```

A look-ahead window helps usability, yet the more counters tried, the more candidate codes will be accepted. The window size, attempt limits, and resynchronization process must be bounded.

One difference from TOTP: HOTP does not automatically expire just because 30 seconds have passed. Validity depends on counter state and additional application limits. Do not apply TOTP time reasoning to every HOTP implementation.

## 3. TOTP: Replacing the Counter with Time Steps

TOTP uses a changing value calculated from time:

```text
T = floor((unixTime - T0) / X)
TOTP(K, unixTime) = HOTP(K, T)
```

Where X is the time-step duration and T0 is the starting epoch. Both sides must agree on the key, algorithm, digit count, and time parameters. [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html) describes this mechanism, with a default 30-second step and support for specified HMAC variants.

Arithmetic example only, not actual code generation output:

```text
T0 = 0
X = 30 seconds

unixTime = 1710 → T = 57
unixTime = 1739 → T = 57
unixTime = 1740 → T = 58
```

With the same key and settings, two timestamps in the same step produce the same OTP. Thus, tapping a button multiple times in the same step does not create independent proofs.

The server uses its own clock for verification. Do not let the client send its own timestamp and use that as the authoritative source, because a client could pick a timestamp advantageous for reusing a code.

TOTP does not depend on the phone's display time zone as a local calendar. It relies on Unix time and shared parameters. However, an incorrect system clock can still cause the two sides to calculate different steps.

## 4. Comparing Mechanisms Often Grouped Together as OTP

| Mechanism | Changing Value Based On | Server Must Manage | Points to Watch |
| --- | --- | --- | --- |
| HOTP | Counter | Key, counter, and sync state | Atomically advance counter upon acceptance |
| TOTP | Time step | Key, configuration, and anti-replay state | Time window and already-used codes |
| Random code sent over another channel | Server-generated challenge | Challenge, code verifier, expiration, attempt count | Delivery channel and binding to the attempt |
| One-time recovery codes | Element from an issued code set | Remaining usable code state | Atomic consumption and protecting re-issuance |

A six-digit code sent by SMS is not inherently TOTP. The server can generate a random code and send it to the user, rather than both sides computing the code from a seed.

Similarly, a code sent by email can serve address confirmation or recovery, yet its properties depend on email control and usage flow. Do not equate receiving a code with all assurance properties of an OTP authenticator.

In NIST's classification, OTP authenticators and out-of-band authentication are distinct mechanisms. When evaluating assurance requirements, match against the actual mechanism rather than just the appearance of digits on a screen.

## 5. Acceptance Windows and Clock Skew

The phone and server might not switch steps at the exact same instant. To prevent rejecting a user who finishes typing just as the step rolls over, an application may accept a few adjacent steps.

Lesson-specific configuration example:

```text
server step = 57
window = 1

Steps evaluated:
    56, 57, 58
```

This is not a mandate to accept both past and future steps. The system must pick a window appropriate to its requirements and operational capabilities.

Three consequences must be understood:

- A code displayed for 30 seconds may be accepted by the server over a wider span due to the window.
- The wider the window, the more candidate codes succeed on a single guess.
- A code already used successfully must not be accepted again simply because it is still inside the window.

Do not fix clock-skew incidents by widening the window indefinitely. Check time synchronization, enrollment parameters, code length, and algorithms. Servers inside a cluster having mismatched clocks can also produce unpredictable behavior.

If per-credential clock drift tracking is permitted, that data must be bounded and updated only through trustworthy verification. Do not let an unauthenticated request alter an account's skew offset.

## 6. "Expired" and "Already Used" Are Two Different Conditions

Suppose code `004219` is valid and Lan uses it successfully at 10:00:05. The code is still inside the same time step at 10:00:10.

If the server simply computes the current TOTP and compares, it could accept the same code again. That is a replay-protection bug. [RFC 6238, Section 5.2](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2) requires rejecting subsequent uses of an OTP after the first successful verification.

One design records the accepted step per credential. For example:

```text
credentialId = cred-totp-demo-7
acceptedStep = 57
```

Using `lastAcceptedStep`, the server only accepts steps strictly greater than the recorded value. This design is simple, though it also rejects an unused earlier step if a newer step was accepted first; understand that consequence when permitting a window.

Another design tracks the set of used steps still relevant within the window and enforces uniqueness on `credentialId + step`. That state must be retained long enough that a consumed step cannot become valid again.

Do not permanently store every six-digit string in a system-wide blocklist. Digit sequences can legitimately recur at another time or on another credential. Anti-replay state must reflect the mechanism and credential scope.

### Two Concurrent Requests

Two requests can simultaneously read "step 57 unused," both verify the right code, and both get accepted. Standard "read-then-write" handling does not guarantee single use.

Checking state and recording consumption must be atomic, such as:

- A transaction with appropriate record locking.
- A conditional update keyed on version or previous step.
- A uniqueness constraint for consumption in a shared store.

In multi-instance systems, keeping this state in each instance's local memory will not achieve cluster-wide uniqueness.

## 7. Binding OTP to the Right Authentication Attempt

OTP must not turn into an API saying "supply a user ID and code to elevate any session." The application needs to manage an authentication attempt or challenge with clear context.

Example metadata defined for this lesson:

```json
{
  "authenticationAttemptId": "attempt-demo-901",
  "subjectId": "user-demo-42",
  "credentialId": "cred-totp-demo-7",
  "purpose": "LOGIN_SECOND_FACTOR",
  "state": "PENDING",
  "primaryAuthenticationSatisfied": true,
  "expiresAt": "2026-01-15T09:05:00Z"
}
```

Neither the seed nor the OTP code appears in this illustrative metadata. `PrimaryAuthenticationSatisfied` is server-managed state, not a client-asserted flag.

When receiving a code, the server verifies that the attempt:

1. Belongs to the right flow and identified subject.
2. Is bound to the client or temporary session as designed.
3. Has not expired and has not already completed.
4. Requests the right purpose and credential.
5. Still has remaining attempt budget under policy.

Ordinary TOTP does not directly sign transaction contents. Even if the server ties an attempt to "approve invoice," the TOTP code itself does not prove the user saw the exact amount and recipient. Specific transaction confirmation requires an appropriate content-binding mechanism.

### Verification Pseudocode

This is pseudocode for state orchestration; the OTP portion must use a proper algorithm implementation:

```text
verifyTotp(attemptId, submittedCode, temporaryClientContext):

    if not fullMatchConfiguredAsciiDigits(submittedCode):
        reject()

    atomicallyConsumeAttemptBudgetForSubjectAndCredential()
    if overLimit:
        reject()

    begin transaction:

        attempt = loadAndLockAttempt(attemptId)
        credential = loadAndLockCredential(attempt.credentialId)

        verifyAttemptBinding(attempt, temporaryClientContext)
        require attempt.state == PENDING
        require attempt.expiresAt > trustedServerNow()
        require attempt.primaryAuthenticationSatisfied
        require credential.subjectId == attempt.subjectId
        require credential.state == ACTIVE
        require accountIsActive(attempt.subjectId)

        matchedStep = verifyWithinConfiguredWindow(
            credential,
            submittedCode,
            trustedServerNow()
        )

        require matchedStep exists
        require matchedStep > credential.lastAcceptedStep

        credential.lastAcceptedStep = matchedStep
        attempt.state = COMPLETED
        createAuthenticationResultForThisAttempt()

    commit

    return authenticationResult
```

This snippet chooses the `lastAcceptedStep` approach. `LastAcceptedStep` has a clearly defined initial value upon registration; it is never taken from the request.

Attempt budget is recorded before the outcome transaction so failed checks still count. If implemented in another transaction, rolling back on a wrong code must not inadvertently restore the attempt count.

Creating the result and marking completion must also be coordinated consistently. If a request is retried due to lost network responses, idempotency for the same attempt can be handled via a dedicated contract; do not solve it by accepting the code a second time to create a new session.

## 8. Short Codes Require Attempt Limits

Six digits provide roughly one million possibilities—not a large enough space to skip online guessing protection.

Simple mathematical illustration, assuming nearly uniform code distribution:

```text
d = 6 digits
n = number of candidate codes accepted on a single attempt

Approximate single-guess probability:
    n / 10^d

With a window of 3 candidate steps:
    approximately 3 / 1,000,000
```

This is an approximate model for understanding length and window impact, not a security guarantee for an implementation. Attempt counts, multiple accounts, changing windows, and side flows all affect the outcome.

Limits must consider the account, credential, attempt, and relevant attack sources. Limiting solely by IP is easily bypassed across multiple sources. Limiting solely by attempt is easily bypassed if an attacker can create unlimited new attempts.

Values like "maximum 5 attempts" in a design are policy parameters to choose and validate, not universal rules for every system.

Balance this against denial-of-service risk: permanently locking an account simply by sending wrong codes lets outsiders lock out legitimate users. Combine backoff delays, tiered quotas, and appropriate recovery verification steps.

For codes sent by the server over external channels, clicking "resend" must also be rate-limited. The design must define whether the old code is invalidated and must not reset the entire attack budget on every resend.

## 9. Enrolling, Storing, and Rotating Seeds

### 9.1. Enrolling to the Right Account

Seeds must be generated with an appropriate cryptographic random source, never derived from email, phone number, user ID, or account creation time.

Illustrative enrollment flow:

1. Verify authority to add an authenticator to the current account.
2. Create a unique seed and a record in pending state.
3. Transmit enrollment information over a protected channel.
4. Require proving that the code generator has been configured.
5. Activate the credential after successful verification.
6. Log the event and notify according to policy.

Do not mark "MFA enabled" as soon as the QR code is shown. The user might fail to scan it, scan it into the wrong app, or abandon the flow.

If the enrollment confirmation code is also used to satisfy an authentication decision, anti-replay state must be designed consistently; do not accidentally accept that same code again in another flow with the same scope.

### 9.2. Protecting Seeds Differs from Protecting Passwords

A shared-secret HOTP/TOTP server needs the key to compute verification values. Storing only a one-way hash of the seed and discarding the seed will break that verification model.

Seeds typically need encryption or management via a secrets-protection system with restricted decryption or usage permissions. Keys protecting seeds must be managed separately.

Conversely, for short-lived random codes issued by the server, verification data can be stored instead of the raw code. However, a plain hash of six digits still has a small guessing space if leaked; select an appropriate protection mechanism, including a dedicated protection key when the design uses one.

The distinction between seeds and short-lived codes, along with expiration, attempt limits, and keeping codes out of logs, is discussed in the [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

### 9.3. Device Loss and Recovery

Rotating or deleting a seed is not the same as changing the currently displayed number. If a seed is exposed, revoke the old credential and enroll a new seed through an authorized process.

Do not let callers disable MFA merely by claiming "I lost my phone." Recovery codes, backup authenticators, or support procedures must each have dedicated verification and auditing.

A one-time recovery code must be consumed atomically on the same principle as an OTP. It can have a different design and length from the six-digit code displayed in an app.

When revoking an OTP authenticator, review previously issued sessions or tokens. Revoking a seed does not automatically make existing sessions vanish.

## 10. OTP, MFA, and Phishing Resistance

A typical TOTP-generating app demonstrates control of a secret on the device or storage environment. When properly combined with a password, the system can employ two factor categories.

However, two consecutive OTP codes from the same seed do not form MFA. Two copies of an app holding the same seed are likewise not two independent factors.

Manually entered OTPs can be relayed in real time. A fake page asks Lan for her password and OTP, then immediately forwards them to the real service before the code is consumed or expires.

```text
Lan → fake site: password + current OTP
Fake site → real service: captured data
Real service → attacker: login result if verification succeeds
```

Replay protection prevents an already-consumed code from being reused, but it does not guarantee the first party to use it is legitimate. An attacker can use the code ahead of the user.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) classifies OTP authentication as not phishing-resistant. When phishing resistance is required, choose a method with appropriate verifier binding, such as a public-key authentication implementation meeting the relevant criteria.

Offline TOTP also does not mean every copy of the seed sits on a single device. Backup, export, or sync capabilities depend on the app. Include that in risk assessments instead of assuming "has a phone" always proves an uncopyable factor.

## 11. Implementation Details Easily Missed

### Preserving Leading Zeros

Code `004219` is a six-digit string. Converting it to integer `4219` and comparing arbitrarily can introduce discrepancies across processing layers.

Validate against the configured format and keep the code as an appropriate string. If the UI permits spaces for readability, normalization rules must be clearly defined before submission or verification.

### Do Not Invent Your Own OTP Algorithm

Using `hash(userId + currentMinute)`, taking the last six characters, or using an unsuitable random generator will not produce proper HOTP/TOTP. Libraries must also handle configurations, lengths, counter encodings, and edge cases correctly.

### Do Not Trust Client-Sent MFA Flags

`mfaVerified=true`, `mfaAt`, or `credentialId` in a request body are not proof of authentication. MFA results must be established by the server and bound to the right context.

### Do Not Log Seeds or Codes

Inspect request logging, traces, error trackers, analytics, and support screenshots. Logging a still-valid code can expose data enough for an immediate attack; logging a seed creates long-term risk.

Audit logs can record credential ID, attempt ID, timestamp, outcome, and appropriate internal error categories. There is no need to log the code value to count authentication failures.

### Do Not Confuse Data Store TTL with Validity Checks

A challenge may remain in storage past its expiration time because cleanup has not run yet. The verifier must check `expiresAt` and state, not merely that the record still exists.

### Do Not Over-Grant Privileges After OTP

After completing OTP for a login or sensitive operation, the application must record the exact purpose and authentication freshness. Do not turn that result into system-wide admin privileges or access across all tenants.

## 12. Operational Example and Scenarios to Verify

Suppose an application uses password and TOTP for login. The illustrative configuration uses six-digit codes, a 30-second step, and a bounded acceptance window. Codes shown below are examples only, not generated from an actual seed in this lesson.

| Scenario | Required Behavior |
| --- | --- |
| Valid code, right account, attempt active | Complete the exact attempt and consume the step |
| Valid code but account locked | Reject |
| Valid code from another credential | Must not work for the requested account or credential |
| Already-used code still within the window | Reject replay |
| Two concurrent requests with the same code | At most one new authentication completion |
| Code from a step outside the window | Reject; do not widen the window automatically |
| Code with leading zeros | Handled properly if otherwise valid |
| Code missing digits or containing invalid characters | Reject per format contract |
| Creating many new attempts to guess codes | Still subject to subject- or credential-level attempt budget |
| Seed in pending or revoked state | Must not be used as an active credential |
| Seed store or anti-replay state unreachable | Do not fail open past MFA |
| Success response lost on network | Handle retry via attempt state; do not accept the OTP twice to create another result |
| One instance's clock drifts significantly | Detect and handle operationally; do not accept arbitrarily |
| User claims lost phone | Go through recovery workflow; do not drop MFA directly |
| OTP completed for tenant Alpha | Does not grant admin rights in tenant Beta |

Testing the algorithm with official test vectors is part of validating the library and configuration. Application testing also requires cases for state, concurrent requests, attempt limits, attempt binding, and recovery.

OTP can reduce password-only risk, yet effectiveness depends on seed lifecycle, single-use enforcement at the verifier, and post-authentication handling. When designing IAM, treat OTP as a stateful, context-bound mechanism, not just comparing two digit strings.
