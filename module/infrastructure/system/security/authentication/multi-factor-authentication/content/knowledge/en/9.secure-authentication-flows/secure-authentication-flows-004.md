# Rate Limiting, Temporary Lockouts, and Anti-Abuse for MFA Flows

## 1. Why Does MFA Still Need Rate Limiting?

Multi-Factor Authentication (**MFA**) adds authentication evidence across different factor categories. For instance, a user might log in with a password and then prove control of a TOTP authenticator app, or use a cryptographic authenticator requiring a local PIN/biometric.

MFA reduces the risk of **a single compromised factor**, yet it does not make verification endpoints immune to abuse:

- Someone repeatedly **guesses short OTP codes** while codes remain valid.
- High volumes of **SMS/email code resend** requests harass users or incur service costs.
- Flooded **push approval** requests try to wear down the user into tapping approve by mistake (*MFA fatigue/push bombing*).
- Deliberate wrong guesses cause legitimate accounts to stay **continuously locked**, creating Denial of Service (DoS).
- Already-used codes or recovery codes get **replayed**, or concurrent requests reuse a code before state is recorded.
- Flows to add authenticators, remove factors, or recover accounts are hammered to find a **weaker assurance bypass**.

Therefore, secure design needs **rate limiting**, **throttling/backoff**, **temporary lockout**, anti-replay, anomaly monitoring, and controlled recovery procedures. These controls must constrain abusers **without letting third parties easily lock out legitimate users' accounts**.

This lesson belongs to the **Secure Authentication Flow Design** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aiming to **understand the nature of multi-factor authentication and related factors**. It covers **general authentication security**, independent of programming language, operating system, vendor, or framework.

After this lesson, you will be able to:

1. Distinguish OTP guessing, replay, flooding, MFA fatigue, and account-lockout DoS.
2. Design limits scoped by **challenge, authenticator, account, request source, and operation**.
3. Explain how to choose rate windows, progressive backoff delays, and recoverable temporary lockouts.
4. Design **atomic counters shared across multiple servers**, preventing both state races and traffic splitting to bypass quotas.
5. Choose method-specific controls for TOTP, HOTP, SMS/email OTP, push, WebAuthn/FIDO2, and recovery codes.
6. Handle error messages, logging, alerting, privacy protection, and service incidents.
7. Test limits using lab accounts without disrupting production systems.

> **Principle:** Rate limiting protects the **verification and challenge-issuance process**; temporary lockout is a **reactive measure**; MFA must still verify valid evidence. Never use IP signals, CAPTCHA, or "recognized device" as a substitute for a mandatory authentication factor.

## 2. Classify Risks Before Choosing Limits

| Abuse Type | Observed Behavior | Impact | Primary Defense |
| --- | --- | --- | --- |
| **Online OTP guessing** | Many wrong codes tried against the same account/attempt | Increases chance of guessing a live code | Failed-attempt limits, expiration, challenge/factor lock |
| **Password spraying/credential stuffing** | Login attempts across many accounts or with leaked credentials | Breaches first factor, then loads MFA | First-factor login controls, per-source and account-set monitoring |
| **Replay** | Reusing an already-verified code/challenge | One proof accepted multiple times | Single-use consumption via atomic state |
| **MFA fatigue** | Repeatedly triggering push approval prompts | User approves accidentally | Push limits, contextual confirmation, number matching, phishing-resistant methods |
| **OTP delivery flooding** | Repeatedly requesting SMS/email or voice resends | Harassment, cost, increased social-engineering risk | Issuance and resend limits; clear single active challenge |
| **Lockout abuse / DoS** | Intentionally submitting wrong guesses to lock someone's account | Legitimate user cannot log in | Scoped/time-bounded locks, source evaluation, and recovery support |
| **Enrollment/recovery abuse** | Repeatedly adding factors, guessing recovery codes, or requesting resets | Persistent takeover or bypassing primary MFA | Step-up, separate limits, permission checks, notifications, and audit |
| **Resource exhaustion** | Creating many incomplete requests and holding resources | Overloads verifier/IdP, SMS gateway, queues | Quotas, timeouts, pending caps, edge anti-automation |

### 2.1. Limits Do Not Replace Authentication Assurance

Three properties must be distinguished:

- **Rate limiting:** capping requests or attempts within a time period.
- **Replay resistance:** rejecting evidence reused in an unauthorized context.
- **Phishing resistance:** evidence bound to the service/context so fake sites struggle to relay it.

An OTP with a 30-second lifetime can still be **replayed** if the verifier accepts the same code twice. A single-use OTP can still be **relayed in real time** via a phishing proxy. Attempt limits alone do not fully solve either issue; each property needs its own mechanism.

### 2.2. What Counts as "One Attempt"?

Depending on the flow, the system must count the **right events**:

- Submitting an **invalid OTP** to the verifier differs from **requesting a new code**.
- Sending a push notification differs from the user **approving/denying** a push.
- Resubmitting an already-used OTP differs from submitting a never-valid wrong OTP.
- Concurrent requests for one challenge must not let each instance grant a fresh quota.

Standardize identifiers for `account_id`, `authenticator_id`, `challenge_id`, `operation`, and `session_id` (where needed) to distinguish and correlate events at the proper scope.

## 3. Why Do Short OTPs Require Verification Limits?

Suppose a code consists of **six uniformly random digits**, giving at most \(10^6\) values. If an attacker can try \(q\) distinct values within one verification attempt, the maximum guessing probability in the simple model is:

\[
P(\text{guess}) \approx \frac{q}{10^6}
\]

For example, five guesses correspond to at most roughly **0.0005%** for an ideal random code. That number illustrates **one isolated challenge**, not overall account compromise probability. In practice it also depends on the TOTP window, accepted codes per verifier, number of authenticators, issuable challenges, targeted accounts, and how the attacker distributes attempts.

Therefore:

1. Never allow unlimited guesses simply because a code "expires on its own."
2. Never reset the entire guessing budget every time a resend is requested.
3. Constrain both **codes issued** and **verification attempts**.
4. Code expiration/consumption does not replace failure counters per authenticator/account.
5. For low-entropy codes, enforce **limits at the verifier**, not solely in the browser.

NIST SP 800-63B-4 specifies **rate limiting** requirements for authenticators with short outputs/activation secrets and throttling mechanisms. When implementing, verify exact thresholds and rules against the **authenticator type, AAL, and standard version**. Illustrative numbers in this lesson are **not mandatory NIST thresholds**.

## 4. Multi-Layer Limits: Not Just by IP or Account

An IP-only block easily disrupts users sharing NAT/VPN and can be bypassed across multiple addresses. An account-only block gives outsiders an easy way to **lock out victim accounts**. Limits are needed across multiple scopes, each protecting against a different risk.

| Scope | Logical Limit Key | Primary Protection | Notes |
| --- | --- | --- | --- |
| **Challenge / login attempt** | `challenge_id` or pending request | Prevents guessing many codes on one challenge | Never let new challenge creation grant unlimited budget |
| **Authenticator** | `account_id + authenticator_id` | Caps repeated guessing against the same factor | Tracks across multiple code issuances; supports factor-specific lock |
| **Account** | `account_id + operation` | Blocks distributed guessing across many IPs/devices | Avoid permanent lockout caused solely by third-party traffic |
| **Request source** | IP, network prefix, or appropriate device signal | Reduces automation and single-source flooding | Shared IPs, VPNs, and IPv6 need fair policies |
| **Delivery channel** | `destination + purpose` with protected data | Caps SMS/email/voice flooding and cost | Never expose target phone/email in keys or logs |
| **Resource/operation** | Login, step-up, reset, enrollment... | Keeps one flow's budget separate from another's | Separate limits for recovery and factor replacement |
| **System-wide** | Tenant, service, SMS gateway, queue | Prevents infrastructure overload | Never create a bottleneck that takes down all logins |

### 4.1. How to Combine Limits?

A request is processed only when **all relevant limits** allow it. For example, an OTP verification request might require:

```text
allowed =
    challenge_budget_remaining
    AND authenticator_budget_remaining
    AND account_budget_remaining
    AND source_budget_remaining
    AND challenge_unexpired
    AND method_not_temporarily_locked
```

This is a logical conjunction, **not summing budgets together**. If the account is throttled, switching IPs still leaves the request throttled. If a shared IP overloads, other legitimate accounts should be accommodated via risk-adaptive throttling rather than locking accounts by default.

### 4.2. Never Rely on Client-Supplied Addresses

Obtain IP addresses from the transport connection or headers **validated by a trusted proxy per configuration**, never from arbitrary client-supplied address strings. Device fingerprints, User-Agent, geolocation, and "remembered device" cookies are **risk signals**, not possession factors.

Source limits are necessary, yet **account/authenticator budgets** are what stop distributed attacks from trying the same target across many sources.

## 5. Choosing Rate Windows and Response Actions

| Mechanism | Concept | Useful When | Trade-offs |
| --- | --- | --- | --- |
| **Fixed window** | Counts inside fixed time blocks | Simple, cheap | Bursts can cluster at window boundaries |
| **Sliding window** | Counts in a look-back window from now | Smooths boundary bursts | Higher state/compute cost |
| **Token bucket** | Tokens refill gradually | Allows small bursts while capping average rate | Needs careful capacity and refill tuning |
| **Progressive delay / backoff** | Wait time grows with failures | Reduces value of rapid sequential tries | Adds latency for real users; needs a cap |
| **Temporary lockout** | Temporarily blocks one verification type or account | Halts abnormal guessing bursts | Can be abused for DoS |
| **Manual review / restricted recovery** | Supplemental verification workflow | High-risk cases or lost factors | Support cost; must resist social engineering |

**Different limits serve different goals:** token buckets suit edge traffic shaping, while **tracking consecutive failures per authenticator** usually needs dedicated state. An average rate limiter does not automatically protect a low-entropy OTP if it still allows too many guesses while one code remains valid.

### 5.1. Avoid Context-Blind Hard Locks

Locking an entire account after a few bad requests can inadvertently hand attackers a "denial-of-service button": knowing just a username lets them keep real users locked out.

Mitigations:

- Lock the **challenge** or **authenticator** before locking the entire account, where threat model and policy allow.
- Separate **throttling suspicious sources** from already-valid logged-in sessions.
- Bound lock duration with **automatic expiration** and a secure re-verification path.
- Never auto-unlock using a password alone if doing so weakens MFA assurance.
- For accounts facing genuine takeover risk, broader blocking plus investigation and support may be needed.

**There is no universal "lock after N attempts" threshold.** Choose based on entropy, legitimate traffic patterns, risk level, false-lockout cost, and applicable standards.

## 6. Challenge States and Temporary Lock States

An MFA request should not have merely `valid/invalid`. It has a lifecycle to track:

```mermaid
flowchart TD
    A["ISSUED: challenge created"] --> B{"Verification request"}
    B -->|Valid, unexpired, unused| C["CONSUMED: succeeded once"]
    B -->|Wrong, budget left| D["FAILED_ATTEMPT: increment counter"]
    D --> B
    B -->|Budget exhausted| E["THROTTLED / TEMP_LOCK"]
    E -->|Cooldown elapsed and policy met| F["May issue new challenge"]
    F --> A
    A -->|Expired| G["EXPIRED"]
    A -->|Revoked/replaced| H["REVOKED"]
    B -->|Expired or used| I["REJECT"]
```

This is a **conceptual state diagram**: in practice, temporary locks on an **authenticator or account** can exist **independently of the challenge**, not vanishing when the challenge expires. Creating a new challenge must also never clear shared failure counters.

### 6.1. What Gets Locked, for How Long, and How Does It Unlock?

| Lock Type | Target | Reasonable Unlock Condition |
| --- | --- | --- |
| **Challenge lock** | Specific code/verification | Challenge expires; new request must pass higher-level budgets |
| **OTP/push send cooldown** | Delivery channel or factor | Wait time elapses; long-term quotas still apply |
| **Temporary authenticator lock** | One bound method | Cooldown expires or valid policy verification |
| **Temporary sensitive-action restriction** | E.g., MFA changes, recovery | Reauthentication/step-up or approval |
| **Account lock** | Full login/resources | Clear rules, bounded duration, or verified subject support |

If one method is locked, never silently allow falling back to a **weaker method** just to avoid friction. If a registered backup authenticator exists, policy must specify whether using it during cooldown is permitted and at what assurance level.

### 6.2. Lock Expiration Does Not Mean Wiping All History

Cooldown expiration may **allow retrying under a fresh budget**, but should not erase long-term abuse history. Multi-window tracking (short and long), consecutive failure counters, and fraud signals can be used. Any "unlock" must be explicit, audited, and not create an endless loop where attackers guess every five minutes forever.

## 7. Specific Controls for TOTP, HOTP, and One-Time Codes

### 7.1. TOTP: Time Changes, Yet Verification Budget Must Persist

TOTP derives from a **bound secret** and time. Codes rotate per time step; verifiers sometimes tolerate bounded clock drift. Therefore:

1. **Limit wrong code attempts** per authenticator/account across time steps.
2. Wider tolerance windows admit more valid candidate codes; balance clock sync against guessing risk.
3. An already-accepted OTP **must not be accepted again within its relevant validity window**.
4. Consumption state and failure counters must be consistent across verifiers.
5. If failures stem from clock skew, fix time synchronization/UX rather than widening the window arbitrarily.

**Resetting the failure budget every 30 seconds** simply because TOTP displays a new code is an exploitable flaw. Longer-lived factor/account limits are required.

### 7.2. HOTP: Attempt Limits and Counter Protection

HOTP relies on a **counter**; the verifier may allow a bounded look-ahead window for tokens incremented without being submitted. If a user or attacker submits wrong codes repeatedly:

- Count failures and apply per-authenticator locks.
- Never allow unbounded searching across the counter space.
- Advance the counter only when a valid code is **consumed atomically**.
- Provide a verified resynchronization process; never roll the counter backward or skip checks to "fix bugs."

A request blocked by a rate limiter **must never alter HOTP's successful verification counter**.

### 7.3. Server-Issued SMS/Email Codes

This category needs **two separate limit systems**:

- **Issuance/delivery budget:** may a new code be generated/sent? Limit per account, destination channel, operation, and source to prevent flooding/cost abuse.
- **Verification budget:** may a code be checked? Limit per challenge/factor/account and consumed code state.

For instance, a "Resend" button must not let someone trigger 200 SMS messages by creating 200 new challenges. You may reuse the same challenge within an appropriate window or rotate codes per policy, but must track **which codes remain valid**, old code status, and shared budgets.

For SMS/PSTN, also weigh **SIM swap, number porting, and channel hijacking** risks; adding rate limiting alone does not make SMS phishing-resistant.

### 7.4. Recovery Codes

Recovery codes are high-value fallbacks. Required controls:

- Sufficiently random generation, stored with appropriate protection.
- **Each code consumed only once**, even under concurrent requests.
- Rate-limit guessing **per account and recovery flow**, not only per IP.
- Disallow regenerating code sets or resetting used state without commensurate reauthentication/recovery.
- Log audits and send notifications on use without logging the code itself.

Recovery **must never become an automatic unlock triggered by a password alone** after an attacker intentionally locks out the primary authenticator.

## 8. Preventing MFA Fatigue and Push Bombing

In push MFA, an approval prompt goes to a registered app or device. An adversary holding a leaked password can repeatedly initiate logins to flood notifications, hoping the user taps **Approve** out of fatigue, confusion, or wanting the prompts to stop.

```mermaid
flowchart LR
    A["Repeated login attempts"] --> B["Verifier / push service"]
    B --> C["User device receives prompts"]
    C --> D{"Did user actually initiate?"}
    D -- "No" --> E["Deny / report suspicious"]
    D -- "Yes" --> F["Verify context and complete auth"]
    B --> G["Send quotas, pending cap, abuse alerts"]
    G --> H["Block spam before reaching device"]
```

### 8.1. Effective Defenses

1. **Limit send count** per account/factor and pending request cap; never issue endlessly just because the password was right.
2. **Short expirations, cancel stale requests** per policy; responses to old prompts must not apply to new logins.
3. **Number matching** or contextual confirmation helps reduce accidental taps; users must see what they are initiating and why.
4. **Clear context display:** app name, action type, and safe context where appropriate, avoiding exposing sensitive details on lock screens.
5. **Accessible "Not me" reporting** tied to monitoring/incident response.
6. **Monitor bursts of denials/timeouts**, throttle traffic, and prompt checking the first factor.
7. For sensitive accounts, **prefer phishing-resistant authentication** such as WebAuthn/FIDO2 where appropriate, rather than treating simple push approval as optimal.

**Number matching does not automatically turn push into phishing-resistant MFA.** It helps counter accidental approvals, yet phishing resistance depends on whether authentication evidence cryptographically binds to the service and context.

### 8.2. Do Not Lock Users Out Simply Because They Tap "Deny"

A burst of `Deny` responses may mean the user is rightly defending against an attack. Prioritize **blocking the request source, locking challenge creation, tightening account protection, and alerting to risk**, rather than punishing the account owner with permanent lockout. Treat this signal per the threat model and incident policy, not as user error.

## 9. WebAuthn/FIDO2: Harder to Guess Codes, Yet Flows Still Need Anti-Abuse

WebAuthn verifies a **cryptographic signature** from a credential private key over data containing challenge/RP ID/origin, rather than guessing a 6-digit OTP. Hence **OTP guessing** limits do not directly map onto proving public-key possession.

Still, the service must defend against:

- Creating excessive uncompleted **registration/authentication challenges**.
- Spamming key-touch or local-verification prompts, creating load or user annoyance.
- Trying many credential IDs or malformed requests to exhaust resources.
- Abusing **authenticator add/remove**, recovery, or method-switching flows.
- Misusing **user verification**: PINs are checked locally by the authenticator with its own retry limits; websites should not collect local PINs in HTML forms and compare them like account passwords.

Controls:

1. Challenge lifetime/quotas and pending request caps per account/session.
2. Verify signature, fresh challenge, origin, RP ID, user presence/user verification per policy.
3. Consume each challenge **once** upon acceptance, even under concurrent requests.
4. Bound resources, input sizes, timeouts, and logs without leaking credentials.
5. Enrollment/recovery runs only after verifying authority to modify at an appropriate assurance level.

**Rate limiting does not replace protocol verification.** An assertion with a valid signature using an old challenge, wrong origin, or missing required UV must still be rejected.

## 10. Atomic Counters Under Multiple Requests and Multiple Servers

A flawed design might look like:

```text
if failed_attempts < limit:
    check_code()
    if wrong: failed_attempts = failed_attempts + 1
```

Suppose two requests both read `failed_attempts = 4` with `limit = 5`. If checking and updating are separate, both can **attempt an OTP**, while the final counter increments only once or increments after privileges were already granted. This is a **race condition / TOCTOU**.

### 10.1. Protect Two States, Not Just One

- **Attempt budget:** whether trying right now is allowed, and whether one attempt has already been charged.
- **Consume state:** whether a valid OTP/challenge has **never been accepted before**.

Both states must be enforced via sufficiently consistent mechanisms across **every verifier capable of accepting the same evidence**.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Authoritative State Source
    A->>S: Conditionally reserve one attempt
    B->>S: Conditionally reserve one attempt
    S-->>A: Permitted / charged to budget
    S-->>B: Permitted or blocked by quota
    A->>S: If code valid, attempt atomic consume
    B->>S: If code valid, attempt atomic consume
    S-->>A: One request wins consumption right
    S-->>B: Remaining request not re-accepted
```

### 10.2. Design Pseudocode

```text
function verify_mfa(account, factor, challenge, submitted_proof):
    require valid_account_and_request

    # Coordinate attempt counters across challenge/factor/account.
    allowed = reserve_attempt_atomically(
        account_id, factor_id, challenge_id, source_context, operation
    )
    if not allowed:
        return non_disclosing_throttled_response

    # Only verify proof for a live challenge.
    match = verify_proof_under_policy(submitted_proof, factor, challenge)
    if not match:
        record_failure_and_evaluate_cooldown_atomically()
        return appropriate_failure_response

    # Valid proof must not grant success twice.
    won = consume_challenge_or_otp_atomically(
        account_id, factor_id, challenge_id, submitted_proof
    )
    if not won:
        return non_granting_response

    record_mfa_completed_for_this_login_attempt()
    if all_required_factors_satisfied():
        create_session_after_state_committed()
```

This is **architectural pseudocode**, not copy-paste production code. Key details:

- `reserve_attempt_atomically` must **account for bad requests** and prevent exceeding quotas under contention. Avoid incrementing counters only **after** processing the attempt.
- `record_failure...` only updates cooldown/policy state beyond the reserved attempt budget; avoid **double-counting** the same request.
- Checking **OTP valid, unused, unexpired** and consuming it must form **one atomic decision**. Running `verify_proof_under_policy` outside the transaction is only a preliminary check if the backend re-verifies all conditions at commit time.
- If updating MFA state for the login attempt lives in a separate store, design safe commit/retry handling; **never return success and issue a session before authoritative authentication state is confirmed**.
- If the network fails **after commit**, retrying the same request should safely recover the bound state or require fresh proof; **never reopen a consumed code** for retry convenience.

### 10.3. Transactions, CAS, and Distributed Counter Stores

| Mechanism | How Does It Help? | Conditions to Verify |
| --- | --- | --- |
| **Transaction + row lock** | Checks budget and transitions state in consistent order | Lock scope covers account/factor; short transactions committed before granting access |
| **Conditional update / compare-and-set (CAS)** | Only one request wins while state satisfies conditions | Store provides atomic write semantics; inspect update result |
| **Unique constraint/conditional insert** | Prevents same challenge/OTP from being consumed twice | All paths enforce the same constraint before granting access |
| **Atomic counters in key-value store** | Fast edge or account/factor request limiting | TTL, windows, consistency, and durability on failover |
| **Per-authenticator queue/serialization** | Reduces contention in certain architectures | No bypass routes around queue; protect against state loss |

An **in-process mutex** is insufficient across multiple instances. Replication lag in caches/replicas can let two regions both view a code as "unused." **Single-node atomicity does not imply durability across failovers**; active-active architectures need an authoritative decision source or suitable coordination.

### 10.4. Clocks, Windows, and Resource Limits

Time windows used for counters need **consistent time rules**; never trust client-supplied timestamps to reopen quotas. Manage TTLs, cleanup, clock jumps, clock skew, and service restarts. An in-memory counter reset or missing limiter data must never turn into **"let every request pass."**

## 11. Selecting Temporary Lockout Policy: A Testable Example

The table below is an **illustrative lab policy**, **not default production values**, nor mandatory NIST thresholds. Durations and counts must be tuned by threat model, legitimate traffic, code entropy, SLA, recoverability, and applicable standards.

| Target / Operation | Example Lab Rule | Response |
| --- | --- | --- |
| **OTP challenge** | Max **5 attempts** within **5-minute** challenge TTL | Upon budget exhaustion: close challenge |
| **TOTP/HOTP authenticator** | Max **10 failed attempts / 15 min** per factor | **5-minute** factor cooldown; long-term history retained |
| **Account on MFA flow** | Max **15 failures / 30 min**, summed across challenges | Escalate controls/step-up or restrict per policy |
| **SMS/email send requests** | One resend every **60 s**, max **5/hour** per account+destination | Stop sending; display retry wait time |
| **Push MFA** | Max **3 requests/10 min**; max **1 pending** per login attempt | Halt further sends, cancel/limit old requests |
| **Recovery codes** | Separate, very small attempt budget for recovery flow | Restrict recovery, escalate verification/approval |
| **Sources with abnormal traffic** | Token bucket/limits per source and tenant | Delay/429/time-bounded block, protecting shared-network users |

**How to apply the table:** once an account exhausts its shared budget, changing IPs or creating a new challenge **must not reset** that budget. When a shared source hits its limit, do not flip all account owners into an "MFA disabled" state. Lab thresholds should be tested at boundaries, under concurrency, during failover, and when legitimate users drop offline.

### 11.1. Progressive Lock Policies

For instance, after one violation burst a factor enters a short cooldown; if repeated over a longer horizon, wait times or support checks can escalate. Keep a **reasonable cap**, audit logs of reasons, and safe recovery paths. Never escalate indefinitely to permanent lockout just because anyone knowing a username sends bad requests.

Choosing **tier-based limits/lifetimes** must never undercut minimum protection floors: low risk does not turn five digits into high-entropy OTP, nor does a familiar IP become a possession factor.

## 12. Error Responses and Safe User Experience

A solid limiter paired with misleading UI can drive users to click repeatedly or call support to disable MFA.

### 12.1. What Should Messages Do?

- Indicate a **temporary limit is active**, suggest retrying after an appropriate interval or choosing a safe support channel.
- Never reveal OTP validity in ways creating a **guessing oracle**; never confirm account existence to unauthorized callers.
- Never display seeds, active OTPs, recovery codes, session tokens, or full phone numbers/emails.
- Avoid returning details like "factor locked, password was correct" to unauthenticated callers outside permitted contexts.
- Internally distinguish **delivery failure**, **expired code**, **quota exhausted**, and **insufficient session assurance**; public messages can stay more generic.

HTTP `429 Too Many Requests` and the `Retry-After` header can be used for APIs where appropriate (per RFC 6585), but **never treat status codes as the enforcement mechanism**. What matters is that the backend genuinely refuses verification or issuance beyond quota. Retry timing hints must align with policy and avoid leaking sensitive info.

### 12.2. Legitimate Retries and Lost Responses After Success

A user may retry a request due to a timeout even after the previous OTP was **consumed and committed**. Never reopen the OTP merely to return success a second time. You can:

- Let the client query the **status of that exact bound login attempt**, without exposing sessions to callers who only know an OTP.
- Recover the response via a protected idempotency mechanism.
- Or require a fresh OTP after checking status and applying quota rules.

**Idempotent retry** is different from **letting an old OTP create a new session**; never conflate the two.

## 13. Enrollment, Factor Changes, and Recovery Need Quotas Too

Sometimes primary login is well rate-limited, so abusers shift to:

- Repeatedly **enrolling new authenticators** to fill credential slots.
- Generating many **TOTP QR provisioning secrets**, causing old/new seed confusion or storage bloat.
- Repeatedly requesting **phone-number-change codes** sent to a victim.
- Guessing **recovery codes** or weak answers.
- Contacting **MFA reset/help desk** repeatedly hoping an agent approves.
- Spawning uncompleted **WebAuthn registration challenges** to exhaust resources.

Principle-based controls:

1. **Sensitive changes need commensurate reauthentication/step-up**, not just an unexpired session cookie.
2. Apply **separate quotas** for enrollment, deletion, replacement, and recovery, bound to account/actor/request.
3. Each enrollment request has an **expiry, binding, and PENDING state**, preventing unverified credentials from becoming ACTIVE.
4. A consumed/expired request cannot be reopened to enroll additional factors.
5. Control help-desk privileges and intervention counts; require extra approval for privileged accounts.
6. Notify factor changes over a previously trusted channel, not solely the newly changed one.
7. Recovery never grants full privileges before completing factor re-binding per policy.

**Never let temporary lockouts from failed OTP guesses become an excuse to auto-disable MFA.** When users genuinely lose authenticators, recover via approved workflows capable of verifying the true subject.

## 14. Login, Step-Up, and Post-Authentication Sessions

Rate limiting only protects **request/verification endpoints**. After MFA succeeds, systems typically issue session cookies or access/refresh tokens. A stolen session token can be used **without retrying OTP**.

Therefore:

- **Create sessions only after all factors are verified by the verifier** and completion state is committed.
- Enforce session lifetime, idle timeout, access privileges, and revocation capability.
- Regenerate session identifiers upon successful authentication or privilege elevation to mitigate session fixation.
- Require **reauthentication/step-up** for MFA changes, admin privilege grants, or sensitive actions.
- Evaluate fresh risk signals; never assume a "familiar IP" guarantees the session is unstolen.
- Enforce policy at **backend/API** layers, not solely web screens; mobile/SSO/legacy endpoints must not grant equivalent access through weaker paths.

A valid, unexpired, policy-compliant MFA session can continue to be used **without re-entering OTP on every request**. That is session management, not missing rate limiting. Conversely, **"account has MFA enabled" does not mean the active session passed MFA**.

## 15. Monitoring, Detection, and Incident Response

### 15.1. Events to Measure

| Signal | What It May Suggest | Action |
| --- | --- | --- |
| Many wrong OTPs for same factor in short span | Code guessing or device/user error | Check distribution, factor budget, and clock status |
| Spike in SMS/email send requests | Flooding, spam, cost spike | Check delivery quotas/destinations and sources |
| Many denied or expired pushes | MFA fatigue, user did not initiate logins | Throttle push, notify account owner, check first factor |
| Sudden spike in temporarily locked accounts | Lockout DoS or overly strict policy | Analyze sources, false-positive rate, restore legitimate users |
| Consumed code resubmitted repeatedly | Legitimate retry or replay | Classify by request/session/source without logging codes |
| One OTP accepted multiple times | **Single-use enforcement failure** | Isolate immediately, revoke unauthorized sessions, fix atomicity |
| Spike in `429` after a deployment | Misconfigured limit, traffic growth, or attack | Compare baseline, sources, and user impact |
| Enrollment/recovery called repeatedly | Searching for MFA bypass | Throttle, enforce step-up, audit help desk, and alert |

Signals are not conclusions. Repeated failures can stem from **TOTP clock drift**, awkward UX, or dropped connectivity. Investigation needs **context**, not blind auto-locking.

### 15.2. How to Log Usefully Without Leaking Secrets?

Record fields such as:

- Event ID, timestamp, operation type (`verify`, `send`, `push`, `recovery`).
- Account/challenge/factor identifiers **minimized or pseudonymized** per policy.
- Classified outcome: `allowed`, `invalid`, `expired`, `consumed`, `throttled`, `temporarily_locked`, `recovered`.
- Rule ID and policy version, triggered limit scope, retry-after (if applicable).
- Necessary source/risk indicators and retention period.

**Do not log:** plaintext OTPs, TOTP QRs/seeds, private keys, PINs, recovery codes, session cookies, or access/refresh tokens. When correlating events, use request IDs or protected tags rather than embedding secrets in messages, URLs, or sensitive keys.

### 15.3. Procedure When Abuse Indicators Appear

1. **Confirm scope:** which factors, accounts, or flows are affected, and whether a system failure occurred.
2. **Constrain harmful sources** per policy, avoiding broad blocks on legitimate shared-network users.
3. **Protect account owners:** notify, instruct not to approve unknown pushes, provide safe support channels.
4. **Assess granted access:** did any anomalous OTP/session succeed? Do sessions/tokens need revocation?
5. **Inspect weak points:** replay, atomic counters, API/SSO/recovery policies, fail-open configs.
6. **Remediate and regression-test**, updating thresholds based on telemetry and assurance needs.
7. **Follow up post-incident**, reporting per organizational obligations/processes if applicable.

## 16. Defensive Test Matrix

Run only in **lab/staging or authorized test accounts**, with low controlled traffic and strict bounds so as not to disrupt services or incur SMS costs. Never test by spamming real users' accounts or devices.

| ID | Test Case | Expected Outcome |
| --- | --- | --- |
| **L1** | Submit wrong codes up to one challenge's threshold | Challenge stops accepting attempts beyond quota |
| **L2** | Create new challenge after hitting factor limit | Factor/account budget **does not reset** |
| **L3** | Rotate IP or client in lab for the same account | Account/factor limits remain in force |
| **L4** | Multiple legitimate accounts behind one IP/NAT | Infrastructure protected without unreasonably locking all accounts |
| **L5** | Submit wrong attempts to two instances nearly concurrently | Atomic counters prevent exceeding budget |
| **L6** | Replay an already-verified OTP | No second independent successful verification |
| **L7** | TOTP rolls over to a new time step | Long-term per-authenticator limit persists |
| **L8** | Wrong HOTP and boundary counter behavior | Rate-limited requests never advance counter; sync works properly |
| **L9** | TOTP clock drift within allowed tolerance | Acceptance/rejection matches policy, window not unbounded |
| **D1** | Tap "resend OTP" repeatedly | Delivery cooldown/quota blocks flooding |
| **D2** | Multiple pending pushes for same login attempt | Restricted, properly canceled/expired, no prompt multiplication |
| **D3** | User denies uninitiated push | Alert/control triggered, not permanently locked for safe behavior |
| **K1** | Factor temporarily locked per policy | Has TTL, clear explanation, and procedural unlock; MFA not bypassed |
| **K2** | Third party deliberately triggers failures for lockout on lab account | DoS detected/mitigated, sufficiently assured recovery available |
| **K3** | Request OTP issuance while factor is in cooldown | Cannot bypass lock via resend or switching purpose |
| **F1** | Counter store unreachable | Fail-safe; never allow unlimited attempts or policy-violating access |
| **F2** | Store failover/restart in lab | Safety rules retain already-confirmed state |
| **F3** | OTP commit succeeds yet response to client drops | Retry creates no extra acceptance/unauthorized session |
| **R1** | Resubmit used test recovery code | Rejected per single-use |
| **R2** | Add/remove authenticator via API without step-up | Backend denies or requires appropriate authentication |
| **S1** | MFA passed yet session revoked | Session/token rejected per policy |
| **S2** | Risk engine scores low, yet operation requires high auth level | Must still meet assurance floor; low risk is not a factor |

### 16.1. How to Verify PASS

Do not look solely at `429` responses or "Try again later" banners. For contention/authorization cases, check:

1. **Actual requests processed**, blocked, and verified successfully.
2. **Authoritative counters/cooldowns** for challenge, factor, and account.
3. **OTP consumption state** and count of sessions/privileges issued post-test.
4. **Multi-instance behavior** and store-disconnection behavior.
5. **Audit logs**, free of secrets or excess personal data.

A request returning an error after **already issuing a session** is not a PASS; a request returning success without committing single-use state is not a PASS either.

## 17. Scenario Exercises

### Exercise 1 — OTP Changes, Should Quota Reset?

A TOTP system allows one attempt per time step without persisting failures across steps. Identify the extended guessing risk and propose a per-factor/account budget with a longer window.

### Exercise 2 — Two Requests Hit the Limit Together

A factor's counter is four failures out of a limit of five. Two requests read state concurrently, both get verified, and both increment the counter. Explain the TOCTOU flaw and select an atomic reservation/CAS/transaction solution.

### Exercise 3 — Deliberately Locking Another User's Account

An account locks for one hour after three wrong OTPs, while an unauthorized party needs only the username to trigger those failures. Evaluate the DoS risk and design an alternative response that protects MFA while preserving recovery for legitimate users.

### Exercise 4 — Push Fatigue

An account keeps receiving unfamiliar login prompts after its password leaked. Design push send limits, context display, number matching, deny button, and verifier-side handling. Why does number matching not automatically equal phishing resistance?

### Exercise 5 — SMS Flooding

The "Resend code" button lacks a cooldown; an unauthorized user can continuously trigger codes to a victim's phone. Design separate **issuance** and **verification** budgets, plus anti-account-enumeration and cost controls.

### Exercise 6 — Recovery as a Bypass

Primary MFA is in cooldown, yet the recovery page lets anyone reset all factors using a password and easily looked-up questions. Identify which assurance conditions are broken and how to bring recovery under a separately protected workflow.

### Exercise 7 — Two Geographic Regions

Two regions receive the same OTP and replicate counters/`consumed` state lazily. Both return success. Describe the consistency bug and pick a sufficiently strong decision source/conditional update; explain latency or availability trade-offs.

### Exercise 8 — Supporting Legitimate Users

A group of users on a mobile network sharing an IP gets blocked by a global limit. Propose tiered limits, sufficiently strong backup methods, false-positive reduction, and operational metrics.

### Self-Assessment Questions

1. How do rate limiting, replay resistance, and phishing resistance differ?
2. Why can low-entropy OTPs not rely on expiration alone without attempt limits?
3. Which independent scopes should have quotas in an MFA flow?
4. Why are IP-only blocking and account-only locking both flawed?
5. How do cooldown, temporary lockout, and disabling MFA differ?
6. Should creating a new challenge automatically reset the factor budget?
7. Why must counters update atomically when concurrent requests arrive?
8. What does push number matching help with, and what does it fail to guarantee?
9. Why does WebAuthn still need quotas/anti-abuse despite not using short OTPs?
10. When the limiter store fails, may the system let all requests pass?
11. What information must be excluded from MFA logs?
12. Why do recovery and enrollment also require throttling and step-up?

## 18. Suggested Answers and Self-Grading Criteria

**Exercise 1:** TOTP rotates over time yet attackers can keep trying across steps; per-factor/account budgets must persist across new codes, combining short/long windows and single-use.

**Exercise 2:** Both requests see one remaining attempt before the other updates. Must **reserve attempt atomically** and synchronize consumption state. Execute inside a transaction or via proper CAS/conditional writes and verify commit outcomes.

**Exercise 3:** Outsiders can cause DoS with wrong requests; avoid indefinite full-account locks from a single signal. Temporarily lock the challenge/factor, limit per source and account, monitor, and provide recovery without lowering assurance.

**Exercise 4:** Cap push sends, prevent accumulating multiple pending prompts, display context, number matching, and suspicious-login reporting. Number matching reduces accidental approvals but **does not provide cryptographic binding to RP/origin**.

**Exercise 5:** Separate budgets for **sending codes** (account/destination/purpose/source) and **trying codes** (challenge/factor/account); external messages must not leak account existence. Never issue unlimited new codes to evade counters.

**Exercise 6:** Weak recovery lets factors be replaced without proving proper authority. Require approved recovery, attempt limits and authority checks, audit/notifications, never using easily guessed questions as an MFA bypass.

**Exercise 7:** Eventual consistency lets both regions treat the code as unused. Need a consistent decision point or sufficiently strong coordination before granting success; never wait for "post-login sync."

**Exercise 8:** Decouple per-account/factor quotas from IP limits, account for NAT/VPN and real risk, provide strong backup authentication. Measure false lockout rates, step-up completion rates, error rates, and support costs.

**A passing solution** must clearly specify **what is limited**, **lock/unlock duration and conditions**, **authoritative state source**, **authentication evidence not being replaced**, **concurrency testing**, and **DoS/false-positive mitigation**. Simply writing "block IP after a few failures" is insufficient.

## 19. Conclusion

Rate limiting in MFA is not just putting a counter on an OTP form. Sound design needs **coordinated budgets** across challenge, authenticator, account, source, and operation type; separates **code verification** from **code issuance/delivery**; mitigates **push fatigue**; and protects **enrollment/recovery**.

**Temporary lockouts** stop guessing streaks yet must carry clear scopes, durations, and recovery paths so they do not become a DoS tool against legitimate users. In multi-server environments, attempt budgets and OTP consumption state must be **atomic, consistent, and fail-safe**; never issue a session before completing checks and committing authoritative state.

Ultimately, MFA protection is part of the **full authentication lifecycle**: guarding against guessing, replay, phishing, flooding, recovery abuse, session hijacking, and false lockouts. The goal is raising attacker cost while ensuring legitimate users keep account access **without lowering security assurance**.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator requirements, rate limiting, OTPs, session protection, and factor management.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): throttling controls for authenticators, OTPs, and activation secrets.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): assurance levels and reauthentication.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout, and anti-abuse.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, authenticator selection, recovery, and lifecycle protection.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): multi-layer limits, bot assessment, defending against distributed sources.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset controls and preventing mass code sends.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and revocation.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based one-time passwords and anti-reuse.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based one-time passwords, attempt limits, and resynchronization.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): the `429 Too Many Requests` status code.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): challenge, origin, RP ID, assertion, and UP/UV in public-key authentication.
