# One-Time Password Verification in Account Recovery

In the **OTP Recovery** chapter, **One time password verification** is the step where the server validates a user-supplied code and decides whether to record recovery evidence. In **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, this step supports regaining access when a user loses a password, MFA, passkey, or authentication device.

A matching code is only one condition. The server must also verify which account and request the code belongs to, which action it serves, whether it is still valid, whether it exceeds attempt budgets, and whether it has already been consumed. After verification, the system may grant only the permissions permitted by recovery policy.

This lesson primarily uses **random codes issued by the server for a challenge and delivered via an eligible channel**. A challenge is a record representing one request to prove control of a channel. HOTP, TOTP, and pre-stored recovery codes require distinct verification rules; never replace them with the same string comparison.

Limits such as eight digits, five attempts, or a five-minute lifetime in this lesson are design examples, not mandatory configurations or compliance claims.

## 1. Separate Code Verification, Evidence Recording, and Permission Granting

These three outcomes carry different meanings:

| Outcome | What the server has confirmed | What is not automatically permitted |
|---|---|---|
| Code matches | Input produces the challenge's expected verification value | Bypassing expiration, state, or attempt limits |
| Challenge consumed | Code accepted in the exact context, once, per policy | Automatically removing MFA or registering a new passkey |
| Policy allows next step | Evidence set and risk meet requirements for the specific action | Using this permission across every account API |

For example, an OTP sent to a registered email can establish evidence that the presenter can receive mail at that channel. It does not by itself prove legal identity of the presenter, nor prove the mailbox is uncompromised.

If a user loses all passkeys, permission to register a replacement passkey must come from recovery policy. "Email verified successfully" must never silently turn into permission to replace every authentication factor.

NIST distinguishes recovery methods and sets requirements based on the account's assurance level. You cannot assume a single email code is always sufficient for MFA recovery. See the **Account Recovery** section of [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

## 2. Input Contract and Trust Boundaries

An illustrative API might receive:

```http
POST /recovery/requests/{requestId}/otp/verify
Content-Type: application/json
Cache-Control: no-store

{
  "challengeId": "opaque-challenge-reference",
  "code": "00421937"
}
```

This is an illustrative contract. Server responses also need appropriate no-cache headers; a client-sent header does not substitute for response configuration.

The server may establish a dedicated recovery context, such as a short-lived recovery session protected by a secret cookie. This context authorizes participation only in that specific recovery journey. Because the user has lost credentials, you cannot assume they already hold a full login session.

| Data | Authoritative source | Verification rule |
|---|---|---|
| Entered OTP | Client | Only a candidate to validate |
| Request ID, challenge ID | Client-submitted references | Must be looked up and relationship-checked server-side |
| Tenant and account | Persisted records and authenticated tenant context | Never use client-editable fields to redirect recovery target |
| Purpose | Server-created recovery request | A password-reset code carries no permission to recover MFA |
| Delivery channel and channel version | Channel profile and server-side policy | A new email in the payload never replaces the challenge's channel |
| Time, expiration, attempts | Authoritative state and clock | Never trust browser clocks or counters |
| Satisfied evidence | Server-side evidence store | Never accept `verified: true` from the client |

Never look up an account solely by the OTP string. Two challenges for two people can coincidentally share the same numeric code. A code has meaning only within a selected, verified context.

An unpredictable challenge ID hinders reference enumeration but does not replace the OTP or recovery context authorization. Conversely, a valid OTP must never bypass access checks for a request outside the current context.

If the workflow needs to move to another device, design a dedicated handoff contract and binding. Never drop context checks merely to accommodate opening an email on a different device.

For cookie-authenticated browsers, protect state-changing operations against CSRF per application design. Body size limits, data-type validation, and rate limiting must execute before expensive work.

## 3. A State Model That Enforces Single Use

A minimal model for the example:

```text
RecoveryRequest
  id, tenant_id, account_id, purpose
  context_binding
  state, expires_at
  active_generation
  policy_version

OtpChallenge
  id, recovery_request_id
  channel_record_id, channel_version
  generation, verifier_key_version, verifier_tag
  state, expires_at
  failed_attempts, max_failed_attempts
  consumed_at

RecoveryBudget
  account_id, purpose, window_id
  failed_attempts, max_failed_attempts

RecoveryEvidence
  id, recovery_request_id, challenge_id
  kind, verified_at, expires_at
  policy_version
```

This is an illustrative model, not a mandatory schema. Multi-tenant systems must include tenant in keys and relationships accordingly. If account or purpose are denormalized into the challenge, ensure they match the parent request.

Challenge states can be:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CONSUMED: Valid code and all conditions met
    ACTIVE --> BLOCKED: Failed attempt limit reached
    ACTIVE --> REVOKED: Revoked or superseded
    ACTIVE --> EXPIRED: Expired
```

Expiration can be derived from `expires_at` rather than waiting for a state-transition job. Even if the database still stores `ACTIVE`, the verifier must reject once the deadline is reached.

`CONSUMED` is a terminal state of the challenge. Never revert it to `ACTIVE` when the user refreshes the page, a request times out, or the system resends a notification.

Evidence and recovery grants also carry their own expirations. Never set `verified=true` permanently on an account just because one challenge once succeeded.

## 4. Validate Format and Time Before Accepting

An OTP is a string. Under an eight-ASCII-digit contract, `00421937` is syntactically valid, whereas `421937` is not the same representation. Never parse as an integer and left-pad zeros to "fix" input.

An illustrative Java format validator:

```java
public final class OtpInput {
    private OtpInput() {}

    public static boolean isEightAsciiDigits(String code) {
        if (code == null || code.length() != 8) {
            return false;
        }
        for (int i = 0; i < code.length(); i++) {
            char ch = code.charAt(i);
            if (ch < '0' || ch > '9') {
                return false;
            }
        }
        return true;
    }
}
```

If the product allows spaces or grouping separators during input, publish one canonical normalization rule and apply it uniformly across UI, API, and verifier. Never silently accept arbitrary Unicode characters that look like digits.

Rejecting malformed input does not mean allowing unlimited malformed submissions. Such requests must still face endpoint abuse controls. Policy must define when they also count toward a validly resolved request's budget.

The time rule in this example is:

```text
accepted only if:
    authoritative_now < request.expires_at
    authoritative_now < challenge.expires_at
```

At the exact deadline, the code is no longer accepted. Neither when the user clicked submit nor when the email arrived governs validity.

Never take time from the client. Across multiple nodes, standardize the time source and monitor drift. Inside a transaction that may wait long for locks, never use a timestamp captured before waiting to conclude the code is "still valid."

Explicitly define the linearization point for the verification decision: state and time must be valid at the consumption decision. A network response delayed after commit does not retroactively fail the outcome.

## 5. Compare Verification Values Without Storing Raw Codes

For short random codes, storing `SHA-256(otp)` or even a salted hash still carries exhaustive search risk if the database is read. Salting does not turn an eight-digit space into a large secret space.

One design option stores an HMAC tag with a key managed by a security component outside the challenge table:

```text
candidate_tag = HMAC-SHA-256(
    verifier_key_for(stored_key_version),
    canonical_encode(
        format_version,
        stored_tenant_id,
        stored_account_id,
        stored_request_id,
        stored_challenge_id,
        stored_purpose,
        stored_generation,
        submitted_otp
    )
)

match = secret_compare(stored_verifier_tag, candidate_tag)
```

Context fields come from server-validated records. `canonical_encode` must unambiguously delimit fields, such as per-field length prefixing, to prevent ambiguous concatenations.

Use the exact same algorithm, key version, and encoding as at issuance. Never loop through all key versions, challenges, or purposes hunting for a match.

Missing keys, malformed tags, or unsupported algorithm versions are operational or data errors. Never treat them as successful verification; nor should they necessarily be reported as "user entered wrong code."

In Java, once the HMAC component produces two full 32-byte SHA-256 tags, compare them as follows:

```java
import java.security.MessageDigest;

public final class OtpTagComparison {
    private static final int TAG_BYTES = 32;

    private OtpTagComparison() {}

    public static boolean matches(byte[] storedTag, byte[] candidateTag) {
        if (storedTag == null || candidateTag == null
                || storedTag.length != TAG_BYTES
                || candidateTag.length != TAG_BYTES) {
            throw new IllegalStateException("Invalid verifier tag");
        }
        return MessageDigest.isEqual(storedTag, candidateTag);
    }
}
```

This snippet illustrates tag comparison only, not full challenge verification. The [Java MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)) documentation describes its comparison behavior and timing characteristics. Fixed-length tags help limit input-length differences at this step.

Do not infer that the entire endpoint has uniform response timing. Account lookups, format errors, database locks, and external calls can still create timing differences. Control information leakage across the whole processing path.

Never log OTPs, verifier tags, HMAC keys, or verification request bodies. Tags are not required observability data. Key separation from the database helps only within its threat model; if both keys and data are leaked, codes can still be brute-forced.

## 6. Attempt Budgets Must Persist Across Requests and Nodes

For a code chosen uniformly from `N` values and `q` distinct guesses against a fixed code, the guessing probability is `q/N` when `q <= N`.

For example, an eight-digit code has `N = 100,000,000`. Five guesses against one code have probability `5/100,000,000 = 0.000005%`. This calculation excludes channel compromise, phishing, or an attacker requesting many additional challenges.

Allowing five attempts per challenge while allowing unlimited challenges leaves total guessing opportunities unbounded at five. If the verifier accepts any code among multiple open challenges, the set of acceptable values also grows.

Control layers can be coordinated together:

| Scope | Goal | Pitfalls to avoid |
|---|---|---|
| Challenge | Block repeated guesses on a single code | Never reset counters merely on page refresh |
| Recovery request | Bound the entire journey | Never extend request lifetime indefinitely on code resends |
| Account and purpose | Block opening many requests for fresh attempts | Never store counters solely inside a single request |
| Source, device, or abuse signals | Curb automation and load | Never rely solely on IP |
| Service-wide or tenant | Protect resources and detect campaigns | Never rely on one global threshold for all traffic |

Safe counters must update atomically within their scope. Two threads must never both read "one attempt remaining" and both proceed. For budgets in the same database, lock related records in a consistent order. For external rate limiters, define atomic reservation rules and clear behavior when unavailable.

Distinguish total endpoint requests, code comparisons, and failed comparisons. They may carry different limits. In the example below, `failed_attempts` increments only when an allowed comparison fails to match; the endpoint still maintains separate controls for all traffic.

Never permanently lock login on an account solely because an anonymous caller submitted many wrong codes. You can block the challenge, apply cooldowns, or require another recovery method per policy. Balance brute-force resistance against the risk of an attacker locking legitimate users out of recovery.

## 7. Verify and Consume Within One Atomic Decision

An error-prone approach is:

```text
read challenge
if code matches and not consumed:
    create recovery permission
    mark challenge consumed
```

Two concurrent requests can both read `not consumed` and both mint permissions. Having each line "check" does not eliminate the race between read and write.

An illustrative flow using a transaction and row locking:

```text
validate transport, body size and OTP format
apply endpoint rate limits
resolve and validate the recovery context and tenant

begin transaction
    lock account-purpose budget, recovery request, then challenge
        using the same lock order as issuance and revocation

    require challenge belongs to this request
    require request belongs to this context and tenant
    require stored account and purpose bindings are consistent

    require request and challenge are active
    require generation and channel eligibility are still acceptable
    require all verification budgets permit a comparison

    compute candidate tag with the stored key version and context
    compare candidate tag with the stored tag

    decision_time = authoritative time obtained after lock waits
    require decision_time is before both expiry deadlines

    if tags do not match:
        increment challenge failed_attempts
        increment request/account-purpose failure budgets
        block the challenge if its failure limit is reached
        persist a secret-free failure audit event
        commit
        return a safe verification failure

    conditionally transition challenge from ACTIVE to CONSUMED
    require exactly one row transitioned

    insert scoped recovery evidence with a unique challenge reference
    persist the successful operation result for this context
    append a secret-free success audit event
commit

return the allowed next step after successful commit
```

This is invariant-oriented pseudocode, not a framework-integrated implementation. Failing checks must route to rejection or appropriate operational error paths, never falling through to the success branch. Never treat results as accepted before commit.

Lock ordering must be consistent across verification, reissuance, revocation, and request completion. If only the verifier locks the request while reissuance updates generation without following the same mechanism, the verifier might still consume a code that was just superseded.

Never send emails or call SMS providers while holding locks. Side effects must be durably recorded and executed outside the transaction, such as via an outbox. Tag computation must also avoid holding locks across slow network calls without a handling strategy.

### 7.1. Failed Attempts Must Be Committed

In many frameworks, throwing an exception triggers a transaction rollback. That pattern fails to protect attempt counts:

```text
begin transaction
    increment failed_attempts
    throw InvalidOtpException
rollback
```

Persist business failure outcomes in a committed transaction. Return a result value from the transaction function and map it to an HTTP response outside. Do not throw an exception that causes the framework to roll back counter updates.

If incrementing the counter fails, do not keep accepting comparisons as though budget had been recorded. Enforce controlled failure behavior; never silently bypass limits by default.

### 7.2. Evidence Must Not Be Decoupled from Consumed State

If marking `CONSUMED` succeeds and saving evidence fails, the user may lose their code without being able to proceed. If saving evidence succeeds and consuming fails, the same code can generate additional evidence.

When both reside in one database, placing both mutations in the same transaction is straightforward to reason about. A unique constraint on `RecoveryEvidence.challenge_id` adds defense against creating multiple evidence records from one challenge, though it does not replace permission, expiration, and state checks.

An example conditional update for consumption:

```sql
UPDATE recovery_otp_challenge
SET state = 'CONSUMED',
    consumed_at = :decision_time
WHERE id = :challenge_id
  AND recovery_request_id = :request_id
  AND generation = :expected_generation
  AND state = 'ACTIVE'
  AND expires_at > :decision_time
  AND failed_attempts < max_failed_attempts;
```

This statement uses server-determined parameters. It must run inside a transaction that has already checked and protected the parent request, context, channel, and budgets; it is not a standalone verifier. Proceed only if exactly one row is updated.

If choosing optimistic concurrency instead of locks, include versions and relevant conditions in the write predicate. On conflict, never return success based on a stale read. Both the wrong-attempt increment branch and the valid-consumption branch must be protected.

## 8. Multiple Nodes, Caches, and Consistency

Java's `synchronized` coordinates only threads sharing the same object inside one JVM. It does not prevent node B from verifying concurrently with node A.

The verifier needs coordination enforceable across every node authorized to accept codes:

- Database transactions with locks or conditional updates, alongside appropriate data constraints.
- A state store supporting atomic operations strong enough to enforce the chosen invariants.
- A distributed design with clear decision ownership and recovery rules when steps fail mid-flight.

Never read `ACTIVE` from a stale replica or cache and treat it as the final basis for granting permission. Caches may assist reads, but consumption decisions must be verified at the current authoritative source.

If an OTP is consumed in Redis while evidence is written to a separate database, the two actions are not atomic just because both are fast. Handle cases where consumption succeeds but saving evidence fails, or retries occur after dropped responses. A simpler design keeps decision state and evidence within the same transaction boundary, using caches only in a supporting role.

Restoring a database from backup can also revert consumed state back to unused. Recovery plans must address invalidating open challenges or using an authoritative epoch marker so old secrets are never resurrected. Cache TTLs do not substitute for this plan.

When it is uncertain whether a challenge remains valid or was already consumed, never grant permissions on an optimistic assumption. Guide the user to resume from known durable state or start a new request per policy.

## 9. Resending, Timeouts, and Retries Are Distinct Cases

| Event | Handling in illustrative design |
|---|---|
| User submits the same form again due to slow network | Do not create a second independent evidence record |
| Successful response dropped after commit | Keep consumed state; allow recovering the result in the exact context if contract permits |
| Worker redelivers the same message | Do not auto-generate a new OTP or reset attempts |
| User requests a new code | Pass through reissue, generation, revocation, and rate-limit policies |
| Old code arrives late after replacement | Do not accept merely because the user just read it |
| Service restarts | Do not clear counters or revive consumed challenges |

An idempotency key can identify a repeated operation. However, that key is not proof of account ownership. Never return a recovery grant to anyone merely knowing a challenge ID or an idempotency key.

If supporting replay of a successful result, bind the stored result to the exact recovery context and request. Returning the status of the same operation must not create a new verification, extend evidence lifetime, or issue extra independent grants.

Never store raw OTPs in idempotency records. An unkeyed hash of a short OTP also creates brute-forceable data if leaked. Store only the minimum data needed by the retry contract, protected appropriately.

When policy accepts only the latest generation, a race between reissuance and verification must have a well-defined ordering of outcomes:

```text
Reissuance wins first:
    old generation invalidated -> old code verification rejected.

Verification wins first:
    evidence recorded -> reissuance must inspect new request state and avoid reopening completed steps.
```

Never let reissuance run on a stale snapshot and reopen an already completed step. Failure budgets at the account or journey level also must not reset merely because generation changed.

Code-replacement policies must account for attackers repeatedly requesting codes to cancel the legitimate user's code. Resend rate limits and context binding are part of anti-abuse design, not limited to the check endpoint alone.

## 10. HOTP and TOTP Require Dedicated Verifiers

For HOTP, the server validates codes against a counter and bounded look-ahead window. Upon success, update counter state safely. For TOTP, the time window and accepted skew must be finite. RFC 6238 requires not accepting an OTP again after it has been verified successfully within that time step. See [RFC 6238, Sections 5.2 and 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2).

When integrating, do not simply call a function returning `true` if the code matches the current step while ignoring anti-replay state. Usage tracking must be scoped appropriately to the authenticator and updated atomically across all relevant verification endpoints, rather than stored solely on one recovery request.

A library can check TOTP math, yet it does not own the product's database, budgets, and policies. Know clearly which responsibilities belong to the library and which belong to the service.

If a user lost their TOTP device, do not make entering a code from that device the sole recovery route. Provide an available method approved by policy.

Do not treat HOTP/TOTP and email OTP as interchangeable labels for the same kind of proof. NIST also does not treat manually entered OTPs as phishing-resistant; a short expiration does not prevent real-time relay attacks. See the **Phishing Resistance** section of [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing-resistance).

## 11. Feedback and Observability Without Leaking Secrets

Distinguish sufficiently detailed internal outcomes from context-appropriate external information:

| Internal outcome | Applicable external behavior |
|---|---|
| Wrong code, missing challenge, already consumed, or wrong context | Contract-defined verification failure notice |
| Expired within an authorized context | Guide user to request a new code if revealing status is permitted by policy |
| Budget exhausted | Enforce cooldown or alternate method; accept no further attempts over limit |
| Verification key or state store failure | Temporarily unable to process; never accept via shortcut |
| Commit succeeded | Return the permitted next step; never automatically return a full login token |

Not every error must share the same HTTP status. What matters is that the contract does not leak account existence, private recovery channels, or brute-force-assisting details beyond what the caller is authorized to know.

OWASP recommends preventing account enumeration and applying abuse controls on forgot-password flows. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). When designing the verification endpoint, extend that review to error messages, timing differences, and how the application resolves challenges.

Size limits and attempt limits help avoid sleeping requests to fabricate "equal response times." Queries and cryptographic operations should be reasonably bounded in cost; do not rely on arbitrary delays as the sole defense against information leaks.

Audit logs may record:

```text
event_type: OTP_VERIFICATION_REJECTED
request_ref: internal-safe-reference
challenge_ref: internal-safe-reference
reason: ATTEMPT_BUDGET_EXHAUSTED
policy_version: recovery-policy-version
occurred_at: server-time
correlation_id: non-secret-trace-reference
```

Never log codes, tags, recovery grants, cookies, or full channel addresses. Internal references still require access controls and appropriate retention.

Monitor wrong-attempt rates, blocked challenges, consumption conflicts, commit errors, verification latency, and reissue counts. Use aggregate metrics; never place secrets or account identifiers in high-cardinality metric labels.

## 12. After a Valid OTP: Continue Recovery Under Restricted Grants

Once evidence is recorded, the policy engine can decide:

```text
EMAIL_CONTROL_CONFIRMED
    -> require additional evidence for RECOVER_MFA

EMAIL_CONTROL_CONFIRMED + eligible additional evidence
    -> permit setting up a replacement factor

Evidence expired or risk exceeds threshold
    -> disallow continuing under old grant
```

These names illustrate business states. They do not imply any two random pieces of evidence suffice; two codes sent to the same mailbox may depend on a single compromised channel.

When issuing a recovery grant, bind it to the account, request, purpose, operation scope, and expiration. Only code that verifies the grant may execute the next step. A client-asserted `otpVerified=true` claim has no validity.

At the moment of changing a password, removing a lost factor, or registering a new passkey, the server must re-verify the grant and current conditions—never rely on the UI having previously shown a green checkmark.

For instance, recovery-channel changes, detected account compromise, or request revocation after verification can invalidate earlier grants. Policy must specify which events cancel evidence or require re-evaluation.

Completing a credential change also requires handling sessions and refresh tokens per policy and sending security notifications over appropriate channels. Consuming an OTP does not automatically revoke old sessions, and verification endpoints should not default to issuing full login sessions.

## 13. End-to-End Scenario and Behaviors to Verify

Lan loses the phone holding her MFA app but retains access to her configured email. The system creates request `R`, challenge `C`, generation `g`, with at most five failed attempts. Another person who knows Lan's email also tries to guess the code.

1. Anonymous requests or malformed inputs hit endpoint rate limits; they cannot retarget `C`'s account.
2. Validly formed wrong comparisons update `C`'s counter and broader scope budgets durably.
3. If Lan and a duplicate submission send the valid code concurrently, only one transaction consumes `C` and records evidence.
4. If the response to Lan is dropped, the system keeps the committed evidence; a retry does not revert `C` to unused.
5. Policy receives the email evidence and requires additional conditions before permitting MFA replacement.
6. When authorized to finish, the MFA replacement step verifies the current grant and handles old factors and sessions per policy.

If an attacker has already compromised Lan's mailbox, the verifier may pass every check while the code presenter is the attacker. Therefore, recovery-channel quality and evidence policy determine the assurance boundary of the entire flow.

The table below lists behavioral verification requirements for implementation, not test results run inside this lesson:

| Scenario | Required outcome |
|---|---|
| Code with leading zeros | Preserves string and verifies per exact contract |
| Code containing disallowed characters | Consistently rejected; still subject to abuse controls |
| Valid code for wrong request, tenant, or purpose | Does not record evidence |
| Two independent challenges share the same code string | No cross-account verification |
| Valid code at exact expiration instant | Rejected per chosen boundary rule |
| Request waits on lock until expired | Does not use stale time to accept |
| Multiple requests submit the same valid code | Only one new consumption; no duplicate grants |
| Two wrong attempts when one attempt remains | Does not exceed budget via stale state read |
| Framework handles wrong code with failure result | Incremented counter still commits |
| Evidence write fails before commit | Leaves no orphan consumption in same-transaction design |
| Response dropped after commit | Does not undo consumed state |
| Reissuance runs concurrently with verification | Outcome follows a valid serialization; invalidated generation rejected |
| Requesting many new challenges | Does not clear broader anti-guessing budgets |
| Reading stale cache or replica | Final decision blocked by authoritative state |
| HMAC key unavailable | Never falls back to weak comparison or skips checks |
| Valid OTP yet missing evidence for MFA replacement | Records evidence only; does not yet permit MFA replacement |
| Grant expired before execution | Rejects action even though OTP was once valid |
| Operational logs, traces, and error reports | Capture no verification secrets |
| Restoring data from backup | Never accidentally reenables old challenges |

A verifier can be evaluated by one question: **after any network failures, retries, and concurrent races, can you trace accurately which evidence was created, for which account, from which challenge, and under which grant?** The answer must rest on committed state and server-side constraints.
