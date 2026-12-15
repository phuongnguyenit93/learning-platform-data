# Atomic Single-Use OTP Consumption Under Concurrent Verification

## 1. Scenario: One Valid Code, Two Requests Both Succeed?

A user enters a one-time password (**OTP**) to complete login. Almost simultaneously, the system receives **two verification requests carrying the same code**: the user may have double-clicked, the browser retried on a network hiccup, or two parties are attempting to spend the same proof. Both requests hit two different application servers.

If each server sequentially performs *read state “unused” → match OTP → mark “used”*, both can read the initial state and both return **success**. Although the code is called “one-time”, it was actually accepted twice.

To prevent this, the system must **consume the OTP via an atomic operation**: deciding “the code is valid and still usable” must be coupled with transitioning to the “consumed” state so competing requests cannot both win.

This lesson belongs to the **One-Time Passwords** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. The content operates at the level of **general security architecture**, unbound to any specific programming language, database engine, or vendor.

After this lesson, you can:

1. Explain why an **unexpired OTP** does not mean an **unused OTP**.
2. Distinguish **race condition / time-of-check-to-time-of-use (TOCTOU)** bugs from invalid or expired codes.
3. Design an **at-most-once successful verification** guarantee even under concurrent requests, multiple servers, and retries.
4. Choose suitable atomic mechanisms: **transactions with row locks**, **conditional updates (compare-and-set)**, or **unique constraints**.
5. Adapt state storage for **on-demand issued OTPs**, **TOTP**, **HOTP**, and **recovery codes**.
6. Test concurrency bugs, network failures, storage failures, and replay paths prior to production rollout.

> **Core rule:** An OTP **must never be accepted a second time within its applicable validity interval**, even if two requests arrive at the exact same instant. Checking code validity and **recording consumption** must form one reliable decision.

## 2. “One-Time” Must Be Defined as an Invariant

For a code or proof `c` tied to an authenticator or challenge `a`, the requirement can be expressed as:

\[
\operatorname{SuccessfulValidations}(a,c,\text{validity interval}) \leq 1
\]

This means **within the scope where the system considers the code the same OTP**, no matter how many requests arrive, **at most one** request can receive a successful verification result. A request may fail because:

- The code is wrong or does not match the authenticator.
- The code expired or falls outside the valid window.
- The code is right yet **already consumed** by another request.
- The challenge was canceled, superseded, meant for another purpose, or not bound to the right session.
- Attempt limits were exceeded or the system cannot verify safely.

**Valid code + unexpired is not enough.** The system must also verify and protect the **unconsumed** state.

### 2.1. Distinguishing Codes, Attempts, and Login Sessions

| Object | Function | Example | What Must Be Managed |
| --- | --- | --- | --- |
| **OTP** | Verification proof within an interval or request | 6-digit TOTP code, SMS code | Valid, unexpired, unused, anti-guessing |
| **Challenge / login attempt** | One specific authentication attempt | Login attempt #123 | Account, purpose, expiration, state |
| **Authenticator** | Factor bound to an account | HOTP token, TOTP app | Seed/key, ID, counter/state |
| **Session/token** | Post-authentication access authority | Session cookie, access token | Issued after sufficient factors, expiry, scope, revocation |

A **session** is meant to be used multiple times by design. Do not confuse reusing a valid session cookie with **verifying an OTP successfully twice**. Conversely, having issued one session does not allow reusing an OTP to mint extra unauthorized sessions.

### 2.2. What Is Atomicity?

An **atomic** operation acts like an indivisible decision over protected state: two requests cannot concurrently transition **the same OTP** from `UNUSED` to `USED` and both succeed.

Atomicity **does not mean** the whole system must serialize every user's OTP one by one. Independent users can verify in parallel; only state tied to **the same OTP / authenticator / challenge** requires proper coordination.

Conceptually:

```text
ISSUED or ELIGIBLE
         |
         | verify valid code + unexpired + unused
         | and record usage in one atomic decision
         v
       CONSUMED
         |
         +--> Subsequent requests: REJECT / ALREADY_USED

Also:
ISSUED --> EXPIRED / REVOKED / BLOCKED
```

These states form a **logical model**. TOTP does not necessarily pre-create an `ISSUED` record for every code; implementation details differ in Section 7.

## 3. How Do Race Conditions Occur?

Consider a flawed design:

```text
if code_valid and otp_status == "unused":
    create_login_session()
    otp_status = "used"
    return_success
```

This is **bug-illustrating pseudocode**, never an acceptable implementation pattern. Two requests can both read `unused` before either writes `used`.

```mermaid
sequenceDiagram
    participant A as Request A / Server A
    participant B as Request B / Server B
    participant DB as OTP State Store
    A->>DB: Read code: unused
    B->>DB: Read code: unused
    DB-->>A: UNUSED
    DB-->>B: UNUSED
    A->>A: Code valid; decide SUCCESS
    B->>B: Code valid; decide SUCCESS
    A->>DB: Write USED
    B->>DB: Write USED
    Note over A,B: BUG: same code accepted twice
```

This is **TOCTOU**: state is checked at time T1, yet conditions can change before the action executes at T2. The bug does not vanish just because individual reads or writes are fast.

### 3.1. Why Are In-Memory Application Locks Insufficient?

An in-process mutex can stop two concurrent requests **inside that exact process**. However, when an application runs multiple workers, containers, regions, or autoscaling, each has its own mutex. Two requests hitting two different instances can still both win.

You need **one reliable state-coordination mechanism** shared by every verifier authorized to accept that OTP, such as a consistent database transaction or a conditional write on an appropriate state store.

### 3.2. “Just Delete the OTP After Issuing the Session” Also Fails

Ordering `create session → delete OTP` is dangerous: the session is already issued while another request can still observe the code as unused. **The consumption decision must be durably committed before treating OTP verification as successful and granting access.**

## 4. Reference Architecture: One Authoritative State Source

```mermaid
flowchart LR
    C1["Client 1"] --> V1["Verifier A"]
    C2["Client 2"] --> V2["Verifier B"]
    V1 --> DB[("OTP / consumption store with atomic operations")]
    V2 --> DB
    DB --> WIN{"One request wins?"}
    WIN -->|Yes| S["Complete auth step; may issue session"]
    WIN -->|No| R["Reject used code / unmet condition"]
```

The architecture must preserve these invariants:

1. **Single decision source:** all verifier instances observe the shared authoritative state, never deciding from stale caches.
2. **Context binding:** the challenge/OTP belongs to the right account, authenticator, purpose, and pending session or transaction.
3. **Verify and consume as one decision:** the same operation or transaction guards the “unused” invariant.
4. **Succeed only after commit:** never report completed authentication before consumption writes commit.
5. **Expiration and attempt limits:** a valid but expired or rate-limited OTP still fails.
6. **Fail closed:** if the state store cannot confirm status, never treat the OTP as valid or skip checks to preserve availability.

You do not need a single centralized store for the entire system, yet **the consumption state of a given authenticator/OTP must be consistently coordinated**. Replay protection is only as strong as the state the verifier truly trusts.

## 5. Pattern 1 — On-Demand Issued OTPs: Transactions and Row Locks

This category covers codes sent over SMS or another channel, or one-time codes issued for **one specific request**. Each challenge carries a unique ID, account, purpose, and expiration.

### 5.1. Minimum Data Fields

A conceptual record may hold:

| Field | Meaning |
| --- | --- |
| `challenge_id` | Unpredictable identifier for the request |
| `account_id`, `factor_id` | Account and registered authenticator |
| `purpose` | Login, action confirmation, or recovery; never mix |
| `request_binding` | Binding to pending request or session |
| `code_tag` | Protected code verifier value, **not plaintext OTP** |
| `expires_at` | Final timestamp allowed for verification |
| `consumed_at` | Null when unconsumed; timestamp once used |
| `failed_attempts`, `max_attempts` | Per-challenge guessing limit, alongside global limits |
| `revoked_at` | Canceled or superseded state, if needed |

Short OTPs like six digits have **low entropy**, so an unkeyed plain hash is not safe storage in every scenario: if the store leaks, attackers can brute-force the whole code space offline. One can use **HMAC with a protected server key** to compute a `code_tag` bound to the challenge; that key must be managed, access-controlled, and rotated per policy. This is a **design pattern**, not a substitute for evaluating credential storage against the real system.

### 5.2. Reference Transaction with Row Locking

The pattern below illustrates a database supporting **row-level locking and transactions**. SQL syntax here is illustrative; exact syntax varies by product.

```text
BEGIN TRANSACTION

row = SELECT challenge_id, account_id, factor_id, purpose,
             request_binding, code_tag, expires_at, consumed_at,
             revoked_at, failed_attempts, max_attempts
      FROM otp_challenges
      WHERE challenge_id = :challenge_id
      FOR UPDATE

IF row does not exist:
    finish_with_failure

IF account/purpose/request_binding mismatch:
    finish_with_failure

IF consumed_at != NULL OR revoked_at != NULL:
    finish_with_failure

IF current_time >= expires_at OR failed_attempts >= max_attempts:
    finish_with_failure

expected_tag = HMAC(server_secret_key,
                    challenge_id || user_submitted_code)

IF NOT constant_time_equal(expected_tag, row.code_tag):
    UPDATE otp_challenges
    SET failed_attempts = failed_attempts + 1
    WHERE challenge_id = :challenge_id
    COMMIT
    finish_with_failure

UPDATE otp_challenges
SET consumed_at = current_time
WHERE challenge_id = :challenge_id AND consumed_at IS NULL

RECORD otp_verification_success (if applicable) in same transaction
COMMIT

ONLY AFTER COMMIT SUCCEEDS:
    finalize_login_attempt_auth_state
    may_issue_session_if_all_factors_satisfied
```

Failure branches in pseudocode must **terminate the transaction properly** (`ROLLBACK` or `COMMIT` depending on whether attempt counters updated); every failure exits without issuing a session. Tag comparison uses an appropriate **constant-time comparison**, without returning messages revealing which portion of a code matched.

Because the row stays locked **throughout checking and updating**, a second request targeting the same challenge must wait. Once the first request commits, the second sees `consumed_at` populated and is rejected. Never hold transactions open across network calls, SMS sending, or slow work: keep locked sections brief and isolated.

### 5.3. Conditional Update (*Compare-and-Set*)

Another approach is a **single constrained conditional write**. Sketched in SQL-like syntax:

```sql
UPDATE otp_challenges
SET consumed_at = CURRENT_TIMESTAMP
WHERE challenge_id = :challenge_id
  AND account_id = :account_id
  AND purpose = :purpose
  AND request_binding = :request_binding
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND failed_attempts < max_attempts
  AND code_tag = :candidate_code_tag
RETURNING challenge_id;
```

**If exactly one row updates**, the request wins consumption; **if zero rows update**, success is denied. Two requests cannot both flip a record from `NULL` to a consumed timestamp when the database executes single-statement writes atomically and consistently.

This is an **illustrative pattern**, not a blanket guarantee for arbitrary databases. It still requires:

- `candidate_code_tag` is computed from the **exact contextual data** using a verifier-managed secret key.
- Failed attempt limits update **atomically** on wrong-code paths; never allow unlimited guesses merely because the statement returned 0 rows.
- The database provides **proper conditional-write semantics**; `RETURNING` output or affected row counts must be checked.
- If strict **constant-time comparison** is needed rather than SQL tag matching, use `SELECT ... FOR UPDATE` with verifier-side comparison.
- Never issue a session until the write **cleanly commits**.

### 5.4. Why a Unique Constraint Alone Is Not Always Enough

One can maintain an `otp_consumptions` table with a unique key on `challenge_id`. When two transactions try inserting `challenge_id`, at most one insert commits while the other hits a duplicate-key error. This works well **if every verification path must pass that insert before granting access** and transactions handle errors/rollbacks properly.

However, adding a unique index while **still issuing sessions before the insert commits** fails to protect access. Unique constraints protect **data**, while session-issuing logic must obey the atomic operation's outcome.

## 6. Pattern 2 — Issued OTPs: Lost Responses and Retries

Even when a system accepts OTPs strictly once, users can encounter a confusing situation:

1. Request A verifies a valid OTP and successfully commits `CONSUMED`.
2. Network drops before the browser receives the response.
3. The browser retries Request A or the user clicks submit again.
4. Request B is rejected because the code is already used.

That is **not proof that the atomic mechanism is broken**. On the contrary, “used codes cannot be accepted again” is the correct security behavior.

### 6.1. Distinguishing Transport Retries from Second OTP Verifications

- **Transport retry:** the user wants the result of an already-executed authentication.
- **Re-verifying OTP:** asking to consume an already-spent proof a second time.

Systems can improve UX via an **idempotency key** or `request_id` bound to **the exact login attempt and legitimate client/session**. Upon receiving an exact retry of a succeeded request, the server can return the **saved outcome state** after verifying caller identity and authorization, **without re-verifying the OTP and without minting an extra independent session**.

**Caution:** Never design “already consumed, yet anyone knowing the code and idempotency key gets a session/token”. Retrieved outcomes must be securely bound to the original request. If that binding cannot be guaranteed, the safer approach is requiring **a fresh OTP**.

### 6.2. Three Response States to Distinguish

| Actual State | Situation | Handling |
| --- | --- | --- |
| **Commit did not occur** | Transaction rolled back before consumption | Can verify again if OTP remains unexpired/unused and policy permits |
| **Commit occurred** | OTP consumed, response dropped | Do not re-verify; recover bound request result or require fresh OTP |
| **Commit status unknown** | Network failure between verifier and store | Must **query authoritative state** before deciding; never guess success/failure |

This rule relates to **transaction durability**: seeing a client timeout does not tell you whether the datastore transaction committed or not.

## 7. TOTP: No Per-Step Issuance Record

**Time-based One-Time Password (TOTP)** relies on a shared secret and time value. A verifier may compute valid codes for a few steps around now to absorb clock skew. There is no pre-existing record saying “issued TOTP code 123” before the user types it.

That changes how consumption works compared to server-issued OTPs: the verifier must **remember which OTP/time unit has already been accepted** for that **specific authenticator**.

### 7.1. TOTP Verification Conditions

A sound verification requires:

1. Identifying the `factor_id` registered to the account without mixing another user's seed.
2. Selecting allowed time window and clock skew per policy.
3. Checking the code against the **exact authenticator**.
4. Confirming the corresponding code **has never been successfully used** within its validity span.
5. Recording consumption **atomically** before granting success.
6. Enforcing attempt limits at the account/authenticator level, not just per request.

**TOTP correctness is not just the formula.** RFC 6238 explicitly states a verifier **must not accept a second try of an OTP after its initial successful verification**.

### 7.2. Two State Representation Models

| Model | Stored State | Pros | Considerations |
| --- | --- | --- | --- |
| **Last accepted time step** | `last_accepted_step` per authenticator | Compact; conditionally updatable to increase only | Can reject valid codes from an earlier step; must handle skew, sync, and code collisions |
| **Set of still-valid consumed steps/values** | Accepted values stored as protected tags with TTL | Directly captures “this code is unused” in window | Needs unique constraint, cleanup, and avoiding plaintext OTPs |

With `last_accepted_step`, a **monotonic counter update** can be used:

```text
matched_step = validly_verified_time_step

UPDATE authenticator_state
SET last_accepted_step = matched_step
WHERE factor_id = :factor_id
  AND last_accepted_step < matched_step

SUCCEED ONLY IF exactly one row updated.
```

This is pseudocode: initial null steps, locked/revoked states, and window checks must precede writes. The “strictly increasing” approach may **intentionally reject** a code from a previous step still inside the window once a newer step has been accepted. That is typically a safe trade-off, though it should be documented for UX, clock-skew testing, and device compatibility.

### 7.3. Why “Unique by Time Step” Does Not Cover Every Case

Six-digit TOTP has a finite code space. **Rarely but possibly**, two different time steps generate the exact same digit string. When validation windows overlap, a verifier must not re-accept **the exact same still-valid OTP** merely because a subsequent check matched it at another time step.

Thus, if using a `(factor_id, step)` consumption table, define how to:

- Pick the matched step among permitted steps.
- Block the exact accepted OTP value from succeeding twice **within its validity interval**.
- Bind single consumption to the right authenticator and window policy.
- Maintain atomicity when concurrent requests pick **different matching steps**.

One option is storing an **HMAC tag of the accepted code bound to the factor** across the full validity interval and using a **unique constraint or conditional insert** on consumption, alongside time-step checks and retry limits. Never store plaintext TOTPs in keys, logs, or tables. Tag TTL must span the **entire interval during which the code could still be accepted**, including permitted skew.

### 7.4. Clock Adjustments and Expiration

- Verifier and authenticator clocks must stay within allowable skew.
- Overly wide windows increase guessable codes and complicate replay protection.
- Parallel verifiers must share consistent window policies so one does not accept a code already marked used by another.
- During clock sync or time-infrastructure incidents, never “widen the window indefinitely” to preserve login rates.

**Never assume that because a TOTP shows freshly on screen, retrying a previously used identical code becomes valid.** The same code within its validity span must obey consumption state.

## 8. HOTP: Counters Must Also Update Atomically

**HMAC-based One-Time Password (HOTP)** uses a **counter** instead of time. The verifier may inspect a forward counter range to handle tokens that generated unused codes.

If two requests verify a valid HOTP concurrently and both read the old counter, both could accept the code before the counter increments. Hence, **verifying the code and advancing the counter form one atomic decision**.

Logical example:

```text
BEGIN TRANSACTION
    LOCK authenticator_state FOR factor_id
    verify_factor_not_revoked
    find matching counter within allowed range
    if no match or attempt limit exceeded: reject
    allow matched counter ONLY IF HIGHER than consumed counter
    update last_accepted_counter = matched counter
COMMIT
accept verification only after commit
```

A **conditional update** or CAS can replace row locks if the datastore enforces updates **conditioned on exact current state**. If Request A consumes a higher counter first, Request B waiting with the stale counter **must not succeed** when its turn arrives.

HOTP requires a **counter resynchronization** workflow when device and verifier drift apart. This is a sensitive flow: never let users roll counters backward arbitrarily or bypass verification controls. Check RFC 4226 for look-ahead window and resynchronization details.

## 9. Recovery Codes: Each Code Is Usable Once

**Recovery codes** serve as backups when the primary authenticator is unavailable. Systems often issue multiple backup codes, each usable independently **exactly once**.

Possible management pattern:

```text
recovery_codes:
    account_id
    code_verifier
    consumed_at = NULL

Verification request:
    find valid code belonging to exact account
    verify unused + unrevoked
    UPDATE consumed_at conditioned on consumed_at IS NULL
    accept ONLY IF update commits successfully
```

If stored hashed, choose a **method matching recovery-code entropy** and database leak threats. Recovery codes should be generated with **sufficient randomness**; they can be stored as non-recoverable verifiers when properly designed.

When a code is used:

- Invalidate **that exact code** immediately.
- Log and notify the account owner of the significant event.
- Enforce attempt limits and full recovery policies.
- Never let users merely guess or reuse old codes to recover.

Printed recovery codes aid restoration, yet **that does not make each code a “possession factor”**. Recovery is an **alternate path with distinct risks** requiring commensurate protection.

## 10. Implementation Patterns That Usually Fail Atomicity

| Pattern | Problem | Proper Alternative |
| --- | --- | --- |
| `SELECT used=false`, verify, then `UPDATE used=true` without lock/tx | Two requests both read stale state | Row-locked transaction or conditional update |
| Storing `used` only in one server's RAM | Multi-instance and restarts break consistency | Shared authoritative state store |
| Checking OTP then issuing session before marking used | Creates duplicate privilege-grant window | Commit consumption before granting access |
| Timed distributed lock with no record-level CAS | Expired lock or crashed holder lets two proceed | Conditional write/unique constraint; fencing if needed |
| Reading from lagging cache/replica to decide `unused` | Verifier can read stale state | Consistent reads/writes at decision source |
| Inserting `used` rows without a unique constraint | Two inserts can both succeed | Properly scoped unique key and commit check |
| Saving only TOTP `last_step` while ignoring cross-step value collisions | Same code accepted across colliding steps | Consistent step selection and value/step dedupe |
| Checking only expiration without storing consumption state | Valid unexpired codes can be replayed | TTL **and** single-use state |
| Checking “used yet?” without limiting guesses | Leaves OTP open to brute force | Synchronized server-side attempt counters/throttling |
| “Bypass OTP” if DB times out | Completely drops replay and factor checks | Fail closed, show error and safe retry option |

### 10.1. Can Redis and Key-Value Stores Be Used?

Yes, provided **conditional writes are atomic on the authoritative store**. For instance, for a validly verified OTP tag, `SET key value NX EX ttl` lets only the **first request** create the key; subsequent requests fail because the key exists.

```text
verify_OTP_cryptographically_and_temporally

key = "consumed:" || factor_id || ":" || HMAC(secret, OTP)
won = atomic_SET_if_absent(key, "used", ttl=remaining_validity)

accept only if won == TRUE
```

This is a **conceptual pattern**, not production-ready code. You must address attempt limits, binding, TTL covering the full valid window, keeping plaintext OTPs out of keys, and **result durability during failovers**.

An atomic command on **one Redis primary** does not guarantee the write replicated durably to the next primary under asynchronous replication or failover. If strict guarantees are required that “a code is never re-accepted” across cluster/multi-region failures, choose storage and commit confirmations **meeting required consistency/durability guarantees**, rather than relying solely on single-command atomicity in healthy clusters.

### 10.2. Running Across Multiple Regions

An active-active model using **eventually consistent** replication can let two regions both see a code as unused and both grant access. Solutions include **routing to a single decision source**, **per-authenticator single-writer**, or databases offering appropriately consistent conditional writes.

Never patch this by “syncing state after login”, because access may already have been granted in both regions.

## 11. Anti-Guessing Must Share the Atomic Boundary

OTPs typically have a finite value space; e.g., six digits have at most one million combinations. If the verifier permits continuous guessing, an OTP can be guessed before expiring.

**Single-use does not replace rate limiting.** Specifically, recording `used` on success without updating failures in a shared store allows high-volume guessing across instances.

Policies should address:

- Limiting tries **per challenge** and **per account/authenticator**.
- Rate limits or anomaly detection by IP/device where suitable, never relying on IP alone.
- Updating failure counters **atomically**, avoiding two wrong requests seeing the last retry remaining.
- Appropriately short lifetimes; revoking old codes on re-issuance per policy.
- Anti-enumeration and consistent errors; never reveal “code right but used” to unauthorized callers.
- Sensible lockout/recovery rules so lockouts cannot be weaponized into denial of service against legitimate users.

**Never hold database locks while sending email/SMS**, waiting for user input, or calling external services. Challenge creation/replacement needs its own transaction, while **verification and consumption** need a brief, crisp transaction.

## 12. Granting Access Post-Consumption: OTP Alone Is Not All of MFA

A valid OTP proves only **its corresponding verification step**. The system must still verify **other factors** and state of **the same login attempt** before issuing a session.

```mermaid
flowchart TD
    A["Receive code + login attempt context"] --> B{"Right account, factor, purpose, expiry, attempts?"}
    B -- No --> X["Reject"]
    B -- Yes --> C["Match code and attempt atomic consume"]
    C --> D{"Consume commit succeeded?"}
    D -- No --> X
    D -- Yes --> E["Update login attempt: OTP factor completed"]
    E --> F{"All factors and policy satisfied?"}
    F -- No --> G["Await remaining factor or reject"]
    F -- Yes --> H["Create new session with allowed privileges"]
```

If **recording OTP consumption** and **recording auth completion state** live in the same database, place them in one transaction. If session/token minting runs in a separate service, never assume sequential cross-service calls are atomic. Design **committed authentication state**, safely queryable request outcomes, reliable messaging, and proper compensation.

**Never “roll back `consumed` status”** just because session creation failed: letting a spent OTP become reusable opens replay windows. Instead, support safe retries bound to the original request or ask for a fresh OTP.

## 13. Concurrency and Failure Testing Matrix

Run tests strictly on **authorized lab/staging accounts, devices, and environments**, never on others' accounts or unapproved production systems. Use dummy/test OTPs and secret-scrubbed logs.

| Test ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| **C1** | Two requests with same valid code hit one instance near-simultaneously | **At most one** request verifies successfully |
| **C2** | Two requests with same code traverse two different instances | Still **only one** request succeeds |
| **C3** | Many near-simultaneous requests targeting one challenge | At most one consumption commit / authorized grant |
| **C4** | Valid code resubmitted after initial success | Rejected as used, or returns safely bound retry result only |
| **C5** | Same OTP tried for different account, purpose, or login attempt | Fails context/binding checks |
| **C6** | Two distinct OTPs for two independent users | No absurd system-wide lockouts; each follows own state |
| **C7** | Concurrent wrong codes right at attempt limit | Counters/lockout enforce policy strictly |
| **T1** | Valid TOTP for same time step sent twice | Second attempt rejected |
| **T2** | TOTP at window edge and permitted clock skew | Never re-accepts same code; consistent window enforcement |
| **T3** | Same TOTP matching multiple steps inside window | Dedupe blocks accepting same value twice |
| **H1** | Two HOTP requests relying on same stale counter | Only one consumption advances counter |
| **R1** | Recovery code used then retried | Old code rejected; remaining unused codes work per policy |
| **F1** | DB fails before commit | Never reports OTP success or mints session from uncommitted state |
| **F2** | DB commits consumption yet client response drops | Never re-accepts OTP; safe retry handling works |
| **F3** | Instance/region failover after recording consumed | Committed consumption state persists per security SLA |
| **F4** | State store unreachable | **Fail closed**, clear notice and valid retry path |
| **P1** | OTP matches yet first factor incomplete | Never mints MFA-authenticated session |
| **P2** | Request consumed code yet attempts different privileged action | Cannot reuse that OTP for another purpose |

### 13.1. How to Test Concurrency Properly

Do not run two requests sequentially and declare “safe”. Create **true time overlap** in the test environment so competing requests contend over the same state. To prove thoroughness, repeat across many runs and verify at **two layers**:

1. **Returned responses:** how many requests reported success.
2. **Actual persisted state:** how many verification events committed and how many sessions/privileges were granted.

Check **both**, because a response might drop after a transaction committed, or an app might return an error after already granting access due to a downstream bug.

### 13.2. Evidence of Compliance

A test report should document:

- OTP type, storage model, instance count, and consistency properties.
- Concurrent request count, success count, consumption commit count, and issued session count.
- Timestamps, expiration state, clock skew policy, and attempt counters.
- Outcomes under failover, timeout, and retry.
- Logs confirming contention handling, already-used rejections, and store errors.

**Never store active OTPs, seeds, recovery codes, session cookies, or plaintext tokens** in test artifacts.

## 14. Operations: Monitoring, Error Handling, and Incident Response

| Signal | Possible Indication | What to Do |
| --- | --- | --- |
| Frequent rejections of already-consumed codes | Legitimate retries, double-clicks, or replay | Check request IDs, timing, and context; avoid assuming every case is an attack |
| Two requests both report success for one code | **Single-use guarantee incident** | Investigate transactions, datastore, factor scope, and issued sessions |
| Rising latency / lock contention | OTP transactions holding locks too long, hot accounts | Measure tx duration, move network calls outside locks, narrow lock scope |
| Divergent results across instances/regions | Inconsistent cache/replication | Inspect read/write paths, failover, and authoritative source |
| Continuous retries after timeouts | Dropped responses or unclear UX | Provide safely queryable request status and clear messaging |
| Surge in wrong OTP attempts | Brute force, clock error, or UX bug | Rate-limit, investigate traffic, avoid blindly locking everyone |
| Valid codes rejected near time boundaries | Clock skew / overly tight window or dedupe state | Inspect NTP, time policies, and consumption logic |

### 14.1. When Duplicate OTP Acceptance Is Detected

1. **Contain** affected authenticators, challenges, systems, and timeframes.
2. **Stop further privilege grants** via the flawed verification path; never disable consumption checks just to “keep logins working”.
3. **Audit and revoke invalid sessions** minted from duplicate verifications per incident policy.
4. **Fix the atomic condition** or broken replication/cache architecture.
5. **Run regression tests** C1–C4, F1–F3, and relevant TOTP/HOTP cases.
6. **Monitor for recurrence**, update response runbooks, and fulfill notification duties if accounts/data were impacted.

Atomic OTP consumption does not replace session protection, phishing defense, or recovery security. A single-use code can still be **relayed in real time on its first use**, or a session token can be stolen **after** MFA succeeds.

## 15. Practical Exercises and Reasoning Questions

### Exercise 1 — Spot the TOCTOU Bug

A system executes `SELECT status` → check code → issue session → `UPDATE status=used`. Two requests arrive at two instances simultaneously. Draw a timeline explaining how two successes occur, then propose an appropriate transaction or conditional update.

### Exercise 2 — Design an OTP Challenge Table

Design minimal fields for an on-demand login OTP. Show which fields bind account/purpose/session, which enforce expiration and consumption, and which cap guessing. Explain why six-digit OTPs should never be stored in plaintext or via an unprotected plain hash.

### Exercise 3 — Predict Outcomes for Two Requests

Requests A and B carry the same valid code:

- A starts a transaction and locks the row.
- B starts and waits on the row.
- A commits `consumed_at`.
- B proceeds.

What state does B see, and why must B not return success?

### Exercise 4 — Compare TOTP and HOTP

Explain why TOTP does not necessarily pre-create per-event issuance rows while HOTP must maintain a counter. Propose an atomic state pattern for each. Describe the case where **the same TOTP matches multiple steps** in a window.

### Exercise 5 — Retries on Network Drop

OTP consumption committed successfully yet the response dropped. Design UX so the user is not stuck: inspect bound request status without leaking sessions to unauthorized callers, or ask for a fresh OTP. Why should the old code never be “reset back to unused”?

### Exercise 6 — Two Geographic Regions

Each region holds an OTP state replica with lagging replication. Explain why two regions can both accept one code and propose using a consistent decision source. Note the resulting latency and availability trade-offs.

### Exercise 7 — Recovery Codes

A backup code is sent concurrently to two recovery endpoints. If both succeed yet only one `used` record remains at the end, is that a valid control? Explain and fix the commit model.

### Exercise 8 — Define Test Criteria

Write a test checklist covering: concurrent identical codes, expired codes, exceeding failure limits, cross-purpose requests, TOTP boundary cases, store failures, failovers, and pre-commit session grants. For each case, state the **expected response** and **actual persisted evidence** to verify.

### Self-Assessment Questions

1. What is a TOCTOU bug in OTP verification?
2. Why doesn't a TTL guarantee an OTP is used only once?
3. Is a single-server mutex enough in multi-instance deployments?
4. What does `SELECT FOR UPDATE` protect when inside a proper transaction?
5. When does a conditional update count as winning?
6. Why must affected row counts or unique insert outcomes be checked?
7. How does TOTP consumption state differ from server-issued OTPs?
8. What must be stored so HOTP never re-accepts old counters?
9. When commit succeeds yet the response drops, should the OTP be reused?
10. Does Redis `SET NX` guarantee replay protection across all failovers?
11. Why must failed attempt counter updates be atomic?
12. Does successfully consuming an OTP mean all MFA requirements to issue a session are met?

## 16. Answer Hints and Evaluation Criteria

**Exercise 1:** Both requests read `UNUSED` before either writes, letting both mint sessions. Place validation and state transition inside one row-locked transaction or conditional update permitting **at most one successful commit**.

**Exercise 3:** Once unblocked, B must read A's committed state: non-`NULL` `consumed_at`. B is rejected, even though the code remains correct and unexpired.

**Exercise 4:** TOTP is computed from secret and time; accepted steps/OTPs must be tracked. HOTP relies on a counter, so it must advance monotonically in an atomic operation. A TOTP window can span two steps producing **the exact same code string**, so locking only `step` misses cross-step duplicate-value cases.

**Exercise 5:** Never flip an old OTP back to `UNUSED`. Separate transaction outcomes from response delivery; recover **the exact request's** outcome via a securely bound mechanism or require a new code.

**Exercise 6:** Eventual consistency lets both regions read `unused` independently. Use single-writer routing or a strongly consistent conditional-write store, accepting architectural latency/availability trade-offs.

**Exercise 7:** Incorrect: **two acceptances** violate single-use even if final storage shows one `used` state. Enforce consumption **before** returning success or granting privileges.

A complete solution must clearly specify:

1. **Unique scope** protected (challenge/factor/code/validity window).
2. **Commit/linearization point** deciding the winner.
3. **Failure behavior** for trailing or wrong-context requests.
4. **Grant ordering:** strictly after consumption commits, never before.
5. **Concurrency test evidence** across both responses and actual state/sessions.

## 17. Summary

A one-time password is truly “one-time” only when the system guarantees **a single successful consumption is recorded atomically** under all concurrent verification scenarios. Checking validity, expiration, and “unused” as separate uncoordinated steps is a classic source of **race conditions**.

For on-demand OTPs, use **row-locked transactions**, **conditional updates**, or properly scoped **unique constraints**. For **TOTP**, store and synchronize accepted steps/values; for **HOTP**, advance counters atomically; for **recovery codes**, invalidate each code upon first use. Regardless of datastore, verifiers must rely on a **consistent state source**, never mint sessions before consumption commits, and **fail closed** whenever state cannot be verified.

Finally, single-use addresses only **OTP proof replay**. Complete MFA evaluation must also examine phishing resistance, session/token protection, attempt limits, authenticator replacement, and account recovery workflows.

### References

- [IETF RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): time steps, validation windows, and requirement never to re-accept verified codes.
- [IETF RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): counter-based verification, look-ahead, and synchronization.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): OTP authenticators, replay resistance, verifiers, and assurance requirements.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, authenticator lifecycle, and replay prevention.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, OTP, recovery, and implementation risks.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): verification, attempt limits, and related controls.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): binding proofs to purpose and sensitive actions.
