# One Time Password Expiration — Recovery OTP Validity Period

## 1. What Does OTP Expiration Protect?

In an account recovery flow, an **OTP** (one-time password) is a single-use code proving that the requester controls a verification method accepted by the system. For example, a user who forgot their password receives a code via a registered recovery phone number. Only after the code is verified may they proceed to the password change step.

**Expiration** is the point at which the system stops accepting the code, even if the caller knows its exact value. A code may match in value yet be expired, already consumed, superseded, or bound to a different recovery request. Therefore, comparing the code string is only one part of the verification decision.

A short expiration window limits how long a leaked code can be abused. However, an attacker who intercepts the OTP can still use it immediately within that window. Expiration must be combined with attempt limits, resend controls, context binding, and single-consumption enforcement. OWASP also requires recovery codes to have an appropriate expiration time and be invalidated after use. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

This lesson focuses on designing OTP expiration in an account recovery service: defining the start timestamp, checking the expiration boundary, handling latency, resending codes, and transitioning to a restricted recovery grant. When MFA, a passkey, or an authenticator device is lost, an OTP is only one piece of evidence evaluated by recovery policy; entering a valid code does not automatically qualify for removing every authentication factor.

After this lesson, learners can explain why a UI countdown timer does not govern validity, design server-side `expiresAt`, and identify bugs that keep codes alive longer than intended.

## 2. Distinguish Code Types with Different Timing Rules

| Code type | How it is formed | How expiration is determined |
|---|---|---|
| Random OTP sent via SMS or email | Server generates a code for a specific challenge | Server stores issuance time and absolute challenge deadline |
| TOTP from an authenticator app | Device and server compute code from a shared secret and time step | Verify time step and permitted clock-skew window |
| Pre-stored backup codes | Pre-issued for the user to store safely | Follow separate policy on single use, replacement, and revocation; do not implicitly carry a few-minute TTL |

**TTL** (time to live) is the validity duration, whereas `expiresAt` is the concrete expiration timestamp. This lesson mainly examines random OTPs issued by the server when a user requests recovery.

TOTP commonly uses a default 30-second time step per RFC 6238. An accepted clock-skew window can make the practical acceptance range wider than a single step; the server must still prevent reusing a code once verified successfully. Do not apply 30 seconds as a general TTL for codes sent via email or SMS. [RFC 6238, Sections 5.2 and 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2).

When citing a standard, verify the exact code type and delivery channel. For example, NIST SP 800-63B-4 specifies maximum lifetimes for *issued recovery codes* of 10 minutes over SMS or voice and 24 hours over email. These are upper bounds within the standard's scope, not a requirement that every product set email TTL to 24 hours. [NIST SP 800-63B-4, Issued Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#issued-recovery-codes).

## 3. Threat Model and Limits of Expiration

Consider three scenarios directly related to expiration:

1. Someone sees the OTP in a lock-screen notification. A short TTL reduces how long the code stays useful, but does not stop them from entering it immediately.
2. An attacker brute-forces values against the verification API. TTL limits attempt count only if the rate or count within that window is also bounded.
3. A user repeatedly clicks resend while the server extends the old code each time. A code intended to last five minutes can stay valid for hours.

With a `d`-digit decimal code generated uniformly, there are `10^d` possibilities. If only one code is accepted and an attacker tries `q` distinct values within its lifetime, the success probability is `q / 10^d`, provided `q` does not exceed the code space. If independent guesses may repeat, the probability is `1 - (1 - 1 / 10^d)^q`, approximately `q / 10^d` when `q` is small.

For instance, a six-digit code permits values from `000000` to `999999`. Five distinct guesses yield a probability of `5 / 1,000,000 = 0.0005%` for one challenge under those assumptions. Without attempt limits, an API accepting 1,000 requests per second over 300 seconds could allow testing 300,000 values, covering 30% of the code space when guesses do not repeat.

These figures omit stolen codes, hijacked recovery channels, or multiple simultaneously valid codes. They show why TTL and attempt budgets must be designed together. When a code is a digit string, preserve leading zeros instead of converting to an integer and losing formatting.

## 4. Defining the Start Timestamp and Absolute Deadline

A straightforward model consists of:

```text
issuedAt       = timestamp when the server issues the challenge
codeExpiresAt  = issuedAt + codeTtl
flowExpiresAt  = flow start timestamp + flowTtl
expiresAt      = min(codeExpiresAt, flowExpiresAt)

Time condition:
issuedAt <= authoritativeNow < expiresAt
```

`authoritativeNow` comes from an authoritative time source within the verification system. The browser must never supply a timestamp to govern this check.

In this lesson's example, the system persists the challenge and the delivery job in one transaction, then dispatches via a queue. `issuedAt` is fixed at challenge issuance, before the provider delivers the SMS or email to the user. Queue wait time already consumes part of the TTL. A provider's "send request accepted" response does not prove the user has read the code.

One can design code activation around a different delivery event, but that requires defining a pending state, a pending-timeout bound, and event authenticity. Never infer when a user received a code to extend TTL based on untrusted callbacks.

### Illustrative Policy Used Throughout This Lesson

| Parameter | Illustrative value | Meaning |
|---|---|---|
| Per-OTP TTL | 5 minutes | Fixed deadline from issuance |
| Absolute flow deadline | 15 minutes | Reissues within the same flow cannot exceed this deadline |
| Resend cooldown | 60 seconds | Limits consecutive send clicks; not the code's TTL |
| Wrong attempts per code | Max 5 | Reaching threshold locks that OTP challenge |
| Wrong attempts across flow | Max 10 | Replacing the code does not clear spent budget |
| Post-verification grant | Max 3 minutes, bounded by flow deadline | Permits only the authorized recovery step |

This configuration illustrates design concepts, not an optimal parameter set for every system. Real policies must weigh account risk, per-channel latency, user accessibility, and applicable standards. An account-level budget across a time window must still exist outside individual flows to prevent continuously spawning new flows.

Too short a TTL may prevent legitimate users from switching apps and entering the code in time. Too long a TTL leaves leaked codes exploitable longer. When late code delivery increases, inspect the queue and delivery channel before raising TTL for all users.

## 5. Expiration Boundaries Must Be Defined Precisely

Suppose the server issues a code at `09:00:00Z` with deadline `09:05:00Z`:

| Verification decision time | Time check outcome |
|---|---|
| `09:04:59.999Z` | Valid (unexpired) |
| `09:05:00.000Z` | Expired |
| `09:05:00.001Z` | Expired |

The rule is **reject when `now >= expiresAt`**. Writing `now > expiresAt` accidentally accepts at the exact expiration instant.

You must also define which timestamp is the decision timestamp. In this lesson's design, the server checks time at the verification step serialized with code consumption. A request arriving at the gateway at `09:04:59Z` that waits on a lock until `09:05:02Z` will be rejected. The moment the user clicked submit or the moment the request hit an intermediary layer does not freeze code validity.

Store timestamps as absolute instants, such as UTC or epoch values with uniform precision. Time zones are for display only. Avoid storing `expiresAt` at second precision while comparing against minute-rounded time in another layer.

## 6. Minimum Data Needed to Control the Lifecycle

An OTP challenge record may contain the following fields:

| Field | Role |
|---|---|
| `challengeId` | Random, unpredictable identifier for this issuance |
| `recoveryFlowId` | Recovery flow to which the code belongs |
| `accountId` | Target account; derived by the server from the flow |
| `purpose` | Specific purpose, e.g., `PASSWORD_RESET` |
| `channelBindingVersion` | Version of the recovery channel established for the flow |
| `codeVerifier`, `keyVersion` | Code verification value and protecting key version |
| `issuedAt`, `expiresAt` | Issuance timestamp and absolute deadline |
| `failedAttempts`, `maxAttempts` | Per-code wrong-attempt budget |
| `state`, `consumedAt` | Lifecycle state and timestamp of successful use |
| `version` | Supports conditional updates when using optimistic concurrency control |

`recoveryFlowId` is not proof of identity. If a secret cookie or token is used to bind the initiating browser to the flow, verify that binding on every operation and protect it as a secret. Do not rely on IP alone, since users switch networks and multiple people may share an IP.

A six-digit code has a small space. Storing only SHA-256 of the code allows anyone who obtains the database to brute-force the entire code space offline. One design option is storing an HMAC verifier using a server key managed separately from the database:

```text
codeVerifier = HMAC(
    serverKey[keyVersion],
    encode(challengeId, recoveryFlowId, accountId, purpose, otp)
)
```

`encode` must have an unambiguous format, such as length-prefixed fields, so two distinct sets of inputs cannot produce the same byte sequence. Codes are generated using a cryptographic random source; the HMAC key does not reside in the same record. When comparing verifiers, use a comparison function suited to limiting timing leaks. HMAC protects stored data, while online attempt limits must still be enforced separately.

If the delivery queue needs the plaintext code to pass to a provider, encrypt or protect that payload, restrict readers and retention duration, and redact codes from logs and observability tools. Having an `expiresAt` does not make secrets sitting in a queue safe.

## 7. Lifecycle: Expired, Consumed, and Superseded

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue OTP
    ACTIVE --> CONSUMED: Valid code and unexpired
    ACTIVE --> EXPIRED: now >= expiresAt
    ACTIVE --> SUPERSEDED: Replacement code issued in same flow
    ACTIVE --> LOCKED: Failed attempt budget exhausted
    ACTIVE --> REVOKED: Flow cancelled or recovery conditions changed
```

In this model, terminal states never transition back to `ACTIVE`. The user needs a new challenge rather than reviving an old code.

`EXPIRED` can be a time-derived state even before the database updates the `state` column. For example, if a cleanup job has not run yet and the record still shows `ACTIVE`, checking `now >= expiresAt` is still sufficient to reject. Background jobs only clean up data or update status for observability; they do not enforce expiration in place of verification-time checks.

**Expiration** and **single use** are independent properties. If a valid code is used at `09:02Z`, a repeated request at `09:03Z` must be rejected because the code is already consumed, even though it would not expire until `09:05Z`.

If the account changes recovery channels or a compromised authenticator device is detected, the system may revoke an unexpired challenge. A future `expiresAt` never overrides a revocation decision.

## 8. Should Resending a Code Reset the Clock?

Two models must be clearly distinguished:

| Model | Code value | Validity period |
|---|---|---|
| Resend the same challenge | Keeps the same code | Keeps the original `issuedAt` and `expiresAt` |
| Issue a replacement challenge | Generates a new code | Gets a new deadline capped by the absolute flow deadline |

When resending the same code, the recipient may have only a fraction of the original TTL left. Messages must reflect the original deadline; never write "valid for another five minutes" on each resend. Do not store plaintext codes long-term merely to support resending.

The running example in this lesson chooses **issuing a new code and superseding the previous code in the same flow**. Within a single transaction, the server locks the flow, checks deadlines and send limits, marks the current challenge `SUPERSEDED`, and creates a new challenge with:

```text
newExpiresAt = min(newIssuedAt + 5 minutes, flowExpiresAt)
```

Flow-wide and account-wide wrong-attempt budgets are not reset. Send counts are also capped per account, destination, and request source to prevent spam and cost abuse.

A concrete timeline:

```text
09:00:00Z  Start flow, flow deadline 09:15:00Z.
09:00:00Z  Issue A, A deadline 09:05:00Z.
09:01:00Z  User requests new code: A is superseded.
09:01:00Z  Issue B, B deadline 09:06:00Z.
09:01:20Z  SMS containing A finally arrives: A is still rejected.
09:02:00Z  Enter valid B: B is consumed once.
```

In an unverified flow, if a code is issued at `09:14:00Z`, it remains valid only until `09:15:00Z`, not `09:19:00Z`. The flow-wide deadline stops resends from becoming an indefinite extension mechanism.

Distinguish **provider delivery job retries** from **user requests for a new code**. Retrying a delivery job must never silently generate a new code or extend an old one. Delivery jobs that are already expired or belong to a superseded challenge should be skipped when possible; messages that already left the system may still arrive late, and the server must continue rejecting those codes.

Public APIs must not allow someone who knows only a victim's email to arbitrarily rotate codes inside a flow the victim is actively using. Replacement must belong to a properly bound flow. If a product allows multiple flows per account, manage shared budgets and revoke other flows upon recovery completion; assuming "one active code per flow" does not automatically mean only one active code across the entire account.

## 9. Verifying and Consuming the Code Must Be an Atomic Decision

A common bug is splitting verification into three independent operations:

```text
Read code as unexpired → report success → mark code used
```

Two requests can concurrently read the unexpired state and both receive permission to proceed. Likewise, if resending a code and verifying the old code do not share concurrency control, the old code may be accepted after being superseded.

Below is pseudocode illustrating the transaction, not a turnkey library API:

```text
verifyOtp(flowCredential, challengeId, suppliedCode):
    validate format and request-source rate limits
    begin transaction

    lock account budget record in the current window
    lock recovery flow in a consistent lock order
    verify flowCredential belongs to the flow and target account
    lock the challenge belonging to the exact flow

    check purpose, channel, flow state, and challenge state
    check current challenge has not been superseded
    check wrong-attempt budgets for code, flow, and account

    now = authoritative time obtained after waiting for locks
    if now < issuedAt or now >= expiresAt or now >= flowExpiresAt:
        finish with rejection; do not grant permission to proceed

    if code verifier does not match:
        increment relevant failed-attempt counters
        lock challenge or flow if threshold is reached
        commit counters before returning error
        return rejection

    decisionTime = fetch authoritative time again
    re-check expiration at decisionTime
    if expired: finish with rejection

    transition ACTIVE → CONSUMED, consumedAt = decisionTime
    create exactly one narrowly scoped recovery grant
    persist recovery grant in the same transaction
    commit
    return committed grant
```

Resend, revocation, and verification operations must use compatible locking or conditional update rules. The decision at `decisionTime` is the lesson's validity checkpoint; do not promise the code remains valid until the network response reaches the browser.

When using optimistic locking, only the request that updates the exact current version and state wins. Issuing the grant must share the transaction with the state transition; never mint a token first and ignore a zero-row update. When using multiple data stores, design an equivalent consistency mechanism rather than assuming two separate writes are atomic.

Code entry errors must not roll back failed-attempt counters. For instance, if the application increments `failedAttempts` and throws an exception that rolls back the entire transaction, an attacker can get virtually unlimited attempts. Input limits and source rate limits must also block malformed traffic; do not let them become a bypass around abuse controls.

For databases that return transaction-start timestamps rather than wall-clock time at call time, choose the right function for the decision step. For example, in PostgreSQL, do not use a fixed transaction-start timestamp that ignores lock wait duration; the time source used by policy must reflect the chosen checkpoint.

When a transaction has committed but the response is lost, retrying the same OTP must not create an extra recovery grant. If returning a stored result via an idempotency key, return only the grant already created for the same request and same flow binding—never re-verify successfully or mint a new grant.

## 10. Illustrating Expiration Checks in Java

Java provides `Instant` to represent absolute points in time and `Clock` to obtain time through a replaceable dependency. The snippet below illustrates only the time condition; counters, flow bindings, code comparison, and state transitions still belong to the verification transaction above.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OtpTimePolicy {
    private final Clock clock;

    public OtpTimePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isWithinWindow(
            Instant issuedAt,
            Instant expiresAt,
            Instant flowExpiresAt) {
        Objects.requireNonNull(issuedAt);
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(flowExpiresAt);

        // Reject invalid persisted windows rather than extending them.
        if (!issuedAt.isBefore(expiresAt)
                || expiresAt.isAfter(flowExpiresAt)) {
            return false;
        }

        Instant now = clock.instant();
        return !now.isBefore(issuedAt)
                && now.isBefore(expiresAt)
                && now.isBefore(flowExpiresAt);
    }
}
```

With a `Clock.fixed(...)` set at exactly `expiresAt`, the method returns `false` because `isBefore` is a strict comparison. Do not write `!now.isAfter(expiresAt)`, as that expression accepts equality.

In a multi-node system, `Clock.systemUTC()` on each node satisfies policy only if node clocks are synchronized and drift is managed. The Java snippet does not create that synchronization. If the consumption decision is executed by the database, use a time source consistent with the database operation; do not let a Java check and a final update disagree on expiration time.

## 11. Cache TTLs and System Clocks

### Cache TTL Expiry Alone Is Insufficient

A data store with TTL may evict records on its own schedule. Likewise, a table may wait for a background job to purge expired rows. The application must still compare `expiresAt` on the verification path even when the record still exists.

If storing OTPs in Redis or a similar store, checking state, time, budget, and consuming must execute atomically using that store's appropriate mechanism. Do not treat `GET`, application-level check, and `DEL` as single-use enforcement. Also do not reset a record's TTL merely because the user entered a wrong code or read it again.

### Clock Skew and Time Source Failures

A slow server clock can keep codes alive longer than intended. Multiple skewed nodes can cause the same code to be rejected on one node yet accepted on another. A design must specify the authoritative time source, monitor drift, and define how to respond when that source is untrusted.

For random OTPs sent via SMS or email, the phone's clock is not an input to verification. Thus there is no reason to add a "phone clock-skew buffer" onto `expiresAt`. TOTP skew windows are a separate mechanism and must be managed independently.

If code state cannot be read or reliable time cannot be determined, do not issue recovery grants by assuming the code is probably still valid. You may let the user retry or switch to another recovery path per policy. When an abnormal backward clock jump is detected, merely checking `now < expiresAt` is insufficient to prove the actual validity duration stayed accurate.

## 12. Countdown UI and Error Messages

A UI countdown helps users act in time, but the server decides validity. After establishing a valid flow, the API might return:

```json
{
  "challengeId": "ch_7b4e...",
  "serverTime": "2026-11-23T09:00:00Z",
  "expiresAt": "2026-11-23T09:05:00Z",
  "resendAvailableAt": "2026-11-23T09:01:00Z"
}
```

This is illustrative data for an already bound flow, not a justification for a public recovery-initiation API to disclose which accounts exist. Public responses must avoid differences that enable account enumeration.

The browser can compute remaining duration from `expiresAt - serverTime` and count down using elapsed time measured by the device's monotonic clock. When the tab regains focus or connectivity drops, it can fetch fresh state from the server. This reduces the impact of users adjusting OS clocks, though network latency can still make the displayed timer slightly off.

If the UI still displays two seconds remaining while the server verifies after expiration, the request is still rejected. Reloading the page, changing the phone's clock, or editing JavaScript must never change `expiresAt` on the server.

Messages can separate the two independent timestamps:

- "Code expires at 16:05" is the code verification deadline.
- "You can request a new code in 40 seconds" is the resend cooldown.

When an OTP cannot be used, a concise message such as "The code is invalid or has expired. Use the latest code or request a new one" tells the user what to do next. In a properly bound flow, more specific guidance on expiration or replacement may be shown. Internal details such as `SUPERSEDED`, `FLOW_EXPIRED`, and `ATTEMPT_LIMIT` should be logged as event codes for operations rather than exposed raw to the user.

Never ask users to send an OTP to support staff to "extend" it. An expired OTP requires a new challenge or another recovery option, never editing an old code's deadline upon a caller's request.

## 13. OTP Expiration and Post-Verification Grants

When a user verifies an OTP successfully, the system can issue a temporary recovery permission called `recoveryGrant`. This grant has a strong random identifier, is protected in storage and transit, and is bound to the account, flow, and specific purpose.

With the illustrative configuration:

```text
grantExpiresAt = min(verifiedAt + 3 minutes, flowExpiresAt)
grantPurpose   = PASSWORD_RESET
```

An OTP used at `09:04:59Z` whose original deadline was `09:05:00Z` does not mean the recovery grant must necessarily expire at `09:05:00Z`. The OTP has been consumed; `recoveryGrant` has its own lifecycle that policy must explicitly state. In this example, the continuation grant can survive up to three additional minutes, without exceeding the flow deadline.

Conversely, an OTP not verified before its deadline cannot be used to create a `recoveryGrant` after expiration. Keeping the password-change page open or holding a `challengeId` does not substitute for a valid grant.

`recoveryGrant` permits only the defined action. Permission to change a password must not automatically turn into permission to change the recovery email, remove MFA, register a new passkey, or access the entire account. If both password and MFA are lost, policy must evaluate additional evidence before allowing recovery of those factors.

Upon completing the recovery step, consume the continuation grant once and invalidate remaining codes or recovery grants per policy. If there are signs of account compromise, handle active sessions and compromised authentication factors as well; simply waiting for an old OTP to expire does not remove an attacker's session. Notifying the account owner of security changes helps them detect unauthorized recovery.

## 14. Scenarios to Verify in the Design

The table below lists behavioral criteria for implementers to verify, independent of whether cleanup jobs have run.

| Scenario | Expected outcome |
|---|---|
| Valid code just before `expiresAt` at decision time | Accepted if all other conditions pass |
| Valid code at exactly `expiresAt` | Rejected |
| Request arrives early but waits on locks past deadline | Rejected |
| User sets phone clock backward | Does not alter server decision |
| Expired code still sitting in table or cache | Rejected |
| Wrong code near expiration | Increments counters per policy; does not extend TTL |
| Final wrong guess per budget | Locks appropriate scope; allows no further attempts |
| Replacing code after spending part of flow budget | Flow budget does not reset |
| Retrying delivery job due to provider timeout | Does not issue an extra code or extend the challenge |
| Old code arrives after replacement code was issued | Rejects old code |
| Two requests concurrently submit the same valid OTP | At most one transaction consumes and mints a new grant |
| Resend and verifying old code occur concurrently | Outcome follows atomic ordering; old code cannot win after replacement won |
| Successful verification response is lost | Retry does not mint a second recovery grant |
| Flow expired while individual OTP still has later timestamp due to bad data | Rejected per flow deadline |
| Connection lost to verification state store | Does not grant permission based on unverifiable data |
| Valid code for another purpose or another flow | Rejected |

Lock only the appropriate challenge or flow on failures; do not default to locking full account login because a stranger sent recovery requests or intentionally entered wrong codes. If account-level throttling is needed for abuse prevention, balance guessing resistance against denial-of-service risk to the account owner.

## 15. Monitoring Expiration in Operations

Useful signals include the rate of OTPs rejected due to expiration, time from issuance to successful verification, delivery queue latency, and new-code request frequency. Provider latency in accepting a send job is only an indicator; it is not equivalent to when the user actually receives the code.

Separate rejection reasons in internal data: code expired, flow expired, code superseded, code already used, and budget exhausted. Logging only a generic "wrong OTP" makes it hard to spot that SMS messages routinely arrive after codes expire.

Do not log OTPs, `recoveryGrant` values, or flow-binding secrets. Identifiers used to correlate events must have access controls and retention limits; aggregate metrics should use low-cardinality labels such as channel, outcome, and policy version.

A complete expiration design has a server-enforced absolute deadline, consistent boundary comparisons, attempt budgets that do not reset on resend, and atomic consumption. Those conditions keep the promise of "a single-use code within a time window" true under latency, retries, and concurrent requests.
