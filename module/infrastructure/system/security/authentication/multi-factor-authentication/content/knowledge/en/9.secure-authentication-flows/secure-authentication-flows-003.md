# Challenge Expiration, Single-Use Enforcement, and Concurrent Challenge Handling

In Multi-Factor Authentication (**MFA**), an **authentication challenge** is a contextual request issued by a verifier so the user can prove control of an authenticator. A challenge may ask for a TOTP code, a push confirmation, or a WebAuthn/FIDO2 signature.

Three properties determine whether an MFA flow is secure:

1. **Expiration/freshness:** evidence is accepted only within the permitted time window and context.
2. **Single use / replay resistance:** already-accepted evidence cannot continue to authenticate another transaction or mint unintended extra sessions.
3. **Concurrency safety:** multiple requests, devices, tabs, or verifier instances processing concurrently must not allow a challenge to be accepted twice, resurrected after cancellation, or bound to the wrong session.

These principles apply to websites, mobile applications, identity services, and access systems in general. This lesson belongs to the **Secure Authentication Flow Design** chapter and focuses on security design, **independent of programming language or MFA vendor**.

After this lesson, you will be able to distinguish challenges from OTP codes, model authentication state, build atomic update rules, identify race cases, and construct a test matrix against replay, expiration, and concurrency bugs.

## 1. Challenge, Verification Code, and Transaction: Three Distinct Concepts

A single MFA authentication attempt can involve multiple objects:

| Object | Definition | Example |
| --- | --- | --- |
| **Authentication transaction** | Specific login/step-up transaction bound to account, session, purpose, and policy. | "Elevate session S to access administrative functions." |
| **Challenge** | Request/evidence to be completed in the transaction, issued and state-managed by the server. | Nonce for WebAuthn, request ID for push, TOTP entry prompt. |
| **Authenticator** | Means controlled by the user to generate evidence. | Security key, TOTP app, approval phone. |
| **Proof / response** | Actual evidence produced by the authenticator or supplied by the user. | WebAuthn assertion, TOTP code, or verified push response. |
| **Credential** | Data linking an authenticator to an account that the verifier can use to verify. | FIDO public key, protected TOTP seed, push device verification key. |
| **Authentication result** | Result issued on the trusted side after checking challenge, policy, and state. | "Transaction T passed MFA at time X." |
| **Session** | Access state after login policy is satisfied. | Cookie/session ID or protocol-specific token. |

**An issued challenge does not mean authenticated.** A phone receiving a notification, a website showing a prompt, or an authenticator generating a signature does not prove the verifier has validated that evidence.

### Lifetimes Also Differ

- **Challenge TTL:** duration the server allows responding to a specific challenge.
- **OTP validity window:** e.g., TOTP time-step interval and clock-skew window; HOTP does not naturally expire by clock time.
- **Login session lifetime:** duration a user retains authenticated state.
- **Authentication freshness:** duration within which a prior MFA event counts as recent enough for a sensitive action.

None of these four values can substitute for the others.

## 2. Information a Challenge Must Maintain

Server-side, each MFA request can be modeled as a logical record:

| Field | Security Purpose |
| --- | --- |
| `challenge_id` / `transaction_id` | Unpredictable identifier used to locate the exact request; not itself authentication proof. |
| `account_id` | Specifies which account must be verified. |
| `initiator_session_id` | Binds to the session or login context that initiated the request. |
| `purpose` | Login, step-up, transaction approval, factor enrollment, or recovery. |
| `method` / `credential_id` | Which method and authenticator are permitted to respond. |
| `nonce` / `challenge_bytes` | Cryptographic random data used to bind proof, when protocol requires. |
| `issued_at`, `expires_at` | Issuance time and deadline controlled by the trusted system. |
| `status`, `version` | Atomically transitionable state helping prevent replay and races. |
| `attempts` / `policy` | Attempt limits, methods, UV requirements, and target assurance level. |
| `action_digest` (if applicable) | Binding to server-canonicalized sensitive transaction content. |

**Account, session, purpose, and credential must be determined from authoritative context**, not client-submitted fields trusted verbatim.

### Data That Must Be Protected as Secrets

Not every challenge is a "secret": for instance, a WebAuthn challenge is a random value sent to the client and signed, whereas TOTP seeds or private keys must remain secret. However, **transaction handles, recovery links, pairing tokens, and action-capable codes** can carry sensitive access capabilities. Use only protected channels and **never log plaintext credentials, OTPs, session tokens, or recovery tokens**.

An unpredictable random ID helps prevent identifier guessing, but **does not replace** checking account ownership, session permissions, signatures, or proof-of-possession.

## 3. Expiration: Defining Start, Deadline, and Who Checks

A challenge is considered valid only when **the server confirms**:

- The transaction and challenge exist and match the right account/session/purpose.
- The state still allows completion.
- Verification time **has not reached the deadline**.
- The credential remains active and assurance requirements are still met.
- Attempt limits have not been exceeded and it has not been canceled/revoked.

### Time-Boundary Example

Suppose the system sets an **illustrative TTL of 120 seconds**:

| Time | Event | Outcome |
| --- | --- | --- |
| 10:00:00 | Server issues challenge, saves `expires_at=10:02:00`. | `PENDING`. |
| 10:01:20 | Verifier receives valid response. | May accept **if** conditions still hold at state update time. |
| 10:02:00 | Another response arrives right at the deadline. | **Reject**, if the rule is `now >= expires_at`. |
| 10:03:00 | App finally displays a delayed push notification. | Must not resurrect an expired challenge. |

**120 seconds is only an illustrative number**, not a mandatory standard value for all MFA. Systems must select TTLs based on method type, operation risk, user characteristics, and applicable standards. Too long a TTL widens the abuse window; too short can prevent legitimate users from interacting in time.

### Never Trust User Device Time

- **The verifier/transaction service** is the source of truth for whether a challenge has expired.
- Clocks or countdown bars on the client are only for **UX**.
- Set the deadline **once at issuance**; refreshing the page, resending push, or retrying requests must not silently extend it indefinitely.
- In multi-node systems, maintain proper clock synchronization and use a **consistent time source at the state-decision point**, such as the database/transaction service clock.
- Automatic expiration cleanup (*TTL cleanup*) helps purge data but **does not replace checking `expires_at`** when processing responses. A record may still exist after losing validity.

### Where Is the Deadline Checked When Processing Takes Time?

A response might arrive before the TTL, yet signature verification finishes or the transaction commits after expiration. For a clear, conservative rule, the system can require **the verifier's decision/commit timestamp** to precede `expires_at`; at commit time, recheck both state and deadline.

If an organization chooses a rule based on **server receipt time**, it must reliably record receipt time, bind it to the request, and avoid leaving requests queued indefinitely. Never arbitrarily mix different rules across instances, as that causes boundary bugs near the TTL edge.

## 4. Single Use: Preventing Replay at the Right Layer

**Replay** is reusing a previously valid proof or request to be accepted an additional time. "One-time" can apply at **two distinct layers**:

1. **Transaction/challenge:** a WebAuthn or push challenge can complete **only once**; resubmission must not produce another authentication result.
2. **Authenticator proof:** an already-accepted TOTP/HOTP code must be marked used per the method's rules, even if submitted again for **another transaction**.

Example: transactions A and B both require TOTP for one account. If the verifier only marks **A completed** without tracking accepted TOTP codes, an attacker can use the same code for **B** within the valid time step. Anti-replay must operate **per credential/method**, not just per transaction ID.

### Valid Proof Is Not Necessarily Accepted

A code or signature can be cryptographically correct yet still must be **rejected** when:

- The challenge has expired or been consumed.
- The credential has been revoked.
- Account/session/purpose does not match.
- The TOTP/HOTP proof was previously accepted.
- Policy requires a different method or higher freshness.
- The transaction was canceled by the user pressing Cancel or by system risk detection.

"Cryptographically valid" **does not mean** "authorized for this transaction."

## 5. Challenge States and State Transition Principles

A minimalist model can use the following states:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Issue challenge
    PENDING --> VERIFIED: Valid proof + atomic commit
    PENDING --> REJECTED: Limit exceeded / policy violation
    PENDING --> EXPIRED: Past deadline
    PENDING --> CANCELLED: User or system cancels
    VERIFIED --> CONSUMED: Result applied to session per rules
    VERIFIED --> REVOKED: Policy/session revoked before applying result
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
    REVOKED --> [*]
```

State names are a **reference model**, not a mandatory standard enum. In some systems `VERIFIED` and `CONSUMED` are one step; others separate factor verification from session creation. Regardless of design, there must be an **irreversible state transition** rule for expired, canceled, or consumed challenges.

### Invariants to Maintain

- `PENDING` is accepted only while unexpired and after passing all checks.
- **A challenge has at most one successful transition** into the verified/consumed state.
- After `EXPIRED`, `CANCELLED`, or `REJECTED`, late responses **cannot** create a session.
- If the initiating session is revoked, never use a stale MFA result to elevate another session.
- Once a TOTP/HOTP proof is accepted, the credential's anti-replay state is updated **consistently** with the challenge outcome.
- State transitions must occur **on the server**, independent of UI animation order or callbacks.

## 6. Where Does Concurrency Arise?

In practice, concurrent processing does not come only from multiple users:

| Scenario | What Can Happen Without Control |
| --- | --- |
| User taps Approve twice | Two requests mint two sessions or two MFA results. |
| Push gateway delivers duplicate notification | App resends the same response; verifier processes it twice. |
| User opens two login tabs | One code is applied to the wrong tab/transaction or both tabs get elevated. |
| Same account has multiple allowed devices | Two authenticators both approve one challenge; both requests might "win." |
| User clicks Cancel just as device sends Approve | One node cancels while another node still accepts the old request. |
| Response arrives right at TTL boundary | Two instances decide differently using stale clock/state. |
| Two parallel TOTP transactions | Same TOTP code accepted twice across two transactions. |
| Two verifier instances process same HOTP credential | Both read the old counter and accept the same code. |
| Server commits successfully but network response drops | Client retries, causing a second action. |

**The core bug is checking and writing at two separate moments without concurrency control** (*time-of-check to time-of-use – TOCTOU*).

### Example of Two Requests Wrongly Winning Together

```text
Initial state: challenge T is PENDING

Request A                 Request B
---------                 ---------
Read T = PENDING
                          Read T = PENDING
Verify proof valid
                          Verify proof valid
Write T = VERIFIED
                          Write T = VERIFIED
Return SUCCESS
                          Return SUCCESS

WRONG: Both requests receive privileges based on a single challenge.
```

The fix is not "wait half a second" on the client, but **an atomic decision point on the server**.

## 7. Atomic Decision Points and Consistency

Common protection patterns are **compare-and-swap (CAS)**, transactional locking, or an equivalently consistent operation on a shared state store.

```text
Start: T.status = PENDING, T.version = 7

Request A has checked proof:
  UPDATE only if status=PENDING, version=7, unexpired
  --> succeeds; T.status=VERIFIED, T.version=8

Request B has checked proof:
  UPDATE with same conditions as A
  --> 0 rows updated: no longer PENDING/version=7
  --> must reject or return existing status per safe retry mechanism
```

**The update condition must recheck deadline, state, owner, and required policies** right at commit time; checking once from an earlier snapshot and then writing unconditionally can still race.

### Technology-Agnostic Logical Pseudocode

```text
verify_mfa_response(request_context, transaction_id, submitted_proof):
    snapshot = load_transaction(transaction_id)

    if snapshot.missing or snapshot.status != PENDING:
        return DENIED
    if rate_limit_exceeded(snapshot.account, snapshot.credential, request_context):
        return DENIED
    if not request_context_matches(snapshot.account, snapshot.session, snapshot.purpose):
        return DENIED

    # Verify proof using method-specific verifier.
    # Do not record success solely because proof appears valid.
    proof_result = method_specific_verify(
        credential = load_credential(snapshot.credential),
        challenge = snapshot.challenge,
        proof = submitted_proof,
        context = snapshot
    )
    if not proof_result.valid:
        record_failed_attempt_atomically_without_storing_proof()
        return DENIED

    begin_consistent_transaction():
        txn = lock_and_read_current_transaction(transaction_id)
        cred = lock_and_read_current_credential(txn.credential)

        if txn.status != PENDING:
            return DENIED
        if trusted_server_now() >= txn.expires_at:
            return DENIED
        if not current_context_and_policy_still_valid(txn, cred, request_context):
            return DENIED

        # Check snapshot/proof still compatible with current state,
        # especially TOTP/HOTP and newly revoked credentials.
        if not proof_result_still_acceptable(proof_result, cred, txn):
            return DENIED

        # HOTP counter or TOTP used marker must be updated
        # within the same consistency boundary as challenge state.
        consume_authenticator_proof_once(cred, proof_result)
        mark_transaction_verified_once(txn, request_context.session)
        store_bounded_authentication_result(txn)

    commit()
    return VERIFIED_FOR_ORIGINAL_TRANSACTION_ONLY
```

This is **security pseudocode**, not a complete implementation. In multi-service systems, if the entire flow cannot sit inside one database transaction, design a **consistent state/coordination protocol** with compensation capability and fail-closed behavior. Never treat a verifier result on node A as valid when the transaction at the IdP has already been canceled.

**It is not necessary to hold a database lock for the entire cryptographic signature calculation.** You can verify the proof first and perform **re-verification and atomic consumption** afterward, provided every state affecting the decision (replay, counter, credential active, TTL, session/policy) is verified at commit time.

## 8. Expiration and Anti-Replay by Method

### 8.1. WebAuthn/FIDO2: Random Challenge and RP-Bound Signature

WebAuthn generates the challenge on the RP/verifier side and requires the authenticator to sign data bound to the challenge and exact RP. The verifier must verify:

- **Challenge** matches the issued transaction, is unexpired, and unconsumed.
- **Origin/RP ID hash** and signature are valid for the registered credential.
- Credential belongs to the right account, is active, and satisfies `UP`/`UV` policy.
- An assertion from transaction A cannot complete transaction B.
- Once the challenge is accepted, **close that exact transaction** via atomic update.

An authenticator can technically produce two assertions for the same challenge if asked. **Single use is the verifier's responsibility**, not inferred solely from the signing algorithm. The `signCount` counter, if present, is an auxiliary signal about the credential; **it does not replace** checking the challenge and state.

**Client-side WebAuthn timeout** (e.g., `timeout` option) supports UX/API; **the server deadline** decides whether the authentication result is accepted.

### 8.2. TOTP: Time Steps and Accepted Codes

TOTP (RFC 6238) generates codes from a seed and **time step**. A common step duration is 30 seconds; the allowed clock-skew window is **verifier policy**.

A secure verifier must:

1. Check the transaction is pending, unexpired, and matches account/credential.
2. Find a valid code within the permitted number of time steps, with **rate limiting**.
3. Identify the **time step/credential** that was accepted; prevent that code from being reused during its validity period.
4. Update the used marker and transaction result **atomically**.
5. Never extend transaction TTL simply because the TOTP code just rolled into a new time interval.

**Race example:** browsers A and B both hold MFA transactions for one account. The user enters the currently displayed TOTP code into A; if the same code is sent to B, the verifier must detect consumption per credential/time step and prevent both transactions from succeeding.

A 6-digit code can happen to collide across different time steps; handling should rely on **step/counter state and replay rules**, not simply storing a digit string forever. When multiple time steps in a window yield the same code, the verifier must select and record according to safe policy, ensuring the just-accepted code does not become a loophole for reuse within the same valid window.

### 8.3. HOTP: Counter Must Advance, Never Retreat

HOTP (RFC 4226) generates codes from a seed and an **event counter**. It has **no natural clock expiration** like TOTP; the login challenge wrapping HOTP still needs a TTL per application policy.

If the verifier expects `C_server=100`, searches within the look-ahead window, and accepts the code at `C=103`, the next state must be:

```text
New C_server = C_matched + 1 = 104
```

Codes at `C≤103` must never be accepted again. With two concurrent requests, only one request may **update the counter and complete the challenge**. Never let the counter roll backward after restarts, retries, or network errors.

### 8.4. Push Approval: Delivery Is Not Authentication

With push approval, the system manages request ID/challenge and registered devices. **A push gateway reporting "sent/delivered" is not an MFA result.**

- The verifier must authenticate **response proof from an eligible device credential**.
- The response must match the right account, transaction, action, and deadline.
- Number matching helps reduce accidental approvals, but does not replace **transaction binding** and device proof.
- If multiple devices can respond, only **one final result is accepted**.
- Delayed or duplicate pushes must not create new transactions or revive old requests.
- "Deny / Not me" must be recorded and handled as a decision for that exact transaction.

### 8.5. Login/Recovery Links and Channel-Delivered OTPs

A link containing an access token (magic link/recovery link) is a **bearer capability**: whoever holds the token may trigger the corresponding operation. Therefore:

- Sufficiently strong random token, **short-lived, exact account and purpose, exchanged only once**.
- Keep tokens out of logs, analytics, referrers, or places subject to unintended sharing.
- Distinguish **opening the link to view info** from **consuming the token with side effects**; email previewers/link scanners can auto-fetch URLs.
- When exchanging the token for privileges, check **atomic state** and required security context.

A single-use link **does not automatically become MFA**. Which authentication or recovery requirement it satisfies depends on channel independence and risk policy.

## 9. Multiple Challenges for the Same Account: Allow or Cancel Old Ones?

There is no single default choice right for every application. Two common policies:

| Policy | How It Works | Pros | Risks / Conditions |
| --- | --- | --- | --- |
| **One pending challenge per scope** (*single-active / latest-wins*) | Creating a new request can cancel the old request in the same account/session/scope. | Reduces open requests, easy to explain to users. | Scope must be defined accurately; attackers may repeatedly spawn new requests to cause disruption. |
| **Multiple independent challenges** | Two sessions/tabs can hold separate challenges, each bound to a transaction ID. | Supports logging in across multiple devices. | Must prevent cross-transaction replay and cap open request count. |

### Design Recommendations

- Do not lump all challenges for an **account** into one "pending code" if multiple legitimate sessions must be supported. Bind at least by **account + initiator session + purpose/transaction**.
- Cap `PENDING` challenge count, issuance rate, and push resend count to resist spam.
- If applying **latest-wins**, canceling old challenges must have **clear rules and consistent server-side updates**.
- Never accept proof from challenge A to satisfy B simply because A and B share an account.
- Canceling or timing out one challenge **does not necessarily cancel all** challenges for an account; decide per policy and risk.

Specifically for TOTP/HOTP, even when allowing multiple independent login challenges, **the credential's anti-replay state must still be shared** across verifier instances.

## 10. Critical State Races

### A. Approve and Cancel Arrive Simultaneously

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant V1 as Verifier A
    participant V2 as Verifier B
    participant DB as Consistent State Store
    U->>C: Click Cancel
    C->>V1: Cancel transaction T
    U->>C: Device Approve arrives concurrently
    C->>V2: Submit proof for T
    par Concurrent updates
        V1->>DB: CAS T PENDING -> CANCELLED
    and
        V2->>DB: Verify proof + CAS T PENDING -> VERIFIED
    end
    DB-->>V1: Succeed or lose
    DB-->>V2: Succeed or lose
```

**Expectation:** only **one final state takes effect**. If Cancel wins, the late Approve is rejected. If verification committed before Cancel, Cancel cannot "undo" proof consumption; the system must **reflect the true state** and, if risky, **revoke the result/session per procedure**.

Never promise "clicking Cancel always blocks every Approve" when two operations have already raced; instead, design a clear decision order and revocation capability.

### B. Two Devices Approve One Challenge Simultaneously

If an account has a phone and a security key, or two eligible push devices, the system can receive two proofs nearly simultaneously. **A transaction needs only one valid result** unless policy requires multi-party approval. The second request must receive "already completed" or be rejected, granting no extra privileges.

If policy **requires two people or two devices to co-approve**, that is a **separate quorum-based multi-evidence model**, never achieved by accidentally accepting two responses for a single-use challenge.

### C. Valid Proof, Yet Credential Revoked Mid-Check

A request starts verifying a signature while the credential is active. Immediately afterward, the user reports the device lost and the system revokes the credential. Before accepting, the verifier must **recheck credential status at the decision point**. A cryptographically valid proof from a revoked credential must be rejected.

### D. Valid Code, Yet Transaction Expired at Write Time

The OTP/HMAC check finishes before the TTL, but the state update arrives after `expires_at`. Under an **expiry-at-commit** policy, the verifier must reject. Do not let another node alter state using stale timing info.

### E. Network Response Lost After Server Commit

The verifier consumed the OTP and saved the transaction as `VERIFIED`, yet the client never received the response. The client resubmits the **same proof**.

**Must not re-verify the proof as a second success.** The system can provide an API to **read the existing outcome** over the authenticated/bound session or continue the flow from the recorded result, without minting a new authentication result/token. This is **per-transaction idempotency**, distinct from allowing replay of the same OTP code.

## 11. Idempotency, Retries, and Distributed Systems

Unreliable networks can cause requests to be **duplicated, delayed, or reordered**. A system may have load balancers, multiple verifiers, a separate IdP, and a message queue delivering push notifications.

### Safe Processing Pattern

```mermaid
flowchart TD
    A["Receive MFA response"] --> B{"Matches account,<br/>session, purpose?"}
    B -->|No| DENY["Reject + audit"]
    B -->|Yes| C{"Challenge still PENDING<br/>and unexpired?"}
    C -->|No| DENY
    C -->|Yes| D["Verify proof per method"]
    D --> E{"Proof valid?"}
    E -->|No| F["Rate limit / increment attempts"] --> DENY
    E -->|Yes| G["Atomic transaction:<br/>recheck TTL/policy/replay"]
    G --> H{"Committed once?"}
    H -->|No| DENY
    H -->|Yes| I["Store authentication result<br/>bound to transaction"]
    I --> J["Complete session per policy<br/>and authorization"]
```

### Key Rules

- **One authoritative state source:** instances share a state store with required consistency guarantees; never rely on local cache for final decisions.
- **Atomic update:** challenge state and authenticator replay state must update consistently. For HOTP, update the counter; for TOTP, record the accepted step/code per policy.
- **Idempotency:** duplicate requests after commit may receive the prior transaction's outcome if **properly bound to the session and authorized to read**, but must never re-consume proof or mint extra sessions.
- **Never resurrect challenges:** retrying push delivery must not extend TTL or revert `CANCELLED` to `PENDING`.
- **Fail closed when infrastructure errors:** if the state store is unavailable, the verifier must not decide to "pass" based on a valid signature without replay/state verification.
- **IdP ↔ RP communication:** the RP elevates session level only upon receiving a **verified, policy-compliant result**, such as a valid federated assertion/token; never trust client-submitted flags.

### Caution With Multi-Tier Verification

If the verifier validates successfully but the session-creation service fails, the challenge result may already be `CONSUMED`. Never "roll back" to `PENDING` to reuse the proof. You can design a **short-lived authentication result tightly bound to the original transaction and session** to resume in a controlled way. Turning that result into a session/token must also enforce **anti-reuse and least privilege**.

## 12. Attempt Limits and Creating New Challenges

TTL and single-use are not enough against attacks if unlimited guesses are allowed. Protect each stage:

| Stage | Controls |
| --- | --- |
| **Challenge issuance** | Rate limits, max pending requests, per account/device/context, anti-enumeration. |
| **TOTP/HOTP entry** | Rate limit at verifier, appropriate acceptance window, anti-replay even across multiple transactions. |
| **Push** | Send count limits, user transaction recognition, Deny/Not me handling, anti-push-fatigue. |
| **WebAuthn** | Random challenge, TTL, account/session binding, origin/RP ID verification, anomaly request limits. |
| **Factor enrollment/recovery** | Step-up/identity verification, one-time token, TTL, audit, and permission controls. |
| **Retries on network errors** | Return authoritative status or issue new transaction per policy, no infinite loops. |

One wrong entry **must not freely spawn unlimited new challenges** that reset the error counter. Attempt limits should combine **account, credential, transaction, and source/context** per policy; relying solely on IP can falsely block users behind NAT or mobile networks.

After repeated failed attempts, a challenge can transition to `REJECTED`/`LOCKED` or require reauthentication. **Overly eager lockouts triggered by outsiders** can also cause DoS for legitimate users, so balance thresholds, backoff, and recovery paths.

## 13. Operations, Incidents, and Audit Data

### Signals to Monitor

- Counts of issued, completed, expired, canceled, and rejected challenges.
- Rate of **verified results misapplied or failing to complete sessions**.
- Counts of **duplicate/replay** responses and CAS/lock conflicts.
- Long-lived pending challenges/transactions, repeated issuance for the same account.
- Latency between issuance, notification delivery, proof receipt, proof check, and commit.
- Counts of **TOTP steps** or **HOTP counters** retried after consumption.
- Credential revocations, session cancellations, or policy changes while challenges are pending.
- Retry volume due to network errors, restarts, or failovers.

### What Should Audits Record?

Record minimal metadata: timestamp, transaction/challenge ID (appropriately protected), account/credential ID or internal reference, method, before/after states, outcome, general reason, processing node, and applied policy.

**Do not log:** passwords, OTP codes, seeds, private keys, session cookies, access/refresh tokens, recovery tokens, raw biometric data, or sensitive payloads. Apply access controls, retention, and privacy requirements to access telemetry.

**Do not treat zero CAS conflicts as proof the system is race-free.** Actively run **concurrent load tests**, simulate network failures, failovers, and boundary timings to verify invariants hold.

### When the State Store or Clock Fails

- **State store unavailable:** reject or pause verification per policy; never issue a session simply because proof looks valid.
- **Abnormal clock skew:** monitor verifier time synchronization, never "rescue" by extending deadlines indefinitely.
- **Restoring old backups:** avoid reverting consumed challenges to `PENDING` or rolling back HOTP counters; if anti-replay state cannot be proven, **invalidate/reinitialize via a safe procedure**.
- **Retries from message queues:** delivery jobs must separate **sending notifications** from **acceptance decisions**; duplicate delivery events must not generate duplicate authentication outcomes.

## 14. Test Matrix for Expiration, Single-Use, and Concurrency

Every test must verify **server state and session privileges**, not merely UI messages.

| Scenario | Security Expectation |
| --- | --- |
| Valid proof before deadline, transaction still pending | Can succeed exactly once if all conditions pass. |
| Proof arrives at exact `expires_at` under `now >= expires_at` | Reject. |
| Proof arrives after TTL | Reject, do not extend deadline on retry. |
| Challenge expired but record not yet purged | Still reject; do not depend on TTL cleanup. |
| Client sets clock into the past | Does not alter server-side expiration decision. |
| Repeated wrong code entries | Attempt limit enforced; not reset by page refresh. |
| WebAuthn assertion with valid signature but wrong challenge | Reject. |
| WebAuthn assertion with right challenge but wrong origin/RP ID | Reject. |
| WebAuthn assertion replayed after challenge used | Reject replay, mint no other session. |
| Same TOTP across two concurrent transactions | At most one acceptance per credential replay state. |
| Valid TOTP but login transaction expired | Reject. |
| Valid TOTP but credential revoked | Reject. |
| HOTP code at already-consumed counter | Reject, counter never retreats. |
| Two verifiers verify one HOTP code simultaneously | At most one request advances counter successfully. |
| Push gateway reports delivered, no approval yet | Transaction stays pending. |
| Push approval arrives after user clicks Cancel | Reject if Cancel already won at server. |
| Approve beats Cancel in race | Do not apply Cancel as a silent "undo"; handle outcome and revoke if needed. |
| Two push devices respond to same challenge | Only one response consumed if policy needs one approval. |
| Two tabs on same account have separate challenges | Tab A's result cannot complete Tab B. |
| Account switched while transaction still pending | Reject if account/session binding is invalid. |
| Resend request after success response lost | Do not accept proof twice; only return prior authorized status. |
| Verifier restarts after consumption | Challenge must not revert to pending. |
| Failover to another instance | Replay state and TTL stay consistent; no second acceptance. |
| Credential revoked while proof is being checked | Recheck before commit, reject. |
| Transaction canceled while request already queued | Do not restore transaction or issue session. |
| Enrollment token used for login | Reject purpose mismatch. |
| Transaction with sensitive content changed after challenge | Do not reuse approval for new content. |
| State store disconnected | Do not fail open, never accept without replay/state check. |

**Controlled testing:** use authorized staging accounts, devices, and environments. Never spam real users or attempt to obtain someone else's OTP codes.

## 15. Three Classic Scenarios

### Scenario A — Valid TOTP Code Yet Page Reports "Expired"

A user types a currently displayed code and the browser reports failure. Two different limits may apply: the **TOTP time step** and the **login challenge TTL**. The code may be valid for the seed/time-step while the challenge has already expired, or vice versa.

**Right handling:** log a generic error code and server-side timestamps, allow the user to start a **new challenge** when eligible; never silently extend the old transaction TTL or reuse an already-accepted code.

### Scenario B — Two Approvals Arrive Together from Phone and Security Key

A user has multiple authenticators and receives two verification prompts for the same session. Both responses are cryptographically valid.

**Desired outcome:** if policy requires **one** proof, the transaction completes **only once** and only one outcome applies to the session. If policy requires multiple factors/co-approvals, the system needs an **explicit multi-evidence model** rather than accepting duplicates via a race.

### Scenario C — Cancel Sent Yet UI Shows Login Succeeded

The user clicks cancel right as an "Approve" response is nearly finished. The Approve request may have committed before Cancel.

**Resolution:** the client must **read authoritative state from the server**; never assume Cancel always wins. If an unintended authentication succeeded, it may be necessary to **revoke the session/result and report the event**. The key invariant is **never having two valid final states simultaneously**.

## 16. Design and Operations Checklist

- [ ] Distinguish **challenge TTL**, **OTP validity**, **session lifetime**, and **authentication freshness**.
- [ ] Bind each challenge to a specific **account, session, purpose, credential, and transaction**.
- [ ] Random nonce/challenge sufficiently strong per method; never use predictable IDs as sole evidence.
- [ ] Server determines deadlines and rechecks at commit; never trust client clocks.
- [ ] Never extend TTL indefinitely on retries, refreshes, or push resends.
- [ ] Challenges have explicit states; expired/cancelled/consumed never resurrect.
- [ ] Each challenge yields **at most one accepted final authentication outcome** per policy.
- [ ] WebAuthn verifies challenge, RP ID/origin, signature, credential, and UV requirement when needed.
- [ ] TOTP/HOTP enforces **per-credential anti-replay**, not only per-transaction.
- [ ] HOTP counters update durably and never decrease across failovers/backups.
- [ ] Push approval verifies device proof; delivered/number matching is not authentication on its own.
- [ ] **Atomic updates/CAS/transactions** exist when multiple verifiers process concurrently.
- [ ] System handles Approve–Cancel, Approve–Expiry, revoke–verify races and duplicate requests.
- [ ] Concurrent transactions on the same account never cross-consume each other's proofs.
- [ ] Retries after lost responses do not reuse proof and do not mint extra sessions.
- [ ] Fail closed if state store fails; TTL cleanup does not replace expiry checks.
- [ ] Rate limits exist per account, credential, transaction, and appropriate context.
- [ ] Recovery/enrollment/step-up enforce exact purposes and create no bypass paths.
- [ ] Audit logs carry investigative metadata without OTPs, secrets, or tokens.
- [ ] Tested at TTL boundaries, multi-node concurrency, restarts/failovers, and replay states.
- [ ] Session state and app privileges elevate only when a **trusted MFA result** satisfies policy.
- [ ] Procedures exist to revoke sessions/credentials when an unintended approval is detected.

**Conclusion:** Expiration and single-use have value only when **enforced server-side at a consistent decision point**. A challenge with a valid signature that is expired, bound to the wrong session, or already consumed must be rejected. When multiple requests arrive together, the system needs atomic updates so **only one valid result wins**, while managing separate anti-replay state for TOTP/HOTP and login sessions. Clear account–session–purpose binding, TTLs, states, retries, and fail-closed behavior keep MFA flows secure even when networks lag, users open multiple tabs, or infrastructure runs multiple verifiers.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C WebAuthn Level 3 — Authentication Ceremony and Challenge Validation](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
