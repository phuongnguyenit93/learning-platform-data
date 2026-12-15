# Single-Use Challenge Consumption and Preventing Concurrent Verification Races

Suppose a user receives a one-time code (OTP), enters the valid code, and clicks **Confirm**. Over a slow network, the browser automatically resends the request; simultaneously, another request from a second device carries the same code. If both servers check "code valid, unused" before either updates state, **both may accept the same proof**.

That is a **verification race** flaw. It does not necessarily stem from weak cryptography: the OTP may be sufficiently random, the WebAuthn signature may be valid, and the challenge lifetime may be short. The flaw occurs because transitioning **"valid proof" → "challenge consumed"** is not performed consistently.

This lesson belongs to the **Secure Authentication Flow Design** chapter of the module on the nature of Multi-Factor Authentication (MFA). It analyzes general security principles for one-time codes, authenticator apps, push, and challenge-based cryptography, **independent of programming language, database engine, or vendor**.

**Learning objectives:**

- Understand "single use" as a **verifier state rule**, not merely a property of a code string.
- Distinguish **challenge**, **response/proof**, **login session**, and **credential**.
- Identify replay, double-submit, race condition, TOCTOU, and stale-read flaws in multi-server systems.
- Design states, verification preconditions, and **atomic state transitions** via transactions or compare-and-swap.
- Apply principles to out-of-band OTPs, TOTP, HOTP, WebAuthn, and push approvals.
- Test concurrency, retries, timeouts, crashes, and infrastructure failovers without granting privileges twice.

## 1. What Does "Single-Use Challenge" Mean?

In an MFA flow, a service typically issues a **specific verification request**. This request may carry:

- A random code sent to an out-of-band channel.
- A random challenge for an authenticator to sign.
- A push approval prompt bound to a session and action.
- An expected HOTP counter position or TOTP time step.

A challenge is **consumed** once the service accepts corresponding proof and prevents that same request from generating any further authentication event.

This differs from claiming "codes never repeat." Six-digit codes have a finite space and can repeat randomly; in HOTP/TOTP, code values can match across different counters or times. **Single use is a verification condition tied to exact context and state**, not a promise that a character string appears once in history.

### Four Entities Never to Merge Into One

| Entity | Purpose | What Must Be Controlled |
| --- | --- | --- |
| **Challenge** | An authentication request issued for a session/action | Right subject, purpose, expiry, state, attempt count |
| **Proof/response** | OTP, signature, or confirmation response | Right method, right challenge, no replay |
| **Credential** | Public/private key, TOTP/HOTP secret, or device linkage | Active, unrevoked, issued to right account |
| **Session/transaction** | Login session or protected operation | State elevated only after valid proof acceptance |

For example, a **cryptographically valid WebAuthn signature** must still be rejected if its challenge was already used. An **unexpired SMS code** must still be rejected if an earlier verification already consumed the challenge.

## 2. Threat Model: What Does the Adversary Want?

An adversary's goals may include:

1. **Replay:** capturing a once-valid OTP or confirmation message and resubmitting it.
2. **Racing the real user:** relaying a code from a phishing site and verifying ahead of the user.
3. **Racing two requests:** sending the same proof nearly simultaneously so both get accepted.
4. **Switching context:** using proof issued for session A to complete session B or another transaction.
5. **Exploiting stale state:** hitting a node reading a replica that has not yet received consumed state.
6. **Exploiting recovery errors:** abusing rollbacks, restarts, or disconnects so the service thinks a challenge was never used.

**Non-attack scenarios** must also be handled safely: users double-clicking, networks retrying requests, mobile apps retrying after timeouts, duplicate push webhooks, or two tabs verifying together.

**Design goal:** whether caused by an attacker or flaky networks, **only one accepted verification transition** occurs per single-use context.

## 3. Classic Bug: Check First, Write Later

Consider a service storing state:

```text
challenge = CH-42
status    = PENDING
expires   = valid
otp_match = true
```

An unsafe implementation:

```text
IF challenge.status == PENDING AND otp_is_correct:
    issue_authenticated_session()
    challenge.status = CONSUMED
    save(challenge)
```

Two requests `R1` and `R2` arrive concurrently:

| Time | Request R1 on Node A | Request R2 on Node B |
| --- | --- | --- |
| t1 | Read `PENDING` | |
| t2 | | Read `PENDING` |
| t3 | Verify OTP valid | |
| t4 | | Verify OTP valid |
| t5 | Issue first authenticated session | |
| t6 | | Issue second authenticated session |
| t7 | Write `CONSUMED` | |
| t8 | | Write `CONSUMED` |

The final database record may read `CONSUMED`, yet **two sessions were issued**. Inspecting the record afterward easily looks error-free.

This is **time-of-check to time-of-use (TOCTOU)**: a condition checked at read time is no longer guaranteed true when the side effect occurs.

**The fix is not "write faster" or "shorter TTL,"** but giving the consumption decision **an atomic state-transition point** and issuing authentication outcomes strictly from that winning decision.

## 4. Lifecycle of a Challenge

A minimal model:

```mermaid
flowchart TD
    A["ISSUED"] --> B["PENDING"]
    B --> C{"Verify"}
    C -- "Wrong, retries left" --> B
    C -- "Valid and commit succeeds" --> D["CONSUMED"]
    C -- "Attempt limit exceeded" --> E["BLOCKED"]
    B -- "Expired" --> F["EXPIRED"]
    B -- "Canceled or replaced" --> G["CANCELLED"]
    D --> H["Never reuse"]
    E --> H
    F --> H
    G --> H
```

Illustrative states:

| State | Meaning | Accept New Proof? |
| --- | --- | --- |
| `PENDING` | Awaiting proof; unexpired and unblocked | Yes, if all other conditions pass |
| `CONSUMED` | One successful verification decision recorded | No |
| `EXPIRED` | Past service-clock deadline | No |
| `CANCELLED` | User/service canceled or replaced challenge | No |
| `BLOCKED` | Anti-guessing or anti-abuse policy blocked | No |

A separate `ISSUED` state is optional; systems may initialize straight to `PENDING`. What matters is that **terminal states never revert to PENDING** upon duplicate requests, node restarts, or delayed messages.

### Invariants to Protect

- A challenge is **accepted successfully at most once**.
- Only proof matching **right account, session/action, credential, and purpose** can move it to `CONSUMED`.
- `CONSUMED`, `EXPIRED`, `CANCELLED`, and `BLOCKED` never yield a new authentication from the same challenge.
- When a credential is revoked or account disabled, pending challenges must not bypass policy.
- A challenge does not stay valid simply because of switching nodes, page reloads, or SMS resends.
- Attempt limits and anti-abuse rules must count **consistently** even when many bad requests arrive together.

## 5. Minimum Data for a Challenge

A logical record may include:

```yaml
# Illustrative, not a product standard schema.
challenge_ref: "ch-example-42"
account_ref: "acct-017"
session_ref: "login-session-55"
purpose: "LOGIN_MFA"
credential_ref: "cred-otp-3"
status: "PENDING"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:03:00Z"
failed_attempts: 0
version: 7
consumed_at: null
```

These fields bind:

- **Account:** owner authorized to complete.
- **Session:** login session or operation context that spawned the request.
- **Purpose:** login code cannot confirm adding a factor or another transaction.
- **Credential:** proof comes from an authorized factor.
- **Deadline:** evaluated by service time, not client clocks.
- **Status/version:** supports single-use decision and prevents lost updates.
- **Attempt counter:** controls code guessing.

`challenge_ref` is usually a **reference** to look up the request; never treat knowing this reference alone as sufficient authentication. If an action-capable token is used, treat it as a secret and bind/limit it appropriately.

**Never store live OTPs, TOTP secrets, private keys, or raw session cookies in audit events.** When storing verification material for small-space random OTPs, do not assume plain hashing protects against offline brute force if the database leaks. Use appropriate mechanisms such as protected server-keyed verifiers alongside TTL and attempt limits.

## 6. Verification Conditions: Valid Proof Is Not Enough

Acceptance must simultaneously verify:

1. Challenge exists and belongs to the **right account/tenant** per trusted source.
2. Requesting session or transaction matches the context bound to the challenge.
3. Purpose and method type are permitted by policy.
4. Challenge is unexpired per **service clock**.
5. Status remains `PENDING` and attempt budget is not exceeded.
6. Credential is active, neither revoked nor temporarily locked.
7. OTP/signature/push response passes **method-appropriate protocol checks**.
8. Risk conditions, supplemental auth, and execution permissions still hold at commit time.
9. The service **claims single-use consumption** before finalizing authentication effect.

A request can present valid proof yet fail step 9 because **another request already consumed the challenge**. That case must **deny creating a new authentication**, never "re-accept for convenience."

### Expiration and Single Use Are Two Separate Conditions

- **Expiry:** after `expires_at`, reject even if the code was never used.
- **Consumption:** once accepted successfully, reject reuse even if the TTL still has time left.

Checking expiry without consumption lets a live code work repeatedly. Checking consumption without expiry lets an unused code linger indefinitely.

## 7. Atomic State Transition: The Single Decision Point

The core idea is that only one request may turn `PENDING` into `CONSUMED`.

### Approach A — Transaction with Record Locking

Inside a suitable data transaction:

1. Lock the challenge record or apply equivalent read/write control.
2. Recheck status, expiration, account, session, and preconditions.
3. Verify proof, or verify prior check remains valid for the locked data.
4. Write `CONSUMED`, timestamp, and permitted outcome.
5. Commit; only the request with a valid commit proceeds to authentication effects.

This is easy to reason about, though holding locks during slow cryptography or network calls can bottleneck. At scale, separate precomputation from **rechecking mutable state right at commit**.

### Approach B — Compare-and-Swap (CAS) or Conditional Update

An illustrative conditional update:

```sql
-- Conceptual example; syntax and guarantees depend on data store.
UPDATE auth_challenges
SET status = 'CONSUMED',
    consumed_at = :server_now,
    version = version + 1
WHERE challenge_ref = :challenge_ref
  AND account_ref = :account_ref
  AND session_ref = :session_ref
  AND purpose = :purpose
  AND status = 'PENDING'
  AND version = :expected_version
  AND expires_at > :server_now;
```

After execution:

- If **exactly one row updated**, this request won consumption rights, *provided* proof verification and all other checks passed.
- If **zero rows matched**, grant no authentication from this request; it was already used, expired, canceled, or context-mismatched.
- If the data store returns an ambiguous commit result, **never guess** and never auto-issue a session. Read state consistently and handle retries.

This illustrates a synchronization pattern; a single SQL statement **does not prove the entire protocol safe**. Ensure `:server_now` is trusted and neither proof nor account/credential changed unsafely between verification and commit.

### Why Is "Disabling on the Frontend" Insufficient?

Disabling the Confirm button after one click helps UX, yet:

- Another client can still send requests.
- An attacker can call the API directly.
- Apps may auto-retry on timeout.
- Two queue workers may still run concurrently.

**Single-use must be enforced at the verifier and state store**, never solely on screen.

## 8. Pseudocode for Concurrency-Safe Verification

General pattern:

```text
VERIFY_CHALLENGE(trusted_session, challenge_ref, proof):
    context = VERIFY_SESSION_AND_ACCOUNT(trusted_session)
    ENFORCE_REQUEST_RATE_LIMITS(context)

    challenge = LOAD_CHALLENGE(challenge_ref)
    REQUIRE challenge.belongs_to(context.account)
    REQUIRE challenge.is_for(context.session, expected_purpose)
    REQUIRE challenge.status == PENDING
    REQUIRE SERVER_NOW < challenge.expires_at
    REQUIRE ATTEMPT_BUDGET_PERMITS(context, challenge)

    proof_valid = VERIFY_PROOF_FOR_CREDENTIAL(challenge, proof)
    IF NOT proof_valid:
        ATOMICALLY_INCREMENT_FAILURE_COUNTERS()
        RETURN REJECT

    # Another request may have changed state during computation.
    ATOMICALLY:
        current = RELOAD_AND_GUARD(challenge_ref)
        REQUIRE current.status == PENDING
        REQUIRE SERVER_NOW < current.expires_at
        REQUIRE current.account/session/purpose == trusted_context
        REQUIRE credential_and_account_still_allowed
        REQUIRE relevant_attempt_and_risk_policies_still_pass
        REQUIRE matching_proof_is_valid_for_current_challenge
        MARK current AS CONSUMED
        RECORD_ONE_ACCEPTED_AUTHENTICATION_DECISION

    IF ATOMIC_COMMIT_SUCCEEDED:
        COMPLETE_SESSION_OR_OPERATION_PER_DURABLE_DECISION()
        RETURN SUCCESS
    ELSE:
        RETURN REJECT_OR_SAFE_RETRY_STATUS
```

Notes:

- This is **principle-level pseudocode**, not complete code. How failure counters increment atomically, locking, signature validation, and session creation depend on architecture.
- Avoid taking a **whole-account lock** on every verification unless needed; that causes contention. Prefer locking/guarding the exact single-use unit.
- If proof is verified before the transaction, ensure state, credential, challenge, and policy did not change in ways invalidating that check.
- Never accept a challenge simply because the request carries `proof_valid=true`. That must be computed by a trusted verifier, never client-supplied.

### What Must Be Consistent Together?

Transitioning `PENDING → CONSUMED`, recording one accepted authentication decision, and activating the session/action must share a **reliable consistency relationship**. If stored separately, design coordination protocols or durable decision logs; never assume separate components share a single transaction.

## 9. Session Issuance After Consumption: Avoiding Two Opposite Bugs

Failures can occur between "consuming challenge" and "establishing authenticated session."

### Bug A — Issuing Session Before Commit

If the system mints and sends a new session/token **before** writing `CONSUMED`, a persistence failure or parallel request can yield multiple issued authentications from one challenge.

**Principle:** never publish a valid session from proof checking before consumption ownership is durably established.

### Bug B — Consumed, Then Crash Before Responding

If state became `CONSUMED` yet the server crashes before replying, the user sees a timeout even though verification succeeded. This is a **reliability and UX** problem, not a reason to re-accept the proof.

Architecture-dependent mitigations:

- Persist a **durable authentication decision** bound to the authorized session/request, then finalize session issuance consistently.
- Let the exact authorized context **query completion status**, without letting strangers turn `CONSUMED` into a fresh challenge.
- Use idempotency keys and tightly scoped outcomes where design permits; prevent replays from minting extra tokens or another session.
- Simpler yet, require starting a **new challenge** if responses cannot be safely recovered.

**"Retry succeeds" does not mean "re-accept the OTP."** The system may report that **the prior decision already completed** to the exact subject, without performing **another consumption or privilege grant** from used evidence.

## 10. Idempotency and Retries: Same Logical Outcome, Never Duplicate Privileges

**Idempotency** means calling an operation repeatedly without causing effects beyond the first execution. In authentication, use this carefully.

Example:

- User clicks Confirm twice.
- First request succeeds and records an authentication decision.
- Second request sends the same `challenge_ref` and `request_ref`.

Reasonable designs can:

- Return "request already completed" to the **exact bound session/request**, or
- Reject with "challenge already used" and instruct the client to check session state or restart.

**Never** let retries create a second independent session/effect or return sensitive tokens to a caller merely guessing `request_ref`.

### Three Layers to Distinguish

| Layer | Desired Property |
| --- | --- |
| **Request transport** | May repeat over flaky networks |
| **Challenge consumption decision** | Exactly one successful decision |
| **Post-auth side effect** | Never duplicate sessions/transactions for the same idempotent operation; different requests evaluated separately |

Never use an idempotency key as a second authentication factor. That key only identifies **an existing operation**, not caller authority.

## 11. Multi-Node, Caches, and Multi-Region: Consistency Beats Read Speed

A service may run across multiple nodes, caches, replicas, or geographic regions.

Risks:

- Node A reads `PENDING` from primary, verifies, and writes `CONSUMED`.
- Node B reads a **lagging replica**, still seeing `PENDING`.
- Node B accepts the same proof again due to stale data.

Even a few seconds of cache lag opens a replay window.

### Architectural Principles

1. **One sufficiently consistent consumption decision source** per challenge.
2. Decision reads and state updates must avoid accepting based on **stale reads**.
3. If caching exists, never rely exclusively on caches for `PENDING → CONSUMED` decisions.
4. Nodes must share visibility of block states and attempt limits per policy scope.
5. During failovers, rollbacks, or backup restores, never resurrect already-accepted challenges.
6. When consumption state cannot be established reliably, prefer **temporary refusal/fail closed**, paired with safe retries or new challenge creation.

**Not every store offering CAS syntax guarantees multi-region atomicity.** Verify consistency levels, write authority, contention behavior, and commit acknowledgment semantics of your actual technology.

### Can Redis or Key-Value Stores Be Used?

Yes, if atomic update primitives and durability/recovery settings fit the risk level. However, separate `GET` then `SET` is insufficient. `SETNX`, atomic scripts, or transactions must be evaluated against **state unit, TTL, replication, and failover**.

Never extrapolate from a single syntax snippet that every cluster setup is safe against crashes or split-brain.

## 12. Attempt Limits Have Race Conditions Too

Common flaw: each challenge allows up to five wrong guesses, yet ten bad requests arrive concurrently, all reading `failed_attempts=0`. If each writes `failed_attempts=1`, the counter **loses nine failures**.

Impacts:

- Adversaries guess more codes than policy permits.
- Miscounts stop locks/pauses from firing.
- Spawning new challenges can evade per-record limits.

Required controls:

- Increment failure counters **atomically** or use concurrency-safe rate-limit counters.
- Limit across **challenge, account, factor, destination, and request source** as needed.
- Never reset broader budgets whenever users click **resend** or create new challenges.
- Maintain clear ordering when one valid request and many bad requests arrive together.
- Mitigate **deliberate lockout DoS** via progressive limits and valid recovery paths, rather than permanent locks after a few outsider-induced failures.

Per-node in-memory rate limiters can permit total requests **far above intended thresholds** when traffic balances evenly. Evaluate scope and consistency of the limiting system.

## 13. SMS/Email OTPs: Single Use in the Exact Session

For random codes sent over communication channels, the service must:

- Generate codes via suitable cryptographic randomness.
- Bind codes to **challenge and account/session/purpose**.
- Enforce server-side expiration and attempt budgets.
- Clearly define **resending the same code** vs. **issuing a new code and invalidating the old one**.
- When valid, consume the challenge **atomically**.
- Never let login codes satisfy password changes, factor enrollment, or transaction confirmation.

### When Resend and Verify Happen Together

Suppose a challenge currently holds code A. The user clicks resend for code B just as a verification request for code A runs.

Define a clear **validity boundary** for code replacement:

- If code A verified and **committed consumption first**, resend must not activate code B for an already-finished challenge.
- If replacing A with B **committed first**, code A must be rejected in that flow.
- Never let both A and B produce two authentication outcomes from one challenge across two nodes.

Code versions or challenge generations can be guarded via CAS/transactions.

### Channel Limitations

Short TTLs and atomic consumption do not solve **SIM swap**, email compromise, or real-time phishing relays. Those controls curb verifier-side replay and races, yet if an adversary obtains the valid code **before the user**, they can still win the race.

Hence consider phishing-resistant methods (like FIDO2/WebAuthn) for high-risk requirements and protect factor-change/recovery paths.

## 14. TOTP: No Per-Code Random Challenge Like SMS

**TOTP (Time-Based One-Time Password)** uses a shared secret and time step. For the same credential and time step, the authenticator outputs the same code until the next step.

This introduces a distinction: services may accept codes from **adjacent time-step windows** to tolerate clock skew, meaning **multiple candidate time steps** may exist simultaneously.

To prevent re-acceptance:

- Identify the **exact time step that matched**, not just "valid code."
- Record and enforce accepted steps for the credential and appropriate context.
- Block reusing the same consumed OTP/step within its validity window.
- Prevent two concurrent requests from consuming the same TOTP step together.
- Bound the time window and attempt counts; never widen indefinitely for "easier login."

### Example

```text
TOTP Credential: cred-T
Checked window: steps 500, 501, 502
Request R1: code matches step 501
Request R2: same code, also matches step 501

Desired outcome:
    One decision may accept and record step 501.
    The other request must not re-accept the same OTP/step.
```

Systems may track **last accepted step** or a consumed-step set per policy. Handle **digit collisions** across distinct steps, overlapping windows, parallel sessions, and sync ordering; never simply compare digit strings naively.

If multiple clients hold **copies of the same TOTP secret**, the verifier cannot inherently tell which physical device generated the code. Credential policies and anti-reuse rules still apply to that registered credential.

## 15. HOTP: Updating the Counter Is Part of Consumption

**HOTP (HMAC-Based One-Time Password)** uses a secret key and an **event counter**, independent of clocks. Services can check a look-ahead window when users click generate without submitting.

Suppose the service expects counter 20 and checks window 20–23. Entered code matches counter 22.

One acceptance must **advance the next expected counter to at least 23** per defined rules, while blocking other requests from reusing counter 22.

If two requests read counter 20 concurrently and both match 22:

- Both must not "log in successfully" merely because both computed a matching code.
- Acceptance and counter advancement must be **atomic**.
- State may only **move forward**, never pulled back by lagging writers.
- After failover, replicas must not resurrect already-consumed counters.

Rolling a counter backward with the **same secret** to fix sync bugs makes old codes valid again. When state cannot be trusted, run a protected resynchronization flow or reissue secret/credential per policy.

**"Single use"** in HOTP usually means consuming **counter position**, not marking an OTP string "never to appear again."

## 16. WebAuthn/FIDO2: Challenges Must Be Fresh and Never Reused

In WebAuthn, the service issues a **random challenge**. The authenticator creates an assertion signing authentication data linked to the challenge and relying party.

Verification must check:

- Challenge in response matches the challenge **issued by the server** for the exact context, unexpired and unconsumed.
- Origin, RP ID, and other constraints match protocol/implementation rules.
- Signature is valid for the registered, permitted credential.
- User presence (UP) and user verification (UV) satisfy policy.
- Subject/account, session, and purpose match on the verifier.
- Challenge is **consumed once** upon successful authentication decision.

### Why Can a Valid Signature Still Be Rejected?

An assertion validly signed for a **previous** login challenge has no right to satisfy a **new** login. If a server uses static challenges or allows reuse post-success, anti-replay breaks despite an intact signature.

Also avoid assuming an authenticator's **sign counter** is universally reliable for anti-replay across all passkeys: on some authenticators or synced passkeys, counters may not increment or may behave differently. **Fresh context-bound challenges and server-side single-use consumption remain essential.**

### Do Not Confuse Phishing Resistance with Session Hijack Protection

FIDO2/WebAuthn resists phishing via RP/origin binding, yet **does not protect post-login session cookies/tokens** if the rest of the system is compromised. Properly consuming a challenge does not replace session security, device management, authorization, or step-up for sensitive actions.

## 17. Push Approval: Duplicate Callbacks Must Not Create Two Decisions

Push authentication often has two parallel paths:

1. Primary browser/app awaiting challenge result.
2. Registered device sending an **approve or deny** response.

Bugs arise when:

- The system receives the same approval callback twice.
- An `approve` response arrives after challenge expiration or user cancellation.
- User taps deny, yet an approve callback on another node processes using stale state.
- Two registered devices respond to one challenge in ways spawning multiple sessions.

Bind responses to the **exact challenge, account, device/credential, and action**, verify response integrity/authenticity, and update state atomically.

Once a challenge is `CANCELLED` or `CONSUMED`, late callbacks **must not flip state to create new effects**. Policy must define approve/deny race precedence and may treat **denial** as a terminal state for that request.

**Number matching** helps curb blind approvals, yet does not replace authenticating the response source or single-use challenge consumption.

## 18. When Multiple Challenges Exist for One Account

One account can simultaneously log in on a laptop and a phone. If two sessions create **two distinct challenges**, one cannot blindly assume only one challenge account-wide may succeed.

Distinguish:

| Scenario | Principle |
| --- | --- |
| Two requests for the **same challenge** | Only one consumption decision succeeds |
| Two independent challenges from **two legitimate sessions** | Both may succeed if policy allows and each is verified separately |
| Same TOTP credential/time step used in two challenges | Enforce anti-reuse of accepted OTP/step at appropriate scope |
| One login challenge and one MFA-change challenge | Never cross-use proofs or state |
| Account takeover signal or factor reset | Policy may cancel pending challenges/sessions |

**Never lock the entire account across all challenges solely to fix a race**, as that creates bottlenecks or needless denial of access. Choose the right single-use unit: challenge, OTP time step, HOTP counter, credential, or transaction.

## 19. Audit Trails to Investigate Races and Replays

Logging only "login succeeded" will not distinguish one valid session from two requests reusing a code.

An audit event should carry necessary metadata:

| Field | Purpose |
| --- | --- |
| `event_ref` | Event identifier |
| `challenge_ref` | Correlate one challenge across steps |
| `account_ref` / `tenant_ref` | Related account and scope |
| `session_ref` / `request_ref` | Distinguish requests/sessions when needed |
| `credential_ref` | Factor used |
| `event_type` | Created, failed, consumed, expired, cancelled, replay_rejected... |
| `timestamp` | Service-side timestamp |
| `result` / `reason_code` | Decision and safe-level reason |
| `state_version` or equivalent | Investigate update races |
| `node_ref` / `correlation_ref` if needed | Correlate nodes and retries |

Logical log example:

```yaml
event_type: "challenge_consumed"
challenge_ref: "ch-example-42"
account_ref: "acct-017"
credential_ref: "cred-otp-3"
session_ref: "login-session-55"
request_ref: "req-118"
result: "success"
state_version: 8
timestamp: "2026-01-01T10:01:15Z"
```

A subsequent request carrying the same challenge may emit **`replay_rejected`** or **`already_consumed`**, never another successful `challenge_consumed`.

**Do not log OTPs, unnecessary full signatures, credential secrets, recovery codes, cookies, or access tokens.** Even IDs and metadata need read-access controls and privacy-compliant retention.

### Detecting Bug Indicators

Investigate when observing:

- Two successful `challenge_consumed` events for the same challenge.
- Two new sessions issued from the same decision without valid idempotency handling.
- A challenge accepted after `expires_at` or after `CANCELLED`.
- HOTP/TOTP counters moving backward or an already-consumed step accepted again.
- Sudden spikes in `already_consumed`, whether from network retries or intentional replay.
- Spikes in attempts or timeouts between verification and commit.

Do not assume every retry is an attack; correlate source, session, timing, and behavior.

## 20. Single-Use and Concurrency Test Matrix

Run tests only in **authorized environments and accounts**, using test credentials. Never attempt replaying real users' codes or hijacking sessions.

| Case | Scenario | Expected Result |
| --- | --- | --- |
| T01 | One challenge, one valid proof, unexpired | Exactly one successful consumption decision |
| T02 | Reuse same OTP after verification | No new authentication granted |
| T03 | Two valid requests arrive together on one node | Only one state transition succeeds |
| T04 | Two valid requests arrive on two different nodes | Only one node wins consumption |
| T05 | Retry same request after timeout | No new side effect; safe status returned |
| T06 | Crash after `CONSUMED` before response | Do not reuse proof; safe UX recovery path |
| T07 | Crash before committing consumption | Never publish authenticated session without confirmed commit |
| T08 | Replica reads stale state | Cannot use stale read to mint new authentication |
| T09 | Failover to lagging-replica node | Already-consumed challenge never resurrects |
| T10 | Challenge expires right as request arrives | Clear timestamp/commit rule; never accept past expiry |
| T11 | Cancel challenge while valid request is processing | Consistent decision order; committed cancel is not bypassed |
| T12 | Resend replaces code A with B during verify A | Only active version's valid code is considered |
| T13 | Two bad requests increment attempt counter concurrently | No lost failure increments from overwritten updates |
| T14 | Spawn multiple challenges to bypass failure budget | Account/factor limits still hold |
| T15 | Account A's OTP used for B | Rejected |
| T16 | Login OTP used for changing factor | Rejected |
| T17 | Credential revoked before commit | Cannot complete using revoked credential |
| T18 | WebAuthn replays assertion from old challenge | Rejected even though signature matches old challenge |
| T19 | WebAuthn wrong origin/RP or UV fails policy | Rejected per protocol/policy |
| T20 | Same TOTP step sent concurrently in two sessions | Never reuse consumed OTP/step |
| T21 | HOTP matches look-ahead counter in two requests | Counter advances atomically, never rolls back |
| T22 | Push callback delivered twice | Does not create two decisions or two sessions |
| T23 | Push approve arrives after user cancels | Must not resurrect challenge |
| T24 | Two distinct challenges for two valid sessions | Behaves per policy without wrongful mutual blocking |
| T25 | Log sync lags after commit | Still never two successful decisions; final audit reconcilable |
| T26 | State store disconnects | Never fail open by accepting unverified state |
| T27 | Two TOTP time steps produce identical digit string | Do not merely compare strings; enforce exact step/credential policy |
| T28 | Client swaps `challenge_ref` or `session_ref` | Cannot apply proof from another context |

**Minimum observations:** verifier state, `PENDING → CONSUMED` transition counts, session issuance outcomes, counters, and audit events. Do not inspect only HTTP 200 or UI "success" banners.

### How to Simulate Controlled Contention

A test suite can construct two requests against the **same test challenge**, executing concurrently behind a synchronization barrier ("barrier") so both reach the update point together.

Expectation:

```text
Challenge ch-42 before test: PENDING

R1: valid proof -> consumption commit succeeds
R2: valid proof -> consumption commit rejected because already CONSUMED

After test:
  challenge.status = CONSUMED
  successful_consumptions = 1
  independent_authenticated_effects = 1
```

If R2/R1 timing reverses, **which request wins may swap**, yet the **invariant of only one winning decision** must hold.

Never rely on "ran once and looked fine": race bugs can be rare; repeat tests in authorized environments across varying concurrency, timing, and simulated failures while verifying architectural atomicity.

## 21. Three Decision Scenarios

### Scenario A — User Double-Clicks on a Slow Network

**Symptom:** first request consumed the OTP yet the browser lost the response; user clicks again.

**Do not:** issue a second session by re-accepting the code just because "it's probably the real user."

**Do:** check the durable outcome of the first attempt in the exact context or request a new challenge; UI explains network error without forcing the user to repeatedly re-submit used codes.

### Scenario B — Two Nodes Accept the Same TOTP Together

**Symptom:** one TOTP code in one time step verifies successfully on two nodes, minting two sessions.

**Likely cause:** both nodes read stale `last_accepted_step`; wrote state after issuing sessions; or lacked shared state.

**Fix needed:** manage used steps and atomic consumption decisions per credential alongside attempt limits. Adding a `used` variable in each node's local memory will not solve distributed bugs.

### Scenario C — Push Approval Arrives After User Canceled

**Symptom:** user closes login session, yet the device's approve callback arrives late.

**Do not:** create a new login session or transition `CANCELLED → CONSUMED`.

**Do:** verifier checks challenge state right at commit; late callback is rejected or logged only as an expired/stale event.

## 22. Design and Review Checklist

- [ ] Every challenge has an appropriate reference/randomness, **bound to right account, session, purpose, credential**.
- [ ] Server-enforced expiration, attempt limits, and explicit lifecycle states exist.
- [ ] **Valid proof** never automatically implies **committed authentication decision**.
- [ ] Only one atomic state update has authority to consume each challenge.
- [ ] Two parallel requests cannot yield two independent authentication effects from one challenge.
- [ ] Shared checking/consumption exists across multiple nodes or regions.
- [ ] Decisions never rely on replicas/caches susceptible to stale reads.
- [ ] Backups/rollbacks/failovers never resurrect consumed challenges or counters.
- [ ] Timeout/crash handling between consumption and session issuance defined; retries never grant duplicate privileges.
- [ ] Failure budgets and rate limits update consistently under concurrency.
- [ ] Resend/replace code and verify follow clear state-transition ordering.
- [ ] TOTP blocks reusing accepted steps; HOTP advances counter atomically.
- [ ] WebAuthn verifies fresh challenge, RP/origin, signature, UV/UP per policy, and consumption state.
- [ ] Push callbacks are authenticated, bound to exact request, and rejected when late.
- [ ] Factor add/remove, account locks, and credential revocations update policy on pending challenges.
- [ ] Audits correlate a challenge across creation, failure, consumption, and replay rejection **without storing secrets**.
- [ ] Tested races, replays, double-submits, crashes, failovers, expirations, and cross-session misuse.
- [ ] When the state store is untrusted or temporarily unavailable, never fail open.

## 23. Practice Exercises

**Exercise 1 — Spot the TOCTOU.** A design checks `PENDING`, compares OTP, issues a session, and then writes `CONSUMED`. Diagram two interleaved requests and pinpoint the exact moment two effects occur.

**Exercise 2 — Write Invariants.** For a login challenge, list at least five invariants covering state, TTL, account/session, credential, and allowed authentication decisions.

**Exercise 3 — CAS.** From the update query in Section 7, explain `status='PENDING'`, `version=:expected_version`, and affected row count. What happens when two nodes use the old version?

**Exercise 4 — Retry After Crash.** Design handling when consumption commit succeeds yet the client times out. How can the user proceed without re-accepting proof?

**Exercise 5 — Concurrent TOTP.** Two sessions submit OTPs for the same time step of the same credential. Pick the state unit to update atomically and explain how to avoid issuing two outcomes.

**Exercise 6 — HOTP Look-Ahead.** Service counter is at 100; code matches 103. Another request also submits the code at 103. Describe how the counter must advance and why a slow node must never write 101.

**Exercise 7 — WebAuthn Replay.** An assertion has a valid signature yet binds to an old `CONSUMED` challenge. Explain why the verifier must reject and why sign counters do not replace challenge checks.

**Exercise 8 — Resend Race.** User requests code B replacing A while a verification for A arrives. Define a commit-order precedence rule so both never succeed.

**Exercise 9 — Multi-Region.** One region only reads lazily replicated data. Propose ways to ensure cross-region consumption decisions have trusted ordering or reject when state cannot be verified.

**Exercise 10 — Test Matrix.** Pick eight cases from Section 20, write preconditions, two request streams, final states, and safe audit evidence to collect. Distinguish "benign retry" from "adversarial replay" via bounded telemetry.

### Self-Assessment Questions

1. Why is a valid code insufficient to guarantee single-use challenge consumption?
2. How does TOCTOU arise between reading state and issuing a session?
3. What atomic state-transition point must be protected?
4. Which conditions does CAS rely on so only one request wins?
5. Why does disabling a Confirm button on the frontend fail to solve races?
6. How should a `CONSUMED` challenge with client timeout be handled?
7. How does idempotency differ from re-accepting an OTP?
8. Why can stale reads from a replica resurrect challenges?
9. Why do failure attempt counters also need atomicity?
10. May a valid TOTP code in one time step be reused across two sessions?
11. When HOTP matches in the look-ahead window, how must the counter update?
12. Why does WebAuthn need fresh challenges even when signatures validate?
13. Can every passkey's sign counter replace single-use challenges?
14. How must a push approve arriving after user cancellation be handled?
15. Must two distinct challenges for the same account allow only one to succeed?
16. Why is logging sufficient metadata without storing OTPs/secrets important?

## 24. Takeaways

- **"Single use" is a verifier state invariant:** one challenge yields at most one valid acceptance decision, regardless of how many requests arrive.
- **Valid proof, unexpired challenge, and unconsumed state are distinct conditions.** All must be checked within the exact account, session, and purpose context.
- **Races/TOCTOU arise when reading `PENDING` and granting access are not tied to one atomic transition.**
- **CAS or transactions are enforcement tools**, yet safety also depends on the data store, failover behavior, and how session activation is issued.
- **Retries after timeouts need safe idempotency**, never reopening challenges or minting extra sessions from the same proof.
- **TOTP consumes accepted steps; HOTP advances counters; WebAuthn consumes challenges; push closes approval requests.** Same principle, different state units to protect.
- **Attempt limits, anti-replay, session protection, credential revocation, and auditing** must operate consistently across all nodes, not solely inside isolated requests.
