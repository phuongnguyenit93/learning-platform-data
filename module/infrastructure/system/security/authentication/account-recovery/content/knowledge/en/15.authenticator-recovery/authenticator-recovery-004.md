# Recovering Authentication Capability With Counter-Based Codes

In the **Authenticator Recovery** chapter, **Counter based code recovery** addresses troubleshooting authenticators that generate codes using a counter, typically HOTP. In **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, resynchronizing a still-usable authenticator must be distinguished from recovering an account when the authenticator is lost or its secret is compromised.

These two tasks have different security boundaries. Resynchronization lets the server and device keep using the same code sequence. Account recovery must decide who is permitted to replace the authentication factor and handle existing access privileges.

This lesson uses illustrative window sizes, attempt counts, and states. They are not mandatory configurations for every product.

## 1. Identify the Exact Incident Type Before Handling

| Scenario | Actual Issue | Handling Direction |
|---|---|---|
| Device still works but user pressed generate multiple times | Device counter moved ahead of server | Verify within a finite window or perform controlled resynchronization |
| Codes from app backup are no longer accepted | Counter or credential copy may be stale | Check state; do not roll back server counter to accept old codes |
| No device remains, no authorized backup exists | Cannot use current HOTP factor | Go through another recovery method and enroll a replacement factor |
| Seed may have been copied | Long-term secret is no longer trustworthy | Revoke or replace credential via authorized workflow |
| Server restored an old database | Replay-prevention state may have rolled back | Restore authoritative state or invalidate affected credentials |
| Wrong code type, wrong account, or wrong algorithm | Credential selection or configuration error | Fix the actual cause; do not arbitrarily widen the window |

A single mismatched code is not enough to conclude the device lost synchronization. The user may be entering a TOTP into an HOTP field, selecting the wrong account in the app, or using a revoked credential.

Do not start with an action to "reset counter to 0." When the key has not changed, returning to old counter values can bring previously used codes back into the accepted range.

## 2. HOTP Operates by Counter, Not by Clock

HOTP generates codes from a shared secret key `K` and counter `C`. RFC 4226 describes the algorithm along with attempt-limiting and counter-synchronization mechanisms. See [RFC 4226](https://www.rfc-editor.org/rfc/rfc4226.html).

General representation:

```text
HOTP(K, C) = decimal_code(
    dynamic_truncate(HMAC-SHA-1(K, encode_counter(C)))
)
```

The counter is fed into the calculation as an eight-byte binary value in the specified byte order; do not replace it with an arbitrary decimal string. Code length and parameters must be compatible between the device and verifier. In implementation, use a verified HOTP component rather than modifying the algorithm yourself.

In this lesson, conventions are:

- `C_T`: the counter the device will use for its next code generation.
- `C_S`: the smallest counter the server can still accept.
- When the device generates a code at `c`, the next generation advances to `c + 1`.
- When the server accepts at `c`, the server advances `C_S` to `c + 1`.

A specific device may describe the counter as "most recently used" rather than "next to use." Convert consistently; never mix the two conventions in code and operational documentation.

### 2.1. Why Do the Two Sides Drift Apart?

Suppose initially `C_T = C_S = 400`. The user presses the device seven times without submitting a code. The device has passed through `400..406`, while the server is still waiting from `400`. The next press generates a code at `407`.

The server does not know how many times the user pressed the device. If it only compares against the code at `400`, it will reject even though the user still holds the exact device and key.

Changing the phone's clock will not fix HOTP counter drift. Conversely, TOTP uses time as the changing factor, so it is not handled by advancing an event counter like this example.

### 2.2. HOTP Does Not Auto-Expire After Seconds

Pure HOTP carries no generation timestamp. If the counter has not been consumed or skipped, a leaked code can remain usable far longer than the designer anticipated.

Expirations on recovery requests or server-side evidence are still necessary, yet they do not automatically expire all unused HOTP codes system-wide. A new request must not be treated as proof that previously leaked codes lost their value.

Pre-stored recovery codes also differ from HOTP. Recovery codes are typically managed as individual secrets with used states; HOTP generates a sequence of codes from the same long-term key and counter state.

## 3. Verification Windows Must Be Finite With Clearly Defined Bounds

In the example, `W` is the **number of counter values examined**, including `C_S`:

```text
candidate counters = C_S, C_S + 1, ..., C_S + W - 1
```

If `C_S = 400` and `W = 5`, the server only checks `400..404`. The code at `404` is inside the window, while the code at `405` is outside.

If a code matches at `m` and verification is accepted, the new state is:

```text
C_S_new = m + 1
```

Do not merely increment the old counter by one. If accepting a code at `404` while changing `400 -> 401`, the server leaves skipped positions and the just-used position within the re-checkable range.

Nor should you set the counter to `m`, as doing so fails to remove the just-accepted position from the window.

### 3.1. Do Not Look Backward to Make Old Codes Valid

Within the same credential version, the server must not decrement `C_S` to accept a code from an old backup. A lagging device may need to be advanced via an authorized workflow or replaced; do not solve it by restoring an already-consumed code range.

If there are signs two copies share the same seed, counter synchronization cannot determine which copy belongs to the genuine user. Revocation and key replacement must be evaluated.

### 3.2. Widening the Window Increases the Accepted Code Set

Suppose codes have `d` digits, the server checks `W` positions, and an attacker has `q` attempts. When the probability is small and outputs are modeled as nearly random, a simple estimate is:

```text
P_success ≈ q × W / 10^d
```

This is an estimate for a guessing model, not the exact probability for every implementation. It does not account for seed leaks, phishing, or accumulating chances across multiple endpoints.

For example, with six-digit codes and five attempts:

| Positions Checked Per Attempt | Estimated Guessing Success Probability |
|---:|---:|
| 1 | 0.0005% |
| 5 | 0.0025% |
| 20 | 0.01% |

These values show why you should not open a huge window just to reduce support tickets. Window size also affects per-request HMAC cost and the risk of causing the server to do excessive work.

Limits must be set server-side; never accept uncontrolled window parameters from the client. Resynchronization endpoints must have their own appropriate budget and participate in credential-level or account-level limits.

## 4. Controlled Resynchronization While the Device Remains Available

When drift exceeds the normal window, there can be a dedicated resynchronization flow requiring multiple consecutive codes and additional policy conditions. RFC 4226 discusses using a sequence of codes to resynchronize in [Section 7.4](https://www.rfc-editor.org/rfc/rfc4226.html#section-7.4).

An illustrative design requires two consecutive codes:

```text
first_code  = HOTP(K, m)
second_code = HOTP(K, m + 1)
```

The server searches for a starting position `m` within the permitted range such that both codes match in exact order. Only after the entire sequence and all conditions pass does the server advance to:

```text
C_S_new = m + 2
```

Do not accept two codes at arbitrary positions. A pair matching at `m` and `m + 7` is not a consecutive sequence under this contract.

### 4.1. Example Resynchronizing From 400 to 409

Using the scenario above:

```text
Server waiting at:              C_S = 400
Normal window:                  5 positions, from 400 to 404
Device generates first code at: 407
Device generates second code at: 408
After accepting the pair:       C_S = 409
Token's next generation:        409
```

In the illustrative resync flow, up to 20 **starting positions** are allowed, i.e., `400..419`. Because each sequence has two codes, the last position evaluated may reach `420`. This counting method must be explicitly documented to avoid off-by-one errors or scanning past the intended limit.

These numbers only aid explanation. The resync window, sequence length, and attempt count must be chosen based on risk level, device capability, and operations.

### 4.2. Do Not Commit Half a Sequence

If the first code matches but the second code fails, do not partially update `C_S`. The flow must record one failure per policy and leave the authentication counter unchanged.

If you start by verifying the first code through the normal login endpoint and then ask for the second code, the first endpoint may have already consumed the code and mutated state. Design a dedicated sequence flow rather than stitching together two APIs with incompatible side effects.

If persisting two-step entry progress, temporary data must bind to the same request, credential version, counter snapshot, and deadline. An easier-to-reason-about option is collecting the whole sequence and making one atomic decision.

Do not reply "first code right, second code wrong" to someone not authorized to know. Partial feedback can help brute-force the sequence faster than expected.

### 4.3. Two Codes Still Belong to the Same Factor

Two consecutive HOTP codes increase information about the counter sequence, yet both are generated from the same key `K`. They do not automatically become two independent MFA factors.

If the seed was exposed, anyone holding the seed can also generate a consecutive sequence. Resynchronization does not replace risk checks and cannot fix loss of a long-term secret.

## 5. State to Persist and Trust Scope

A reference model:

```text
HotpCredential
  id, tenant_id, account_id
  credential_version
  secret_reference
  algorithm, digits
  next_counter
  status
  row_version

RecoveryRequest
  id, tenant_id, account_id
  context_binding
  purpose
  credential_id, credential_version
  state, expires_at
  policy_version

RecoveryBudget
  credential_id or account_scope
  failure_count
  window_or_cooldown_state

RecoveryEvidence
  id, recovery_request_id
  credential_id, credential_version
  first_accepted_counter, last_accepted_counter
  verified_at, expires_at
  policy_version
```

This is an illustrative model; copying the schema verbatim is not required. All tenant, account, and credential relationships must be verified server-side.

`next_counter` is shared credential state. Do not create an independent copy per recovery request or per login session, as the same code could be accepted again in another copy.

Critical invariants:

1. The counter only moves forward within the same credential version.
2. Revocation and version-change states take effect across all verification endpoints.
3. Wrong codes do not automatically advance the counter to "search until a match."
4. Advancing the counter and recording success evidence belong to the same durable decision.
5. Anti-guessing budgets are not cleared merely by creating a new request.
6. The client never decides the account, seed, algorithm, or search window.
7. A matching HOTP only contributes policy-permitted evidence; it does not grant full account authority by itself.

Basic HOTP uses only `K` and `C`, so the code itself does not carry a recovery request ID or purpose like "replace passkey." The application must bind context at the protocol layer. Those checks help prevent misapplication, yet they do not turn manually entered HOTP into phishing-resistant proof.

Do not inject a request ID into the HMAC calculation and still call it legacy-device-compatible HOTP. Changing the protocol requires its own design and compatibility plan.

## 6. Verifying, Updating the Counter, and Recording Evidence in One Transaction

The following pattern is unsafe under concurrent requests:

```text
read next_counter
find a matching HOTP
write next_counter
create recovery evidence
```

Two threads can both read the old value and both assume a position is unconsumed. Or the system updates the counter successfully then fails before recording evidence, costing the user their code without letting them proceed.

An illustrative flow using record locking:

```text
validate input size, ASCII digits and expected code count
apply endpoint abuse controls
resolve the authorized recovery context

begin transaction
    lock budget, request and credential in a shared lock order

    require correct tenant, account, credential and purpose
    require request is active and unexpired
    require credential is active and its version still matches
    require applicable budgets allow verification

    snapshot = credential.next_counter
    candidates = find complete matching sequences within server limits

    if there is no acceptable unique match:
        persist the failure or ambiguity outcome under policy
        persist applicable failure counters
        commit
        return a safe non-success result

    match_start = the accepted sequence start
    next_counter = checked_add(match_start, sequence_length)

    recheck request deadline at the decision point
    atomically advance credential.next_counter
    insert scoped evidence for the accepted counter range
    persist the operation result and a secret-free audit event
commit

return the allowed next step
```

This pseudocode describes invariants, not a complete implementation. Unmet conditions must enter explicit rejection or operational error paths. Never emit a success result before commit.

Code searching can be resource-intensive if the window is large. Work and lock-hold duration must be bounded. If computing outside the transaction from a snapshot, re-verify version and counter before writing; do not proceed with a stale result after state has changed.

### 6.1. Conditional Update as an Additional Guardrail

Example with optimistic concurrency:

```sql
UPDATE hotp_credential
SET next_counter = :new_counter,
    row_version = row_version + 1
WHERE id = :credential_id
  AND credential_version = :credential_version
  AND status = 'ACTIVE'
  AND next_counter = :snapshot_counter
  AND row_version = :snapshot_row_version;
```

Only when exactly one row is updated do you proceed to record evidence in the same transaction. Request, context, and budget conditions must still be protected; this SQL statement alone is not a complete verifier.

When the update fails due to conflict, do not return success based on the prior comparison. Read authoritative state and handle according to the retry contract, with clear work limits.

### 6.2. Failed Attempts Must Leave a Durable Failure Count

A business exception may cause a framework to roll back the entire transaction. If `failure_count` is incremented and then an exception rolls back the update, callers could try more times than intended.

You can return a business-failure result from the transaction function so the transaction commits, then map it to an HTTP response. Storage write failures or cryptographic key retrieval errors must not be ignored to grant unlimited extra attempts.

Normal failed attempts do not increment `next_counter`. Distinguish the anti-guessing failure counter from the HOTP generation counter.

### 6.3. All Paths Using the Same Credential Must Share State

Login, resynchronization, and recovery endpoints must not maintain three independent counters for the same seed. If login consumed a position, recovery must not accept that exact position again.

A `synchronized` lock inside one JVM does not coordinate other nodes. Decisions must rely on a mechanism effective across all verifiers, such as transactions and versioning at the authoritative store.

Do not grant authority from a cache or replica holding an old counter. They may assist reads, yet cannot replace durable consumption decisions.

## 7. Retries, Colliding Codes, and Lost Responses

### 7.1. Timeouts Do Not Permit Rolling Back the Counter

If the transaction committed but the response was lost:

```text
The counter has advanced.
The evidence has been recorded.
Resending the request does not create another consumption at the same position.
```

The operation result can be persisted and made recoverable within the authorized recovery context. An idempotency key only identifies the operation; it does not by itself prove account ownership.

If the transaction has not committed and all changes rolled back, no durable acceptance occurred. Retries must read current state to decide, rather than guessing solely from the client experiencing a timeout.

Cancelling a recovery request after a successful verification is also no reason to roll back the HOTP counter. The credential may already have been used elsewhere. Cancelling recovery authority and undoing consumption state are two different things.

### 7.2. Short Digit Strings Can Repeat at Different Positions

HOTP truncates output into a short code, so two different counters can coincidentally produce the same digit string. There is no guarantee that a six-digit string appears only once over a token's lifetime.

In the illustrative design, if multiple positions within the same window match the full input, the verifier treats it as an ambiguous result and takes a defined branch, such as requiring more codes or another method. Do not arbitrarily pick a very distant position and push the device further out of sync unexpectedly.

Replay prevention must protect at least the credential's consumption state and counter position. If the product also requires blocking resubmission of the just-accepted string for a period, additional state storage and rules for handling valid colliding codes are needed.

Do not store every digit string ever seen and declare them permanently banned. A finite code space will collide with future legitimate generations. Replay-prevention state needs a clear scope and lifecycle.

### 7.3. Do Not Expose Excessive Verification Details

Unauthorized callers do not need to know the current counter, drift offset, or which code in a pair matched. Messages can instruct users to check the right token type, generate consecutive codes per UI guidance, or use another method without leaking internal positions.

Inputs must still be strings of the published length and character set. Preserve leading zeros; do not cast to integers and auto-adjust formatting.

## 8. When the Device Sends the Counter Along

Some protocols allow the client to send both the code and its corresponding counter. Counter data from the client is only a candidate to verify, not a command to update state.

An illustrative contract must check all at once:

```text
claimed_counter >= stored_next_counter
claimed_counter is within the server-approved jump bound
submitted_code matches HOTP(K, claimed_counter)
credential and request bindings are still valid
attempt budgets permit the operation
```

Only after acceptance does it advance to `claimed_counter + 1`. Overflow checks must run before writing.

Checking a single client-specified position differs from scanning every position in a window. Do not copy candidate-count formulas verbatim from one design to the other. However, short codes still require attempt limits and protocol controls.

Do not use client counters to permit arbitrary jumps, decrement the counter, write to another credential, or bypass budgets. A request jumping very far ahead may be a device bug, a data-type error, or a sign needing further review.

If the device does not support exporting its counter, do not ask users to guess it or manually edit app data. Keep the flow compatible with actual token capabilities.

## 9. Integer Bounds and Seed Management

### 9.1. Do Not Allow Counter Wrap-Around

An HOTP counter has an eight-byte representation; Java `long` is signed. Code accepting only non-negative `long` values does not support the full eight-byte unsigned counter domain.

An illustrative helper for implementations bounded to non-negative `long`:

```java
public final class HotpCounterAdvance {
    private HotpCounterAdvance() {}

    public static long afterAcceptedSequence(long start, int codeCount) {
        if (start < 0 || codeCount < 1) {
            throw new IllegalArgumentException("Invalid counter range");
        }
        return Math.addExact(start, (long) codeCount);
    }
}
```

If the sequence starts at `407` and two codes are accepted, the helper returns `409`. It only calculates the next value; it does not check HOTP, authority, window, or transactions. `codeCount` must come from bounded server policy.

When exceeding the supported domain, the helper throws an error instead of wrapping to negative or 0. Window boundary calculations need similar protection. The system must have a way to replace the credential before exhausting the operational range; never restart with the same key at a previously used counter.

If the full unsigned range is needed, choose appropriate representations, encoding, and database operations. Do not arbitrarily convert to floating-point or JSON numbers in environments that lose large-integer precision.

### 9.2. Verifiers Need Key Usage Capability, Not Just a Seed Hash

HOTP differs from passwords in that the verifier must compute outputs corresponding to counters. Storing only an irreversible hash of the seed and expecting to use it to compute HOTP like the original seed is a design flaw.

Seeds can be managed via a secret store, controlled encryption, or an appropriate cryptographic module. Only components that need to compute HOTP should be permitted to use the key. Protect provisioning data like QR codes, secret-bearing URIs, backups, and support flows.

Do not emit seeds into logs, analytics, error responses, or support tickets. Rotating the data-wrapping encryption key also does not mean the HOTP key used by the device has changed.

If a seed was copied, advancing the counter alone does not eliminate the copy's ability to generate codes. A new credential with a new secret and appropriate revocation handling are required.

## 10. Lost Device or Exposed Seed: Go Through Account Recovery

Counter resynchronization is useful only when the claimant can still prove control of an authorized credential. It does not reconstruct a seed from a few old codes and cannot tell who the real user is if multiple parties hold the same seed.

When the authenticator is gone, the system needs a designed recovery path, such as pre-prepared recovery codes, another usable authenticator, or an appropriate identity verification workflow.

NIST distinguishes account recovery from using an available authenticator and specifies conditions by assurance level. You cannot assume a single email or a single HOTP code suffices for every MFA replacement case. See [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

An authenticator replacement flow can include:

```mermaid
stateDiagram-v2
    [*] --> RECOVERY_PENDING
    RECOVERY_PENDING --> EVIDENCE_ACCEPTED: Evidence meets policy
    EVIDENCE_ACCEPTED --> NEW_AUTHENTICATOR_PENDING: Permit new factor enrollment
    NEW_AUTHENTICATOR_PENDING --> REPLACEMENT_READY: New factor verification succeeds
    REPLACEMENT_READY --> COMPLETED: Activate, revoke, and handle grants
    RECOVERY_PENDING --> REJECTED: Requirements not met
    NEW_AUTHENTICATOR_PENDING --> EXPIRED: Request expired
```

The new credential needs a new ID or version along with a new key. It can start with an initial counter per its protocol because it is a new secret sequence; that differs from resetting to 0 for an old key.

Do not mistakenly disable the user's last method before they finish the new setup during a normal transfer flow. If there are grounds that the old credential was compromised, early revocation may be needed under incident policy. The two scenarios require explicit rules rather than one generic reset action.

When authorized replacement completes:

- Verify credential replacement authority remains valid.
- Activate the new factor and revoke the old factor per the approved decision.
- Invalidate old requests or grants no longer appropriate.
- Handle sessions and refresh tokens per policy.
- Send security notifications via eligible channels.

OWASP treats MFA factor changes as high-risk operations and recommends re-verifying authority along with appropriate notifications. See [Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

Successful HOTP resynchronization does not automatically remove MFA, does not automatically allow enrolling a new passkey, and does not automatically create a full-privilege login session.

## 11. Backups and State Incidents That Can Resurrect Old Codes

Two scenarios must be evaluated separately:

| Restoration Type | Risk |
|---|---|
| Restoring token app from backup | Token may lag behind or multiple copies with the same seed may exist |
| Restoring verifier state from backup | Server might re-accept positions already consumed after the backup point |

For example, before an incident the server had advanced to `900`, but the backup only stored `850`. If the verifier starts with `850` while keeping the same key, positions already used after the backup point can re-enter the candidate window.

Recovery plans must protect both the seed and the credential's monotonically advancing state. Durable logs, protected checkpoints, or revoking credentials whose exact state cannot be determined may be required. Do not merely restore the database and assume single-use properties remain intact.

A cache holding newer data does not automatically become the authoritative source without corresponding design and durability. Do not let two regions or two verifier clusters independently write counters during network partitions.

For token backups, continuing to resynchronize back and forth does not solve the fact that the key exists in multiple places. If a device transfer is needed, use an authorized migration flow and control old copies; if that cannot be assured, credential replacement should be evaluated.

## 12. Budgets, Observability, and User Support

Anti-guessing budgets must apply across requests, sessions, and nodes. Resynchronization endpoints must not become a path with a wide window and weaker limits than the login endpoint.

Distinguish:

| Event | What to Handle |
|---|---|
| Code mismatch within allowed window | Persist failure; do not auto-increment HOTP counter |
| Too many requests or attempts | Limit and guide per policy |
| Sequence matches multiple positions | Do not pick arbitrarily; handle ambiguous outcome |
| Request expired | Do not create new evidence from that request |
| Unusable seed or state store failure | Raise operational error; do not bypass checks |
| Signs of cloned token | Evaluate credential replacement, not just resync |
| Client times out after success | Recover result in same context; do not roll back counter |

Do not permanently lock an account merely because an anonymous caller sent many resync requests. Abuse must be prevented while keeping legitimate recovery paths available for genuine users.

Audits can log request reference, credential version, operation type, accepted offset, policy version, outcome, and server timestamp. Log exact counter details only with clear operational need and appropriate access controls.

Do not log codes, seeds, provisioning QR data, or grants. Do not use these secrets as correlation IDs or metric labels. Collect only enough information to distinguish desynchronization, guessing, write conflicts, and infrastructure errors.

Support interfaces can guide users to pick the right token, generate the right number of consecutive codes, and stop pressing again while submitting. Support staff do not need to ask for seeds or request disabling account protections to "test quickly."

## 13. Behaviors to Verify During Implementation

HOTP computation can be verified using the public test vectors in [RFC 4226, Appendix D](https://www.rfc-editor.org/rfc/rfc4226.html#appendix-D). For instance, with ASCII test key `12345678901234567890` and six-digit codes:

| Counter | Expected HOTP |
|---:|---|
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |

This is public test data and must never be used as a production seed. Matching test vectors verifies only one part of the calculation, not the security of the entire recovery workflow.

The behavioral requirements below are not test results already run with this lesson:

| Scenario | Required Behavior |
|---|---|
| Valid code at `C_S` | Accept within context and advance to `C_S + 1` |
| Valid code at last window position | Accept at exact boundary and advance past the used position |
| Code outside window | Do not auto-widen range to search until matching |
| Code from an already-consumed position | Do not accept that exact position again |
| Wrong code | HOTP counter stays unchanged; failure budget persisted |
| Two matching codes that are not consecutive | Do not accept as a resync sequence under the two-code contract |
| First code right, second code wrong | Do not commit half a sequence |
| Sequence starting at `407` with two codes | Advance to `409` on success |
| Same position verified concurrently on two nodes | Do not create two durable consumptions |
| Login already used a position before recovery | Recovery sees new state and does not reuse that position |
| Multiple candidate positions match full input | Enter defined ambiguity-handling branch |
| Writing evidence fails inside shared transaction | Do not leave a standalone counter increment behind |
| Lost response after commit | Do not decrement counter or create additional independent evidence |
| Credential revoked or version changed mid-processing | Do not accept result based on stale snapshot |
| Counter or window bound causes integer overflow | Reject cleanly; do not wrap around |
| Client sends huge counter or one below server state | Check bounds and relation; do not update directly |
| Restoring backup with old counter | Do not resurrect used codes without proper state handling |
| Seed exposed yet resync still succeeds | Do not treat that as proof the incident is resolved |
| Complete device loss | Use another recovery branch; do not demand codes from lost device |
| Valid HOTP without sufficient authority to replace MFA or passkey | Record only permitted evidence; do not perform replacement |

A design meets its objective when it can explain how far the counter advanced, what evidence was recorded, and what authority was granted after every attempt, retry, or failure. Counter recovery must preserve the credential's single-use property; account recovery must preserve proper conditions for replacing authentication methods.
