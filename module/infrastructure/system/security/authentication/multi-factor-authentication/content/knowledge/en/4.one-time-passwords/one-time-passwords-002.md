# HOTP: Counters and State Synchronization

**HOTP (HMAC-Based One-Time Password)** is a mechanism for generating **one-time passwords** based on a shared secret key and an **event counter**. Instead of changing codes over time like TOTP, HOTP generates a new code when the counter increments. A hardware token with a button, for example, can generate one code each time the user presses the button; the verifier on the service side must know **which counter values are still permitted for acceptance**.

This very characteristic creates the core problem: **the user's device and the verifier do not always increment their counters at the same time**. If a user generates several codes without submitting them, the device's counter moves ahead while the server's counter stands still. If the server checks only a single exact position, the next valid code will be rejected. Conversely, if the server accepts too many positions for login convenience, the probability of guessing a code and operational risks increase.

This lesson belongs to the **One-Time Passwords** chapter of the **multi-factor authentication (MFA)** module, presenting HOTP principles per **RFC 4226**, counter state semantics, the *look-ahead window*, resynchronization, replay resistance, and attempt limiting. The concepts apply generally to hardware tokens, authenticator apps, and identity services, **independent of any programming language**.

## 1. What Data Does HOTP Use?

HOTP requires two essential inputs:

- **`K` — Shared secret:** the secret key provisioned when binding the authenticator to the account. The code-generating device and the verifier must hold corresponding keys. The key is never transmitted alongside each OTP code.
- **`C` — Counter:** a non-negative integer counter value, represented as **8 bytes in big-endian order** in standard computation. Both parties must agree on the starting value and increment rules.

The output is a code consisting of **`d` decimal digits**, commonly 6 or 8 digits. HOTP is a **stateful** mechanism on both the device and the verifier; the two states are related but not necessarily equal at every moment.

| Component | Role | Illustrative Example |
| --- | --- | --- |
| `K` | Secret key to compute HMAC | Strong random value, protected on both sides. |
| `C_device` | Index used to generate the next code on the authenticator | `103`. |
| `C_server` | Lowest index the verifier still accepts | `100`. |
| `d` | Decimal code length | `6` digits. |
| `W` | Number of counter positions the server is willing to search | `5` positions: 100–104. |
| `q` | Number of code attempts allowed by policy within a control interval/cycle | Value designed by the system based on risk. |

In the table above, `W` is defined as the **number of candidates**; if `C_server=100` and `W=5`, the server checks `100, 101, 102, 103, 104`. Some documents call this search range parameter `s`. When designing or reading configuration, confirm whether **`s` is the count of positions or the maximum offset** to avoid off-by-one errors.

### Is HOTP Automatically MFA?

**No.** HOTP describes **one code verification method**, typically used to prove control of the authenticator holding `K`. When combined with an independent factor such as a password, the system **can** satisfy MFA if the factors are genuinely independent and verification is properly bound to the session/account. HOTP alone does not automatically turn every login flow into multi-factor authentication.

HOTP is also **not an origin-bound phishing-resistant method**: a phished code relayed immediately to the real service can still be accepted if not yet consumed.

## 2. The HOTP Formula per RFC 4226

Conceptually:

\[
\operatorname{HOTP}(K,C) =
\operatorname{DT}(\operatorname{HMAC\text{-}SHA1}(K,C))
\bmod 10^d
\]

Where:

- `HMAC-SHA-1` is the operation creating a **message authentication code** from key `K` and counter `C`. This is the standard choice of **RFC 4226**; mentioning SHA-1 here does not mean using raw SHA-1 to store passwords.
- `DT` (*dynamic truncation*) extracts a 31-bit non-negative integer from the 20-byte HMAC result.
- `mod 10^d` restricts the output to a range of `d` digits after left-padding with leading zeros if needed.

### Step-by-Step Computation, Conceptually

1. Represent counter `C` as **8 bytes, big-endian**.
2. Compute `HMAC-SHA-1(K, C_bytes)` to obtain a 20-byte string.
3. Take the **low 4 bits** of the last byte as `offset`.
4. Starting at `offset`, extract 4 consecutive bytes of the HMAC, clearing the highest sign bit to obtain a **31-bit non-negative integer**.
5. Take that integer modulo `10^d`.
6. Format as a decimal string of **exactly `d` digits**; codes starting with `0` must retain leading zeros.

```text
Shared Key K       Counter C
     |                 |
     |         8-byte big-endian encoding
     |                 |
     +-------> HMAC-SHA-1 <-------+
                     |
               20-byte HMAC
                     |
             Dynamic truncation
                     |
                 31-bit value
                     |
                 mod 10^d
                     |
          d-digit HOTP code
```

**This is not data encryption.** The short numeric code does not allow recovering the key if HMAC is used properly, but because the code space only has `10^d` possibilities, **the verifier must limit attempts**.

### Verification with Public Test Vectors

RFC 4226 publishes an example using `K` as the 20-byte ASCII string `12345678901234567890` and 6-digit codes:

| Counter `C` | 6-digit HOTP |
| ---: | --- |
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |
| 3 | `969429` |
| 4 | `338314` |

These values are for **verifying standards-compliant implementation behavior**, not keys to use for real accounts. In production, keys must be generated from an appropriate cryptographic random source rather than choosing a predictable string like the RFC example. RFC 4226 requires sufficiently strong keys—at least 128 bits and recommending 160 bits.

## 3. Two Counters: Why Do States Desynchronize?

Let:

- `C_device`: the position **the authenticator will use to generate the next code**.
- `C_server`: the position **where the verifier will start looking for the next valid code**.

A typical HOTP device increments its counter **after every code generation**, even when the user does not submit that code to the service. The server should increment its counter **only when it has verified and consumed a valid code**, never merely upon receiving a wrong entry.

### Example: Generating Three Codes Without Using Them

Assume both sides initially start at `C=100`:

| Event | Counter used to generate code on device | `C_device` after event | `C_server` |
| --- | ---: | ---: | ---: |
| Start | — | 100 | 100 |
| User generates code, does not submit | 100 | 101 | 100 |
| Generates second code, still does not submit | 101 | 102 | 100 |
| Generates third code, still does not submit | 102 | 103 | 100 |
| Generates and submits next code | **103** | **104** | 100, awaiting verification |

If the server only checks `HOTP(K,100)`, the code from position `103` will be rejected even though the authenticator is genuine and still holds the right `K`.

**The cause is not clock skew.** HOTP is **event-based**, so adjusting the device's clock generally cannot fix a counter discrepancy. What needs resolution is **event state synchronization**.

### Other Causes of Counter Desynchronization

- User presses the button multiple times while looking at the screen but only uses the final code.
- A code is generated and never submitted due to network loss, closing the page, or session expiration.
- An authenticator is restored from a backup containing an **old** counter while the server has already moved further ahead.
- The server updates the counter successfully, but the login response is lost; the user assumes the code wasn't used and re-enters it.
- The system has multiple verification servers using counter states that are not consistently synchronized.
- Two devices share the same seed and counter, but each increments independently, causing conflicts.

One must distinguish **forward device drift** (often resolvable within a look-ahead window) from **a device rolling back to the past** (old codes must be rejected to prevent replay).

## 4. The Look-Ahead Window

To tolerate a device generating some unsubmitted codes, the verifier can test a contiguous set of counter values **starting from the expected position onward**.

With `C_server=100` and `W=5`:

```text
Server holds C_server = 100

Allowed candidates:
  HOTP(K,100)
  HOTP(K,101)
  HOTP(K,102)
  HOTP(K,103)
  HOTP(K,104)

Submitted code matches position 103
  -> verification succeeds
  -> mark code at 103 as consumed
  -> update C_server = 104

Next verification:
  starts at 104, no longer accepts positions <= 103
```

**Update rule:**

\[
C_{\text{server,new}} = C_{\text{matched}} + 1
\]

Do not mechanically update to `C_server+1` when the code actually matched at a further position. In the example above, if only `C_server=101` were set, the user would next generate `104` and the gap would persist; worse, old positions could accidentally be re-accepted.

### What Happens When No Code Matches?

If no candidate matches, verification **fails**; do not alter `C_server` merely because a wrong code was entered. Apply attempt limits and log minimal event data without logging the OTP/seed value.

### Window Too Small or Too Large

| Choice | Pros | Cons |
| --- | --- | --- |
| `W=1` | Only one position; tiny guessing surface. | Easily desynchronizes if the user generates a code without submitting. |
| Moderate `W` | Tolerates a bounded number of skipped code generations. | Increases candidate count accepted by server; requires rate limiting. |
| Very large `W` | Rarely needs resynchronization support when device advances far. | Increases guessing probability, verification cost, and risk of unnoticed anomalies. |

There is **no single correct value of `W` for every system**. One must evaluate how the device generates codes, how many accidental presses a user might make, account risk level, and the availability of a secure resynchronization process.

## 5. Server-Side HOTP Verification Flow

```mermaid
sequenceDiagram
    actor U as User
    participant A as HOTP Authenticator
    participant C as Client / App
    participant V as MFA Verifier
    participant S as Credential State Store
    U->>A: Request HOTP code
    A->>A: Compute HOTP(K,C_device) and increment C_device
    A-->>U: Display d-digit code
    U->>C: Enter code
    C->>V: Submit code with session/challenge
    V->>S: Load credential, K, C_server, policy
    V->>V: Check rate limit, status, and window
    V->>V: Find matching C_matched
    alt Valid code, unconsumed state
        V->>S: Atomically update C_server=C_matched+1
        S-->>V: Success
        V-->>C: Factor verified for this transaction
    else Mismatch / expired session / state error
        V-->>C: Reject without leaking sensitive info
    end
```

The diagram above is a **functional flow**, not a mandatory network protocol. TOTP, push, and WebAuthn have different evidence flows; do not force their algorithms into an HOTP window.

### Language-Agnostic Pseudocode

```text
verify_hotp(account, credential_id, submitted_code, transaction):
    # 1. Validate transaction before consuming code
    require transaction.valid
    require transaction.bound_to(account)
    require transaction.not_expired_and_not_consumed

    # 2. Online attack controls
    enforce_rate_limit(account, credential_id, transaction, source_context)

    # 3. Read credential state securely
    credential = load_active_credential(credential_id, account)
    require credential.method == HOTP
    expected_counter = credential.next_counter
    window_size = credential.policy.lookahead_window

    # 4. Find matching code across allowed positions
    match = NONE
    for offset in 0 .. window_size-1:
        candidate_counter = expected_counter + offset
        candidate = HOTP(credential.secret, candidate_counter)
        if secure_equal(candidate, submitted_code):
            match = candidate_counter
            break

    if match == NONE:
        record_failed_attempt_without_otp()
        return DENIED

    # 5. Consume code AND verify transaction in one consistent operation
    success = atomically_consume_hotp_and_verify_transaction(
        credential_id=credential_id,
        counter_was=expected_counter,
        counter_now=match+1,
        transaction_id=transaction.id,
        require_transaction_still_pending=true
    )
    if not success:
        return DENIED_OR_RETRY_WITH_FRESH_CHALLENGE

    # 6. Return result only for the verified transaction
    record_success_without_otp_or_seed()
    return VERIFIED_FOR_THIS_TRANSACTION
```

**This is conceptual pseudocode, not a production implementation.** In a real system, **updating the counter and transitioning the transaction state** must share an atomic boundary/consistent error coordination to prevent scenarios where a credential consumes a code yet two requests are both elevated. Transaction design, network errors, timeouts, and concurrency must be verified against the specific database/infrastructure.

### What the Verifier Must Never Do

- Never return key `K`, expected codes, or detailed counter positions to the client.
- Never increment the counter simply because a code was submitted or entered incorrectly.
- Never roll back `C_server` to “let the user log in again” after an error.
- Never use a single global counter shared across all accounts/devices.
- Never allow the same code at the same counter position to be accepted a second time.
- Never issue a full session before MFA policy completion.
- Never let the client self-declare `mfa_verified=true` instead of relying on the verifier's result.

## 6. Resynchronizing When the Device Goes Too Far Ahead

If `C_device` falls **outside the look-ahead window**, entering a correct code from the device can still fail. Rather than expanding the window to thousands of positions for every login, there should be a **dedicated resynchronization flow**, protected by user identification and risk policy.

### Typical Resynchronization Workflow

1. Confirm the requester has **authority to act on the right account and authenticator**, e.g., via a sufficiently trusted session, a backup factor, or an approved support procedure.
2. Create a dedicated resynchronization session with **expiration, attempt limits, auditing, and account context**.
3. Require **two consecutive HOTP codes** freshly generated from the same authenticator, in the exact order prompted by the UI.
4. Search for a counter position matching **the entire consecutive pair**, within a bounded and rate-limited resync range.
5. Upon successful verification, update server-side state to **the position after the second code**, using an atomic operation.
6. Invalidate the resync session, record an audit log, notify the user, and return them to the normal authentication flow.

For example, if two codes were generated from `C=180` and `C=181`, after verification the verifier sets the next counter to `182`. This condition **does not prove all attacks are prevented**, but checking two consecutive codes reduces the chance of a random guess matching a single position across a large search space.

**Two consecutive codes are only a resync workflow pattern, not a license to skip identity verification.** If anyone can simply enter two codes on a public interface with a massive window, an attacker can still attempt guessing or cause denial of service. Resync requires attempt limits, requester authentication, monitoring, and stricter rules for high-risk accounts.

### When Not to Automatically Resynchronize

- The authenticator was just restored from an old backup and shows signs of the counter **rolling back** to already consumed positions.
- There are multiple signs of account takeover or unauthorized device replacement.
- Resync requests originate from anomalous sources, high attempt counts, or a revoked device.
- The service cannot accurately determine which credential needs updating.
- Counter data across server replicas is currently **inconsistent**.

In these cases, use a **revoke and enroll new authenticator** workflow or support with proper identity verification, rather than lowering the server counter to re-accept old codes.

## 7. Impact of the Search Window on Code Guessing Probability

A 6-digit HOTP code has at most **1,000,000** values. If the verifier checks a submitted code against **`W` counter positions**, there are more opportunities to match than checking a single position.

Assuming nearly uniformly distributed codes and unpredictable guesses, a conservative estimate for `q` attempts is:

\[
P(\text{at least one hit}) \lesssim
\min\left(1,\frac{qW}{10^d}\right)
\]

This is an **intuitive estimate/upper bound**, not a formula replacing RFC analysis. It excludes leaked keys, phishing, multiple accounts, correlations between attempts, or lockout/rate-limit policies. How `W` is counted must match the actual number of candidates checked.

Illustrative examples:

| Configuration | `q` attempts | `W` candidates | Approximate bound for 6-digit code |
| --- | ---: | ---: | ---: |
| Check exact next position | 10 | 1 | `10 / 1,000,000 = 0.001%` |
| Allow device up to 4 steps ahead | 10 | 5 | `50 / 1,000,000 = 0.005%` |
| Overly wide window | 100 | 100 | `10,000 / 1,000,000 = 1%` |

**Takeaway:** widening `W` or allowing more attempts both increase the chance of guessing correctly. You cannot compensate for a weak rate-limit policy simply by calling a code “one-time”.

### Attempt Limits Must Be Implemented Server-Side

Combine the following:

- Limit attempts per **account and credential**.
- Correlate request source, device, and anomalous behavior; do not rely solely on a single IP.
- Separate limits for **enrollment, verification, and resynchronization**.
- Progressive delays or adaptive controls, mindful of the risk of abusing lockouts against legitimate users.
- Audit and alert on frequent invalid attempts, unusual counter jumps, or bursts of resync requests.

Do not return remaining attempt counts, approximate counter positions, or expected codes in responses if they aid attacker inference.

## 8. Replay Resistance and Concurrency Errors

A verified HOTP code **must be consumed**, meaning the verifier will not re-accept the same counter position on subsequent tries. That is the practical meaning of “one-time”, not that a code disappears after 30 seconds.

### Replay After Acceptance

If the verifier accepts a code from `C=103` and updates `C_server=104`, then codes from `C≤103` must be rejected. Even an unsubmitted code from `C=102` is no longer valid once the server has skipped past that position.

### Two Nearly Simultaneous Requests

Suppose two requests concurrently submit **the code for `C=103`**:

```text
Initial state: C_server = 100

Request A: reads 100, finds code at 103
Request B: reads 100, also finds code at 103

IF both write without coordination:
  A may be accepted
  B may also be accepted   <- replay/race

CORRECT:
  One request atomically updates 100 -> 104
  The other sees changed state and cannot re-consume code 103
```

**Transaction locks, compare-and-swap, or a storage mechanism with equivalent consistency** are required. Storing the counter solely in an individual application server's memory is insufficient when multiple instances receive requests.

### If the Verifier Updates the Counter but the Response Is Lost

The user might think login failed and re-submit the code just used. The server **must reject that code** because it has already been consumed. The UI should guide the user to generate the **next** code or retry via a properly managed session; never roll back the counter just to permit code reuse.

An MFA verification event should be bound to a specific **authentication transaction**. The verifier must ensure a completed request cannot be used to issue multiple unintended sessions, even during network errors or client retries.

## 9. Enrolling Authenticators and Managing Counter State

Right from **enrollment**, the system must clearly define the key and initial counter.

### Secure Steps

1. The user is authenticated strongly enough to **add a new authentication factor**.
2. The system generates a **cryptographically random `K`** and an initial counter state for the specific credential.
3. The secret is provisioned to the authenticator via an appropriate channel, avoiding logs, analytics, and unintended screenshots.
4. The user generates the first HOTP code to prove the authenticator received the correct secret and state.
5. The verifier validates the code and updates the counter to **the next unused position**.
6. Only after successful verification is the credential marked **active**; record the enrollment event and send a security notification.
7. Provide backup methods and a separate recovery workflow with risk-appropriate policies.

### What Information Must Be Stored?

| Data | Notes |
| --- | --- |
| **Credential ID and owner account** | Do not mix up credentials across accounts. |
| **Shared secret `K`** | Protect with encryption at rest, service permissions, and proper key management. |
| **Next expected counter** | Durable state, updated atomically and never moved backward. |
| **Code length / algorithm / `W`** | Consistent configuration between authenticator and verifier. |
| **Active/revoked status** | Revoked devices must never be used again. |
| **Audit / lockout / failed-attempt info** | Minimize data; never log seeds or codes. |

Because the verifier must compute `HMAC(K,C)` for candidate counters, **it cannot replace `K` with just a one-way hash like password storage**. This makes server-side secret protection especially important. If the HOTP seed database is leaked, an attacker can generate valid future codes.

**Each authenticator should have its own credential** with an independent key and state. Copying the same secret/counter to two devices and letting both increment independently creates unmanageable state discrepancies and increases key-exposure surface. When changing devices, prefer **enrolling a new credential and revoking the old credential** per policy.

## 10. HOTP vs. TOTP: Differing in the “Moving Factor”

HOTP and TOTP both generate OTPs from a secret key and a changing value, but they choose that changing value differently.

| Criterion | HOTP — RFC 4226 | TOTP — RFC 6238 |
| --- | --- | --- |
| Changing value | **Event counter `C`**. | **Time step `T`** derived from clock. |
| How a new code is generated | Typically each time the user requests/presses a button. | Automatically changes upon entering a new time interval. |
| Sync issue | **Device counter vs. verifier counter**. | **Clock and time step** of device vs. verifier. |
| Acceptance window | Look-ahead window for unused counters. | Neighboring time steps allowed to absorb clock skew/network delay. |
| After acceptance | Advance server counter past consumed position. | Prevent reuse of code in accepted time step per policy. |
| Does code auto-expire by time? | **Not under pure HOTP algorithm.** | Code is tied to time and acceptance window. |
| Mandatory controls | Rate limit, replay protection, atomic counter update, secure resync. | Rate limit, replay protection, time sync, suitable time window. |
| Phishing resistance | No. | No. |

**Do not apply TOTP clock-skew fixes to resolve HOTP drift**, and do not use HOTP's wide counter search to handle TOTP. A system can support both methods, but must store the **credential type** and select the right verifier.

**HOTP does not inherently expire in seconds/minutes.** A service can still attach a **timeout to the login/challenge session** and require the user to generate a new code when starting a new transaction. However, a challenge timeout is an application rule and does not replace advancing the counter and preventing replay.

## 11. HOTP Threat Model

| Threat | Why Is HOTP Affected? | Mitigations |
| --- | --- | --- |
| **Online code guessing** | 6–8 digit codes have a finite value space; wider windows create more candidates. | Multi-dimensional attempt limits, reasonable `W`, auditing, and abuse detection. |
| **Real-time phishing** | Attackers trick users into entering codes and relay them to the real service before consumption. | Prefer WebAuthn/FIDO2 when phishing resistance is needed; awareness, session and transaction protection. |
| **Replay or race** | Two requests with the same code may both succeed if state is non-atomic. | Monotonic counter, locks/CAS, and transaction binding. |
| **Seed `K` exposure** | Attackers can generate future codes. | Secure provisioning, encryption, access controls, secret lifecycle, and revocation. |
| **Desynchronization** | Device generates multiple unsubmitted codes or is restored from an old backup. | Moderate look-ahead, protected resync, never lower the counter. |
| **Device theft** | Someone controlling the authenticator can generate codes. | Device protection, additional factor per policy, prompt revocation on loss. |
| **Weak recovery path** | Attackers may reset HOTP using weak verification steps. | Recovery with identity verification, audit, and notification. |
| **State replication bugs** | Verifiers using stale distinct counters cause replay or user lockouts. | Consistent state store, atomic updates, backup/restore controls. |
| **Post-MFA session hijacking** | HOTP at login does not protect already issued cookies/tokens. | Session protection, reauthentication, and revocation. |

A correctly computed HOTP code does not prove the entire login workflow is secure. The verifier must **verify the right account/credential, stop abuse, update state properly, and only return results to an authorized transaction**.

## 12. Scenarios for Analysis

### Scenario A — Device Three Steps Ahead

**Input:** `C_server=100`, `W=5`, code submitted from `C=103`.

**Expected:** The verifier checks positions `100–104`, accepts the valid code at `103`, and saves `C_server=104`. Subsequent uses no longer accept codes from `103`.

**Mistake:** Updating the server only to `101`, or expanding the window to an extreme range “just to be safe”.

### Scenario B — User Re-Enters Just-Succeeded Code

**Input:** Code `C=103` was already consumed, `C_server=104`.

**Expected:** Reject the old code. If the client missed the success response due to network loss, instruct the user to generate a new code and verify session status rather than re-accepting the old code.

### Scenario C — User Presses Token Too Many Times

**Input:** Device counter moves ahead by more than `W` positions; codes fail to match.

**Expected:** Reject normal login; provide a **resync workflow** with identity verification, rate limiting, and auditing. Do not silently raise `W` system-wide.

### Scenario D — Two Requests Using the Same Code

**Input:** Two requests submit a valid code nearly simultaneously to two verifier instances.

**Expected:** Only **one** request successfully consumes the code and updates the counter. The other must fail or retry against the new state without granting privileges via the already consumed code.

### Scenario E — Database Restored from Old Snapshot

**Input:** Snapshot records `C_server=200`, while actual state prior to the incident had reached `C_server=260`.

**Risk:** Rolling back to an old counter can allow previously consumed codes to be reused.

**Expected:** Controlled state recovery via reliable logs/replication ensuring counters **never move backward**, or **revoke and re-enroll authenticators** if integrity cannot be restored. Never assume an old backup is safe state for continuing OTP verification.

### Scenario F — Two Devices Sharing One Seed

**Input:** Two devices copy the same `K` while counters increment independently.

**Risk:** One device can push the server counter past the other device's next code; one device cannot be revoked while keeping the shared seed safe.

**Expected:** Enroll each device with its own **credential ID, `K`, and counter**. When a device is lost, revoke the specific affected credential.

## 13. Testing Matrix for an HOTP Verifier

A rigorous test does not only check whether a valid code logs in. It must verify **before/after states** and concurrent competing requests.

| Case | Test Condition | Expected Result |
| --- | --- | --- |
| Code matches expected position | `C_received=C_server` | Accepted; new counter advances by one. |
| Code matches within window | `C_received=C_server+3`, `W≥4` | Accepted; new counter equals matched position + 1. |
| Code outside window | `C_received≥C_server+W` | Rejected; counter unchanged. |
| Past code | `C_received<C_server` | Rejected; no replay allowed. |
| Wrong code | Matches no candidates | Rejected, increment failure/rate-limit counter; HOTP counter unchanged. |
| Code with leading `0` | Expected code starts with `0` | Compare exact `d`-digit string without dropping `0`. |
| Expired challenge | Correct code but expired transaction | Reject auth; issue no new session. |
| Wrong account/credential | Code belongs to another device | Reject and log minimal event. |
| Two requests with same code | Concurrent requests to multiple instances | At most one acceptance. |
| Verifier restart | Restart after code consumption | Counter persists durably, never rolls back. |
| Valid resync | Two consecutive codes from same device via proper flow | Update counter past the second code. |
| Unauthorized resync | Only knows account/password without meeting recovery criteria | Reject state-changing action. |
| Revoked credential | Code properly computed from old seed | Reject because credential is inactive. |
| Repeated wrong attempts | Exceeds configured threshold | Apply rate limit/anti-abuse without leaking sensitive info. |

### Run Test Vectors Before Testing Synchronization

Verification order should be:

1. Compare generator and verifier HOTP outputs against **RFC 4226 public test vectors** to rule out counter encoding/HMAC/dynamic truncation bugs.
2. Verify starting values and counter increment behavior on the authenticator.
3. Verify window `W` and match-selection rules.
4. Verify atomic state updates, replay protection, timeouts, and network errors.
5. Verify resync and recovery.
6. Verify rate limiting, auditing, and multi-instance operation.

All testing must use **test seeds and test accounts**, never real keys or unauthorized systems.

## 14. Operating HOTP in Production Systems

### What to Monitor?

- Verification success/failure counts **by method**.
- Frequency of valid codes at large **counter offsets** from server state.
- Number of resynchronization requests, success rate, and rejections.
- Replay/race events, rate-limiting triggers, and credential revocations.
- Discrepancies across verifier instances, counter persistence latency, and state divergence after failover.
- Incidents involving enrollment, device replacement, device loss, and recovery flows.

Metadata such as pseudonymized `credential_id`, outcome, aggregated counter offset buckets, request ID, and timestamp may be recorded. **Never log seeds, actual OTP codes, QR provisioning payloads, or session tokens.** Log viewing permissions and retention periods must follow privacy policies.

### Implementation Principles

- Encapsulate counter state **per authenticator**, not as one system-wide counter.
- Maintain **durable, non-decreasing** state across restarts, failovers, and restores.
- Protect `K` during generation, provisioning, storage, and revocation; enforce access controls on the verifier.
- Design attempt limits for both regular login and resync.
- Maintain clear policies for lost, broken, cloned, or compromised devices.
- Protect sessions after MFA succeeds; never skip step-up for sensitive actions.
- When phishing resistance is needed, prefer **origin-bound** methods like WebAuthn/FIDO2 instead of just lengthening HOTP codes.
- Separate **technical faults** (such as forward counter drift) from **compromise indicators** (leaked seed or revoked device); do not treat every invalid code as a sync issue.

## 15. Knowledge Checklist

- [ ] Can explain that HOTP is event-based, uses `K` and counter `C`, and does not change with the clock.
- [ ] Knows `HOTP(K,C)` relies on HMAC-SHA-1, dynamic truncation, and `mod 10^d` per RFC 4226.
- [ ] Knows the counter is encoded as **8 bytes big-endian** and codes must preserve leading `0`s.
- [ ] Distinguishes `C_device` (next generation position) from `C_server` (lowest position still checked).
- [ ] Knows why generating unsubmitted codes causes the device to move **ahead** of the verifier.
- [ ] Clearly defines window `W` and which positions the server checks.
- [ ] After matching at `C_matched`, updates `C_server=C_matched+1` rather than erroneously incrementing by one.
- [ ] On a wrong code, does not increment the server counter.
- [ ] Once accepted, a code cannot be reused; updates must be atomic under concurrent requests.
- [ ] Knows when a separate **resync** is needed and why windows must not be unbounded.
- [ ] Understands that two consecutive codes in resync must be protected by requester verification and attempt limits.
- [ ] Knows why larger windows and attempt budgets increase OTP guessing probability.
- [ ] Understands how HOTP differs from TOTP regarding sync mechanisms and inherent code lifetimes.
- [ ] Protects shared secrets, counters, authenticator registries, transactions, and sessions.
- [ ] Does not assume HOTP resists phishing or post-MFA session hijacking.
- [ ] Has a plan for authenticator revocation/replacement, counter restoration, and abuse monitoring.
- [ ] Can fully describe the HOTP flow using **programming-language-independent** security terminology.

**Conclusion:** HOTP only generates matching codes when the device and verifier share the same **key `K`** and interpret **counter `C`** consistently. The practical challenge lies not in HMAC itself, but in **keeping state moving forward**: tolerating reasonable device lead, advancing the server past consumed positions, preventing replay, and avoiding races across instances. A reliable HOTP system requires standards-compliant cryptography, secret management, attempt limits, protected resync, durable state, and post-authentication session protection.

### References

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
