# One Time Password Resend Rules

In the **OTP Recovery** chapter, the "Resend code" action is part of the account recovery flow: a user has not received an OTP or the message is delayed, so they ask the system to send it again. Designing this action must protect both the account owner's ability to recover and identity verification boundaries. An uncontrolled resend button can flood SMS, inflate costs, expand guessing opportunities, or repeatedly invalidate the legitimate user's code.

This lesson belongs to module `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, focusing on server-issued OTPs delivered over SMS or email. The rules below support recovery when losing a password, MFA, passkey, or authentication device; whether recovery is ultimately permitted still depends on each account's risk policy.

## 1. Objectives and Scope of the Resend Action

After this lesson, you should be able to explain how resending affects the code, expiration, and counters; choose between keeping or replacing the code; design server-side limits; and handle concurrent sends, network failures, and queues without creating extra recovery grants.

Three artifacts commonly referred to as OTP must be distinguished:

| Type | Where the code is generated | Meaning of "resend" |
| --- | --- | --- |
| Recovery OTP via SMS/email | Server or verification service | Creates another code delivery attempt under the challenge's policy |
| TOTP in an authenticator app | App computes from secret key and time | No server resend operation; the app displays codes periodically |
| Pre-issued backup recovery codes | System issues a set of codes for user storage | Do not resend a used code; issuing a replacement set is a separate operation |

In this lesson, a **challenge** is the verification challenge record binding a code to an account, purpose, receiving channel, and expiration. A **recovery flow** is one complete recovery attempt, which may contain additional risk evaluation or verification steps.

Resending handles only code delivery. It must never automatically change a phone number, downgrade MFA requirements, bypass identity verification, or create a login session.

## 2. Separate the Verification Code from Delivery Attempts

Use distinct identifiers for the following objects:

| Object | Example | Role |
| --- | --- | --- |
| Recovery flow | `flowId` | Groups steps of the same recovery session |
| Challenge | `challengeId` | Identifies the proof currently under verification |
| Code version | `codeVersion` | Distinguishes codes if code replacement is used |
| Delivery attempt | `deliveryAttemptId` | Tracks a single dispatch through a provider |
| Logical request | `Idempotency-Key` | Recognizes retries of the same operation after network errors |

One challenge may have multiple delivery attempts while accepting only one active code in this lesson's illustrative design. Delivery attempts are not independent proofs. If the same code is delivered three times, one successful verification must render all three copies unusable.

The server must bind the challenge to at least `accountId`, `purpose`, `flowId`, channel, and the registered destination address. A code issued for `RESET_PASSWORD` must not work for `REPLACE_MFA`. A code sent to verify a new email must not serve as proof to recover the old account.

An unpredictable `flowId` and flow cookie help protect operation context, but do not prove the caller is the account owner. Abuse limits and OTP verification must still apply.

## 3. Explicitly Choose Keep-Same vs. Replace-Code

Two policies are common. They must be clearly specified in the API contract and communicated to users.

| Policy | Handling on resend | Benefit | Controls required |
| --- | --- | --- | --- |
| Keep unexpired code | Re-send the same challenge code | Out-of-order messages still work; less user confusion | Must preserve/retrieve encrypted delivery payload briefly; original expiration does not extend |
| Replace with new code | Create new version, atomically invalidate old version | Old code can be revoked by business logic | Late-arriving old messages; resend requests could cause users to enter superseded codes |

This illustrative design chooses **keeping the same code and keeping the same expiration timestamp** within the same challenge. Once a challenge expires, continuing requires starting a new challenge through the issuance control gate. All aggregate limits remain enforced across their windows.

If choosing code replacement, satisfy all of the following simultaneously:

1. Replace the code and invalidate the old version in one atomic operation.
2. Do not reset wrong-entry counters or aggregate send limits.
3. Do not extend the flow's lifetime indefinitely by rotating codes.
4. Bind the request to the exact flow; do not let someone knowing only an account name arbitrarily rotate a challenge serving another user.
5. Clearly notify that only the newest code remains valid, with a way to distinguish request sequence where needed.

Allowing multiple versions to stay valid simultaneously for "easier code entry" widens the accepted code set and complicates single-use enforcement. If an overlap window is genuinely needed, model its bounds explicitly and invalidate all related versions once one code succeeds.

Check external verification provider behavior before choosing a policy. Twilio Verify documents returning the same token on repeat requests within its validity period. You cannot assume every send call generates a new code. [Twilio Verify documentation](https://www.twilio.com/docs/verify/developer-best-practices#token-validity-period).

## 4. Three Timestamps and Two Counter Types

Three timestamps carry distinct meanings:

- `expiresAt`: when the code expires.
- `nextSendAllowedAt`: earliest time another delivery may be requested.
- `flowExpiresAt`: when the recovery flow must end or restart through issuance policy.

Under a keep-code policy, a resend updates only the next-send cooldown timestamp. It does not change `expiresAt` or `flowExpiresAt`.

Two counter types must also remain separate:

- **Send counters** control delivery count, user annoyance frequency, and cost.
- **Wrong-verification counters** control code guessing. A resend is not a verification attempt and never grants extra guesses.

For example, a challenge is issued at `10:00:00` and expires at `10:05:00`. Resending at `10:01:00` still produces a message whose code expires at `10:05:00`. The user does not get another five minutes starting from the second message.

Expiration must be checked at verification time and before dispatching from the queue. Never rely solely on a data store's automatic expiration cleanup: an unpurged record can already be expired by business rules.

NIST specifies for out-of-band authenticators that generating a new secret must not reset the failed authentication attempt count. This lesson applies the same principle to the illustrative recovery flow so requesting more codes cannot become a way to get extra guesses. This is a design choice for the example, not a claim that the entire flow meets a specific NIST assurance level. [NIST SP 800-63B, Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#oob-verifiers).

## 5. An Implementable Illustrative Policy

The numbers below are assumptions for this lesson. In real deployments, teams must tune them for risk level, actual channel latency, user supportability, and budget.

| Parameter | Illustrative value | Interpretation |
| --- | --- | --- |
| Code length | 6 digits | Preserves leading `0`; generated via CSPRNG |
| Challenge lifetime | 5 minutes from first issuance | Resending does not extend expiration |
| Flow lifetime | 10 minutes | Even new challenges inside the flow cannot exceed this cap |
| Total sends per challenge | 4 | Includes initial send and up to 3 resends |
| Cooldown after each send | 30, 60, 120 seconds | Escalates with recorded sends; page refresh does not reset |
| Wrong entries per challenge | 5 | Resending does not restore attempts |
| Wrong entries per account | 10 in 15 minutes | Cumulative across challenges in protected recovery scopes |
| Sends per account | 6 in 15 minutes; 20 in 24 hours | Cumulative across recovery flows and channels |
| Sends per destination | 6 in 15 minutes | Cumulative across purposes using the same address to prevent limit evasion |

In the example, send count increments when the server **commits authorization for a delivery attempt** and creates a durable send job. Do not wait for a "delivered" callback before incrementing. Counting only on successful delivery lets multiple pending requests surpass the limit before callbacks arrive.

With a uniform code over `10^d` values and at most `g` guesses, random success probability in a simple model is approximately `g / 10^d` when small. A six-digit code with five guesses corresponds to about `5 / 1,000,000`. This covers only online guessing risk, excluding code leakage, SIM hijacking, or mailbox takeover.

If resending reset the five guesses, the bound above would fail. If every new flow received an independent quota, an attacker could spin up repeated flows. Thus per-challenge limits must sit inside aggregate account and destination limits.

## 6. Enforce Resend Controls Entirely on the Server

A UI countdown button helps users understand status, but all send eligibility checks must run on the server:

1. The flow is still valid and the request belongs to the issued context.
2. The challenge is still in a state eligible to receive codes—not consumed, cancelled, or expired.
3. The channel and destination are loaded from registered records; the client cannot override them in the resend request.
4. `nextSendAllowedAt` has passed.
5. Challenge send limits and wrong-entry limits have not been reached.
6. Account, destination, request-source, and provider budgets all permit sending.
7. Risk evaluation still permits using this channel.

IP-based limits help curb automated traffic, but fail if an attacker rotates IPs. IPs can also be shared by many people behind corporate networks or carriers. Combine IP with account, destination, and risk signals; avoid turning a shared IP into a long lockout for everyone behind it.

Account quotas prevent bypassing limits by switching from SMS to email. Destination quotas prevent concentrating requests from many accounts onto one phone number. Country, route, and total cost caps help catch abuse of expensive SMS or voice routes.

Opening a new challenge, switching devices, changing channels, or refreshing cookies must all pass through the issuance gate and aggregate budgets. One challenge expiring does not erase other active budget windows.

When the system cannot safely verify limits because the coordination store fails, the resend endpoint may return temporarily unavailable. Never let application servers send freely while the rate-limiting system is degraded.

## 7. Avoid Account Enumeration and Denial of Service

The public recovery initiation endpoint should respond equivalently for existing and non-existing accounts in both content and timing behavior. OWASP also recommends throttling excessive automated requests to avoid flooding users' channels. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

An appropriate message at initiation is:

> If the details match an account, the system will process the recovery request. Please check your registered channel.

At the resend step, returning `429`, next-send timestamps, or masked destinations only for real accounts also leaks account existence. Equivalent responses, limits, and simulated flow contexts must apply when callers lack strong proof. A `flowId` freshly issued from an account name is insufficient grounds to disclose information.

Once the context has been appropriately verified, the UI may display a masked destination per privacy policy. Never return full phone numbers or email addresses from a public recovery lookup.

Excessive resend requests should slow down or block **the abused recovery operation**. Do not automatically lock normal login or revoke valid sessions simply because an outsider keeps requesting OTPs. If an account needs restriction due to other risk evidence, that must be a separate, justified decision.

Account-based limits can still be exploited by an attacker to exhaust a victim's recovery budget. Mitigate this by filtering automated traffic early, retaining strong registered recovery credentials, and offering controlled support workflows. Fallback paths must still evaluate risk; never disable limits just because a caller claims they have not received the code.

## 8. Verification State and Delivery State

Model two separate state groups:

| Group | Illustrative states | Meaning |
| --- | --- | --- |
| Challenge | `ACTIVE`, `VERIFIED`, `EXPIRED`, `BLOCKED`, `CANCELLED` | Indicates whether the code can still be checked or has terminated |
| Delivery attempt | `QUEUED`, `SUBMITTED`, `DELIVERED`, `FAILED`, `UNKNOWN`, `SKIPPED` | Indicates where message dispatch currently stands |

`DELIVERED` is only evidence from the messaging infrastructure; it does not prove the account owner entered the code. Conversely, a user may verify successfully before the delivery callback arrives.

Challenge transition rules in the example:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue challenge
    ACTIVE --> ACTIVE: Valid resend, keep code and expiration
    ACTIVE --> VERIFIED: Valid entry and atomic consumption
    ACTIVE --> BLOCKED: Wrong-entry limit reached
    ACTIVE --> EXPIRED: Expiration reached
    ACTIVE --> CANCELLED: Flow cancelled or risk change
    VERIFIED --> [*]
    BLOCKED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

A late `DELIVERED` callback must never move an `EXPIRED` or `VERIFIED` challenge back to `ACTIVE`. Likewise, a resend must never revive a `BLOCKED` challenge.

If the first delivery attempt fails, the challenge may remain `ACTIVE` within its validity period while the delivery attempt is `FAILED`. The server decides whether to grant another delivery via the same resend policy; never grant verification permission based solely on delivery status.

## 9. Concurrency and Duplicate Requests

Suppose a user clicks twice or two tabs trigger resend simultaneously. With "read counter, check, send, then write," both requests could read the same stale count and both send.

To prevent this, atomically coordinate checking and updating the challenge, relevant budgets, idempotency record, and send job. Use database transactions with appropriate locking or an equivalent coordination mechanism. Synchronizing on a Java object in one process does not protect multi-instance systems.

`Idempotency-Key` represents **one user action**, not an account or a challenge. If the client misses a response and retries the same action, it reuses the key. An explicit resend click after the cooldown uses a new key.

The server stores the key alongside a request fingerprint such as `flowId`, `challengeId`, purpose, and destination version. Reusing the same key with a different fingerprint must be rejected. Records must persist long enough for the supported retry window. Replaying the same key returns only the recorded result without incrementing counters or creating extra send jobs.

The Java-style pseudocode below is illustrative, not a library API. `inAtomicRecoveryScope` represents the real transactional coordination required for the challenge, budgets, and idempotency.

```java
ResendResult requestResend(ResendRequest req, RecoveryContext ctx) {
    validateRequestShape(req);
    requireBoundRecoveryContext(req.flowId(), ctx);
    protectCookieBasedRequestFromCsrf(ctx);

    return coordinator.inAtomicRecoveryScope(req, () -> {
        var flow = flows.loadBoundFlowForUpdate(req.flowId(), ctx);
        var challenge = challenges.loadForUpdate(req.challengeId());
        requireSameFlowAndPurpose(flow, challenge);

        var fingerprint = fingerprintOf(req, challenge.destinationVersion());
        var previous = idempotency.find(flow.id(), req.idempotencyKey());
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.result();
        }

        var now = authoritativeClock.instant();
        requireActiveAndUnexpired(flow, challenge, now);
        requireAttemptBudgetRemaining(challenge);
        requireSendCooldownPassed(challenge, now);
        requireChallengeSendBudgetRemaining(challenge);
        requireRiskPolicyAllows(flow, challenge, ctx);

        // Check and reserve quotas in this same atomic operation.
        sendBudgets.reserveAllOrReject(flow, challenge, ctx, now);

        var deliveryId = newRandomDeliveryId();
        challenge.recordReservedDelivery(now, resendPolicy);

        // Encrypted secret payload with bounded retention and dedicated access control.
        outbox.enqueue(deliveryId, challenge.id(), challenge.codeVersion(),
                challenge.encryptedDeliveryPayload(), challenge.expiresAt());

        var result = ResendResult.accepted(
                challenge.nextSendAllowedAt(), challenge.expiresAt());
        idempotency.save(flow.id(), req.idempotencyKey(), fingerprint, result);
        challenges.save(challenge);
        return result;
    });
}
```

Rejection branches inside the transaction must leave no partial changes—such as deducting quota without writing the send job. The HTTP layer must translate internal results into public responses compliant with anti-enumeration requirements.

The OTP verification path must use the same coordination mechanism on the challenge. When two valid submissions run concurrently, only one may transition `ACTIVE` to `VERIFIED` and issue the recovery continuation grant. A resend request that loses the race after the challenge is already consumed must be rejected.

## 10. Provider Delivery: Queues, Timeouts, and Callbacks

Do not hold transaction locks while waiting on SMS or email APIs. Persist a durable delivery job within the business transaction, then let a queue worker invoke the provider after commit. This pattern is commonly called the transactional outbox.

Before dispatching, the worker verifies the challenge is still valid, the code version is still current, and enough time remains to receive the code. In this illustrative design, if fewer than 30 seconds remain, the worker may skip sending and guide the user to restart per policy. This threshold is a product choice, not a mandatory value.

| Situation | Handling |
| --- | --- |
| Provider accepts request | Save provider request ID, update to `SUBMITTED` |
| Provider confirms non-receipt or explicitly rejects | Mark failed; refund quota only if policy proves non-delivery and refunds strictly once |
| Timeout, receipt unknown | Mark `UNKNOWN`, keep quota spent; reconcile or retry with same ID if provider supports it |
| Job reprocessed | Reuse logical delivery ID; do not count as a new resend click |
| Challenge expired or consumed | Skip unsent job; do not revert challenge state |
| Delivery callback arrives late or duplicated | Verify source, deduplicate, and update only valid delivery states |

A timeout does not mean the message was not sent. Immediately refunding quota and issuing a new request can cause duplicate sends while falsely assuming no budget was consumed.

Transactional outbox guarantees the job is persisted with business data, not that the message crosses the network strictly once. If a provider lacks idempotency or reconciliation queries, accept bounded duplicate delivery risk and cap retries; never claim "exactly once."

Even right after the worker checks state, the user may have already consumed the code before the provider sends the message. A message arriving after verification is possible. Server-side state checks at the verification endpoint remain the decisive barrier: a consumed code must always be rejected.

## 11. Storing Secrets When Resending the Same Code

Keeping the same code raises a practical question: if only a one-way verifier is stored, where does the server get the code to resend?

Choose one of two models:

- **Provider manages the code:** the application stores the provider's challenge ID and calls its resend API. The application still enforces its own limits, purpose bindings, and flow state.
- **Application manages the code:** store the verifier tag and keep a separate encrypted delivery payload only as long as needed. The delivery worker has decryption permission; data is deleted once the challenge ends or expires per retention policy.

Six-digit codes have a small space. Storing `SHA-256(otp)` alone does not defend against offline brute-forcing if leaked. A short-code design can use HMAC with a separately managed secret key over a structured encoding containing challenge, purpose, version, and code. Protect keys, support key versioning, and compare tags in a way that avoids timing leaks.

HMAC does not provide the original code for resending, so it does not replace an encrypted payload. Conversely, encrypting the payload does not replace online guessing limits. The two mechanisms solve different needs.

Do not log OTPs, decrypted payloads, flow tokens, or cookies into logs, traces, URL parameters, or UI analytics. Access to dead-letter queues and backups must also be treated as secret access if payloads remain stored there.

## 12. API and User Experience

An illustrative resend request:

```http
POST /account-recovery/flows/{flowId}/otp/resend
Content-Type: application/json
Idempotency-Key: 4b37c90b-3b73-4b8d-98dd-11f8ed4fb262

{
  "challengeId": "opaque-challenge-reference"
}
```

The body must not accept arbitrary phone numbers or email addresses. The destination is read from the challenge and validated against current records. Switching to another registered channel is a separate operation governed by issuance policy; never edit the destination during a resend.

An accepted response can use `202 Accepted` with the message "Request received." This status does not assert the message reached the device. In contexts permitted to show details, return:

```json
{
  "status": "ACCEPTED",
  "message": "Your code send request has been received.",
  "nextSendAllowedAt": "2026-11-23T03:01:00Z",
  "expiresAt": "2026-11-23T03:05:00Z"
}
```

If requested too early, return `429 Too Many Requests` and `Retry-After`, while ensuring the response contract still does not disclose account existence. Wait times are computed by the server; the UI only renders and updates them upon receiving fresh responses.

User messaging should explain:

- How long to wait before the next resend.
- Whether the code stayed the same or changed after resending.
- That resending does not restart the code's expiration timer.
- What to do if access to the receiving channel is lost.

Allow pasting and autofilling codes where appropriate, preserving leading `0` digits. Do not force users to click resend just because the app went to the background or the page reloaded. On expiration, display a clear path to start over instead of letting the resend button issue futile requests.

Twilio recommends retry cooldowns to reduce spam and cost, starting for example at one request every 30 seconds per phone number. The 30, 60, 120-second schedule in this lesson is one concrete illustrative choice. [Twilio: smart retry logic](https://www.twilio.com/docs/verify/developer-best-practices#use-smart-retry-logic-for-delivering-otps).

## 13. From Valid OTP to Recovery Grant

A valid code proves only the evidence the challenge was designed to collect. It does not automatically prove every condition needed to replace MFA or recover a lost passkey.

After consuming the code, the server should issue a short-lived continuation grant bound to the account, purpose, and flow. That grant authorizes only the approved step, such as resetting a password; it carries no permission to read account data or change arbitrary authentication factors.

If risk assessment requires additional evidence or waiting periods, resending must not bypass them. Losing access to the receiving channel must transition to a pre-designed recovery path—never let the caller supply a new address and use an OTP sent there to prove ownership of the old account.

Email can serve as a recovery delivery channel, yet that does not qualify it as an out-of-band authenticator meeting every requirement. NIST distinguishes confirmation or recovery codes sent by email from out-of-band authentication mechanisms; verify exact scope when citing the standard. [NIST SP 800-63B, Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band).

Only when recovery completes does the system apply credential-change policies, handle affected sessions and refresh tokens, send security notifications, and route the user through the appropriate login flow. A resend click alone never triggers those effects.

## 14. Walkthrough Example and Scenarios to Verify

Lan lost her password but still controls her registered recovery phone number. The system permits using an OTP as proof for the current step and creates challenge `C1` at `10:00:00`.

| Time | Event | Expected outcome |
| --- | --- | --- |
| `10:00:00` | Initial send recorded | `sendCount = 1`, expires `10:05:00`, wait until `10:00:30` |
| `10:00:10` | Lan clicks resend | Rate-limited; no send job created, send count unchanged |
| `10:00:30` | Valid resend with key `K2` | `sendCount = 2`, same code, wait until `10:01:30` |
| `10:00:31` | Client retries `K2` after dropped response | Returns cached result; does not increment counter or create new send |
| `10:00:40` | Two messages arrive out of order | Same code; expiration remains `10:05:00` |
| `10:01:00` | Lan enters one wrong code | Wrong-verification counter increments; send counter unchanged |
| `10:01:30` | Another valid resend | `sendCount = 3`; prior wrong attempt remains counted |
| `10:01:50` | Lan enters valid code | Challenge consumed once; grant issued for next recovery step |
| `10:01:51` | Resend arrives after verification | Rejected; later delivery callbacks cannot reactivate the code |

The scenarios below verify the design, especially across boundaries between the API, state store, and provider:

| Scenario | Property to preserve |
| --- | --- |
| Two instances receive two new keys right as cooldown ends | Only one send is recorded; the other sees the new cooldown |
| Replaying the same idempotency key | Does not increment counters or enqueue another send job |
| Reusing the same key with a different challenge | Rejected due to fingerprint mismatch |
| Exhausting wrong entries then requesting resend | Does not restore guesses or return challenge to `ACTIVE` |
| Creating multiple flows or switching channels | Aggregate budgets are still enforced |
| Validating code at `now == expiresAt` | Rejected per expiration rule `now >= expiresAt` |
| Provider times out, then delivered callback arrives | Does not refund quota twice or auto-generate a new code |
| Queue processes job after challenge expired | Unsent job is skipped; code is not revived |
| Resend runs concurrently with valid verification | No extra recovery grant created; challenge consumed once |
| Old callback arrives after challenge ends | Updates only valid delivery state |
| Existing vs. non-existing account | No reliable public difference enabling enumeration |
| Attacker exhausts send quota | Existing login sessions and current password are not automatically revoked |

Monitor accepted requests, throttled requests, timeouts, delivery latency, verification rates by send count, and cost per route. Use pseudonymous identifiers or masked data; never put OTPs or full destination addresses into logs. These signals help tune cooldowns and detect abuse while preserving recovery verification boundaries.
