# Testing OTP Replay and Concurrent Verification on the Same Challenge

## 1. The Security Property to Prove

An OTP is called "one-time" not because the code looks random or expires quickly, but because **one successful verification must never allow reusing the same proof** within the scope required by the protocol. Two concurrent requests, multiple application instances, mobile network retries, or duplicate webhooks can bypass a non-atomic "read state then write state" check.

This lesson guides testing replay resistance for HOTP/TOTP/challenge-issued OTPs, race conditions, atomic consumption, session binding, idempotency, and clock effects. Test only in a lab with synthetic accounts and secrets; never guess codes on real users or attack live services.

## 2. Distinguishing Two Kinds of Uniqueness

**Challenge uniqueness:** OTPs sent via email/SMS or server-issued codes bind to a challenge ID, account, session, action, and TTL; once verified successfully, the challenge transitions to consumed. **TOTP value uniqueness:** the same TOTP code can be generated within one time step for a given secret; multiple requests submitting the same code inside a valid window must not automatically yield multiple successful authentications if the system requires per-time-step replay protection.

For HOTP, the counter is synchronized and securely incremented upon verification. For TOTP, record the accepted time-step or replay state alongside clock-skew acceptance policy. The two problems have distinct implementations; never treat TTL as the sole mechanism preventing replay.

A second HTTP 200 response caused by **returning the same idempotent result already validly produced** may be acceptable depending on design, yet must never mint extra tokens, elevate privileges, or consume the challenge a second time. Distinguish "duplicate transport response" from "second authentication success."

## 3. Threat Model and Invariants

Scenarios to test:
- Attacker learns an OTP via phishing and resubmits it within the TTL.
- User device taps verify twice due to a slow network.
- Two API workers verify the same challenge on two different nodes.
- Automatic retry after committing consumed state when the response was lost.
- System clocks drift and TOTP windows overlap.
- Session A submits a valid code for session B or account B.
- DB/Redis fails between the verify step and session issuance.

Key invariant: **a single proof is consumed exactly once**, never issues two independent sessions from one challenge when policy forbids it, limits attempts, and checks identity + purpose + session + TTL. Atomicity must live in a shared authoritative state store, not merely in a local process lock.

## 4. Broken Pattern vs. Correct State Pattern

Broken pattern:

~~~text
record = db.find(challengeId)
if record.status == PENDING and verifyOtp(input):
    db.updateStatus(challengeId, CONSUMED)
    issueSession()
~~~

Two requests can both read PENDING before either writes CONSUMED. An in-process lock on one server fails when multiple replicas exist.

A tighter design uses a conditional update within the same logical transaction accepting the challenge:

~~~sql
UPDATE mfa_challenge
SET status = 'CONSUMED', consumed_at = :now
WHERE id = :challenge_id
  AND user_id = :user_id
  AND session_id = :session_id
  AND purpose = :purpose
  AND status = 'PENDING'
  AND expires_at > :now;
-- Only the request updating exactly one row proceeds to grant privileges.
~~~

This SQL illustrates only the compare-and-set principle. Real systems must account for transaction isolation, token/session bindings, partial failure states, idempotent retries, and where results are stored. If the DB commits yet token issuance fails, maintain an explicit state machine and safe recovery; never "reset consumed" in a way that allows reusing the code.

For TOTP, the replay table keyed by user/authenticator and accepted time step must update atomically. When previous/next time steps are allowed, track specifically which steps were used; do not simply save "lastOTPString," which breaks on coincidental code collisions or secret changes.

## 5. Designing Concurrency Tests

Build fixtures with a synthetic account, fresh challenge, pre-computed valid code, and two distinct sessions. Use a barrier so dozens of concurrent threads fire verify requests simultaneously, repeating across multiple instances and clean DB initializations. Assert not only response codes, but also consumed record counts, newly issued tokens/sessions, audit events, and commit timestamps.

Example harness pseudocode:

~~~text
challenge = createChallenge(userA, sessionA, action="login")
code = testProvider.getValidCode(challenge)
barrier = Barrier(20)

results = parallel(20, () => {
    barrier.wait()
    return verify(challenge.id, userA, sessionA, code)
})

assert countNewlyGranted(results) == 1
assert db.challenge(challenge.id).status == "CONSUMED"
assert countDistinctAuthEvents(challenge.id, "new_success") == 1
assert retryWithSameProof(challenge).doesNotGrantNewSession()
~~~

The single-grant condition applies to systems with single-use challenge consumption policies. If the API uses an idempotency key returning the prior result, verify duplicate responses grant no additional privileges. Also test two requests with different idempotency keys.

## 6. Required Test Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| R01 | Same OTP, submitted twice sequentially | Only the first attempt consumes successfully |
| R02 | Same challenge, 20 parallel requests | Single transition PENDING -> CONSUMED |
| R03 | Two replicas, shared DB | No double grants across instances |
| R04 | Replay after TTL | Rejected even if unconsumed |
| R05 | Valid OTP for wrong user | Rejected without revealing user existence |
| R06 | Valid OTP for wrong session/action | Rejected; challenge not misbound |
| R07 | User enters wrong code repeatedly | Rate limit and lockout policies apply consistently |
| R08 | DB error after verify before grant | Fail closed, safe recovery state/evidence |
| R09 | TOTP clock skew within window | Clear skew policy; used time step not re-accepted |
| R10 | Old HOTP counter after sync | Re-submission of used counter rejected |
| R11 | Duplicate callback from retry | Does not emit multiple independent MFA-success privileges |
| R12 | Two distinct challenges for same user | No cross-consumption; per-session policy enforced |

Do not use "all requests returned 200" as a PASS criterion. Record exact issued session counts and post-test assurance state.

## 7. Deep Testing for TOTP and HOTP

**TOTP:** verify epoch, time step, and skew tolerance; simulate two nodes with clock offsets, OS clock shifts, restarts, and submissions straddling step boundaries. Check both code validity and post-success uniqueness. A timestamp alone does not mean every OTP with the same digits is the same proof; checks must bind to authenticator identity and time step.

**HOTP:** verify current counter, bounded look-ahead window, resynchronization procedure, and concurrent requests with the same counter. Uniqueness depends on atomic counter updates. Test both newly rotated secrets and revoked secrets; old secrets must never continue authenticating merely because a replica cache is stale.

**Server-issued OTPs:** if a provider switches delivery from SMS to email on the same challenge, policy must define whether the old code remains valid. Do not accept all previously issued codes simultaneously just because "the user might not have received one."

## 8. Distributed Failure and Recovery Testing

Inject faults at boundaries: before commit, after commit before response, after response before async audit, between replica A/B, after cache invalidation, and on duplicate callback queues. Prove:
- Authoritative source of truth for consumed state is shared consistently.
- Caches never make authorization decisions contradicting the DB.
- Retries can only retrieve the prior outcome or start a new challenge per policy, never resurrect a used challenge.
- Audits include correlation IDs and log no raw OTPs or secrets.
- Distributed rate limits do not reset when hitting a different replica.

If using outbox/event-driven flows, test consumer idempotency by event/challenge ID. Successful notification delivery does not equal successful authentication.

## 9. Evidence and Acceptance

Test results must retain concurrency parameters, instance count, TTL/skew configuration, DB isolation level, synthetic fixture IDs, response results, consumed record count, issued token count, audit traces, and latencies. Never store real user OTPs; keep lab fixture codes only for the lifetime of the test.

The PASS gate requires repeatable race tests with zero double-grants, scoped replay rejections, intact user/session/purpose bindings, and safe distributed failure handling. One 20-thread run is not absolute proof; supplement with property-based/fuzz testing and integrate into CI for any changes touching the challenge store.

## 10. Exercises

1. Write a state machine for PENDING -> CONSUMED/EXPIRED/REVOKED and identify which transitions may execute only once.
2. Explain why a mutex inside a single pod does not prevent double-consumption across two different pods.
3. Design tests on both sides of the 30-second TOTP boundary, including permitted skew, and replaying an already-consumed time step.
4. Build a failure-mode table when a transaction commits yet the HTTP response is lost; describe safe retry mechanics.
5. Test whether one successful TOTP could inadvertently elevate assurance for two distinct sessions.

**Principle to remember:** "One-time OTP" is a server-side commitment about state management and authentication boundaries, not an intrinsic property of a six-digit string.
