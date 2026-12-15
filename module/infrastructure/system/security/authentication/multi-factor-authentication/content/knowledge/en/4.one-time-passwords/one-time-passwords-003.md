# TOTP: Time, Clock Skew, and Acceptance Windows

## 1. Why Can a TOTP Code Look Right on a Phone Yet Still Be Rejected?

You open your authenticator app and see a six-digit code with about 8 seconds left. You enter the code into the service, but the system reports **“invalid code”**. You try again with the next code and sign in successfully. The cause may not be a typo: TOTP codes are generated from **time**, while the phone and server do not necessarily share the exact same clock.

The opposite situation also merits attention. To reduce errors for users with slight clock drift or who enter a code right at the rollover moment, a service may accept codes from adjacent time intervals. This improves usability, yet simultaneously **expands the number of codes the server checks during a single verification**. If the window is too wide or lacks attempt limits, security degrades.

This lesson belongs to the **One-Time Passwords** chapter on general multi-factor authentication (MFA) security, independent of any programming language or specific product. We examine three points that determine TOTP correctness:

- **Time step:** how time is divided into intervals to generate codes.
- **Clock skew/drift:** why two sides can compute different codes at the same real-world instant.
- **Validation window:** how many time intervals the server is allowed to check to balance usability and security.

**Objectives:** After this lesson, you will be able to read the TOTP formula accurately, compute step indices from Unix time, analyze cases near the 30-second boundary, design bounded skew-acceptance rules, explain replay prevention, and build safe test scenarios.

> **Key point:** TOTP does not rely on the “12:34” wall-clock display on screen, nor does it require the authenticator app to fetch codes from the Internet every 30 seconds. It uses a **shared secret** and a **time step index**. The code is generated on the device and recomputed by the verifier using matching rules.

## 2. What Is TOTP and How Does It Differ from HOTP?

**TOTP (Time-Based One-Time Password)** is a method for generating time-based one-time passwords. It is standardized in **IETF RFC 6238**, built on the **HOTP (HMAC-Based One-Time Password)** algorithm of **RFC 4226**.

| Characteristic | HOTP | TOTP |
| --- | --- | --- |
| Changing element | Event counter `C` incrementing per use. | Time step index `T` incrementing on entering a new time interval. |
| Secret | Secret key `K` registered between authenticator and verifier. | Also uses secret key `K`. |
| Sync mechanism | Counter management; needs resync if both sides fall out of step. | Time synchronization and step-calculation rules. |
| How codes change | When the counter increments. | When changing time step, e.g., every 30 seconds. |
| Prominent issue | Counter drift and resynchronization. | Clock skew, boundary codes, and acceptance window. |
| Phishing-resistant? | Not inherently. | Not inherently; codes can be relayed while valid. |

TOTP **does not become MFA by itself** when standing alone: it is typically a possession-based authenticator paired with a password or participating in another multi-factor design. Factor classification and assurance level must evaluate the full mechanism, not merely whether a UI asks for an “OTP code”.

### Example Usage Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as TOTP App
    participant V as Verifier
    Note over A,V: Same secret K and parameters T0, X, digits, algorithm registered
    U->>A: Open authenticator app
    A->>A: Compute time step T and TOTP(K,T)
    A-->>U: Display current code
    U->>V: Submit code in auth request
    V->>V: Compute expected codes within allowed window
    alt Valid code, unused, and within attempt limit
        V-->>U: Accept TOTP factor
    else Invalid
        V-->>U: Reject
    end
```

The server must know the **account's registered secret** and verification policy. The six-digit code does not contain the full secret key; it is only a short output computed from the key and time.

## 3. The TOTP Formula: Understanding `T0`, `X`, and `T` Correctly

RFC 6238 specifies:

\[
T = \left\lfloor \frac{t-T_0}{X} \right\rfloor
\]

Where:

| Symbol | Meaning | Illustrative Value |
| --- | --- | --- |
| `t` | Current instant in **Unix time**, in seconds. | `1 700 000 000` seconds since Unix epoch. |
| `T0` | Starting epoch from which time steps are counted. | Usually `0` (Unix epoch). |
| `X` | Length of each time step, in seconds. | Commonly `30` seconds. |
| `T` | Integer step index; used as the counter input to HOTP. | `floor(t/30)` if `T0=0`, `X=30`. |
| `K` | Secret key shared between authenticator and verifier. | Protected random secret, **not** the OTP code. |
| `digits` | Number of decimal digits in the OTP. | Commonly `6`; can be `8` when supported by both sides. |
| `algorithm` | HMAC function agreed upon by both sides. | HMAC-SHA-1 is common for compatibility; RFC supports SHA-256, SHA-512. |

General formula:

\[
\mathrm{TOTP}(K,t)=\mathrm{HOTP}\left(K,\left\lfloor\frac{t-T_0}{X}\right\rfloor\right)
\]

HOTP applies **HMAC** over the counter index encoded per the standard's rules, followed by **dynamic truncation** and reduction to the desired number of digits. A six-digit OTP can start with `0`: when comparing or displaying, all six characters must be preserved rather than turning `004281` into `4281`.

**Important:** `T0=0` and `X=30` are widely used choices, but not every authenticator automatically uses the exact same parameters. Both sides must agree on the **secret, reference epoch, period, HMAC algorithm, and digit count**. Mismatching even one parameter can cause codes to fail every time, even with perfectly synchronized clocks.

### Calculating Step Indices by Hand

If `T0 = 0` and `X = 30`:

| Unix time `t` | Calculation | Step index `T` |
| --- | --- | --- |
| `29` | `floor(29/30)` | `0` |
| `30` | `floor(30/30)` | `1` |
| `59` | `floor(59/30)` | `1` |
| `60` | `floor(60/30)` | `2` |
| `89` | `floor(89/30)` | `2` |
| `90` | `floor(90/30)` | `3` |

Seconds `59` and `60` are only **one second** apart, yet belong to **two different steps**. Conversely, seconds `60` and `89` are 29 seconds apart yet share the same index `T=2`.

Therefore, you cannot predict “two clocks 5 seconds apart will definitely yield the same code”: if they straddle a step boundary, they may be generating different codes.

## 4. Unix Time, Time Zones, and Device Clocks

**Unix time** describes elapsed time since the epoch as a timestamp convention, not a formatted string with a time-zone label. At the same real-world instant, a device in Vietnam and a server in Europe must compute the **same timestamp** even though their clocks display different local times.

Consequently:

- Changing the display **time zone** from UTC to UTC+7 does not by itself break TOTP if the system clock maintains the correct absolute time.
- **Daylight Saving Time (DST)** is not a natural cause for code changes if TOTP is computed from an accurate Unix timestamp.
- Setting the **system date/time** wrongly, misconfiguring sync, or a device running slow/fast are the typical causes of drift.
- A TOTP app can compute codes **offline**: it needs no Internet connection per cycle once it has the secret and a sufficiently accurate clock.
- The code does not depend on the countdown timer visible to the user in the app. The countdown bar merely reflects the remaining time in the app's current step.

A device can show “correct local time” because the user manually adjusted the display while the underlying timestamp remains wrong; conversely, displaying a different time zone need not affect the algorithm. When investigating, check the **absolute time and sync source**, not just two clock faces.

## 5. Time Boundaries: Why Do Codes Change Abruptly?

Each step lasts `X` seconds. With `X=30`, let consecutive steps be `k-1`, `k`, `k+1`:

```text
Time (seconds)    →  ... | 30k-30        | 30k           | 30k+30        | 30k+60 ...
Step T            →      | k-1           | k             | k+1           |
Generated code K  →      | OTP(K,k-1)    | OTP(K,k)      | OTP(K,k+1)    |
                                ↑                 ↑                 ↑
                            old code         current code       next code
```

The app normally only **displays** the code for the step it is currently computing. When the step rolls over, the code switches immediately rather than fading gradually. A new code can certainly begin with `0` or coincidentally match another code due to truncation down to few digits; accidental collisions do not alter replay-prevention rules.

### Three Entry Scenarios

1. **Start of step:** user has plenty of time to type the code; minimally affected by typing or network latency.
2. **End of step:** user sees code `k` but clicks submit after the server has moved to `k+1`; if only the current step is accepted, the request may be rejected.
3. **Fast-running device:** app already displays code `k+1` while the server is still on `k`; if the window disallows future steps, the code is also rejected.

The decisive factor is the **step index computed by each side**, not the minute on screen and not just “the code had 5 seconds left” on the phone.

## 6. Clock Skew: How Much Error Matters?

Two terms are frequently conflated:

- **Clock offset/skew:** how many seconds fast or slow a device is relative to the server at a given instant.
- **Clock drift:** the change in offset over time, e.g., a device clock gradually running faster after days without synchronization.

With the same `T0` and `X`, let `t_s` be the server's time and `t_c` be the device's time:

\[
T_s = \left\lfloor \frac{t_s-T_0}{X}\right\rfloor,\qquad
T_c = \left\lfloor \frac{t_c-T_0}{X}\right\rfloor,\qquad
\Delta T = T_c-T_s
\]

**`\Delta T`** is the offset measured in *steps*, not seconds. A small offset can produce `\Delta T=1` right across a boundary.

Example with `T0=0`, `X=30`:

| Server time `t_s` | Device time `t_c` | Offset (sec) | `T_s` | `T_c` | `\Delta T` |
| --- | --- | ---: | ---: | ---: | ---: |
| `75` | `75` | `0` | `2` | `2` | `0` |
| `59` | `60` | `+1` | `1` | `2` | `+1` |
| `60` | `59` | `-1` | `2` | `1` | `-1` |
| `89` | `119` | `+30` | `2` | `3` | `+1` |
| `89` | `120` | `+31` | `2` | `4` | `+2` |
| `60` | `120` | `+60` | `2` | `4` | `+2` |

**Conclusion:** “Allowing one step of skew” is **not** the same as “every clock off by at most 30 seconds is valid” across a fixed second range. TOTP windows are primarily implemented over **neighboring counters**, and step offset depends on proximity to step boundaries.

### Distinguishing Clock Skew from Enrollment Errors

If every code fails even after verifying the clock and period are accurate, the issue may also be:

- Secret `K` on the phone does not match the registered one.
- User selected the wrong account in the authenticator app.
- Digits, HMAC algorithm, `T0`, or period `X` differ.
- Old authenticator was revoked or replaced.
- Service is enforcing lockout, attempt limits, replay prevention, or another auth step failed.

Do not automatically widen the TOTP window whenever a user reports an invalid code. First **classify the root cause**.

## 7. Acceptance Window: Which Steps Does the Server Check?

The verifier typically computes codes for a set of step indices around the server's time. Notation:

- `T_s`: current step according to the server.
- `w_-`: number of past steps permitted.
- `w_+`: number of future steps permitted.

The set of indices examined is:

\[
\{T_s-w_-,\ldots,T_s-1,T_s,T_s+1,\ldots,T_s+w_+\}
\]

The maximum number of positions checked in one verification is:

\[
N=w_-+1+w_+
\]

Example with `X=30`:

| Illustrative Policy | Counters Tried | Step Count `N` | Meaning |
| --- | --- | ---: | --- |
| **Current only** `(0,0)` | `T_s` | 1 | Strict; prone to rejecting codes near boundaries. |
| **One past step** `(1,0)` | `T_s-1,T_s` | 2 | Accepts codes that just rolled over on the server. |
| **One step each side** `(1,1)` | `T_s-1,T_s,T_s+1` | 3 | Accommodates latency and minor skew in both directions. |
| **Two steps each side** `(2,2)` | `T_s-2,\ldots,T_s+2` | 5 | Tolerates larger skew but increases guessing risk. |

These are **policies for analysis**, not a claim that all services default to ±1 step. Under RFC 6238, the verifier must consider transmission delay and drift; the specification recommends limiting adjacent steps checked rather than widening arbitrarily. A real deployment may be asymmetric, track per-device drift state, or enforce stricter policies.

**Design rule:** expand the window only enough to cover measured error and usability needs. Every additional step adds another candidate code per verification, requiring brute-force and replay protections alongside it.

## 8. “How Long Does a Code Live?” — Separating Display from Acceptance

With a 30-second period, an app usually displays a code for **30 seconds**. However, how long the server **can accept** that same code depends on the validation window and consumption state.

Suppose a code is generated for step `k`:

- If only the current step is accepted: code `k` is accepted while the server is at step `k`, a 30-second interval.
- If the server accepts one past step and one future step: code `k` *can* match when the server is at step `k-1`, `k`, or `k+1`. By server time, that is a **span of three steps, 90 seconds total**.
- That **does not mean the app displays the code for 90 seconds**: it only displays it while the **app's clock** is in step `k`.
- That a code *algorithmically matches* also does not mean it can be used multiple times: once accepted, the verifier must apply **replay protection**.

For instance, with a `[-1,0,+1]` window, the server can begin accepting code `k` before the server's clock enters step `k`. The goal is supporting fast-running devices; a consequence is that an exposed code may have a longer window for relay. The utility of the window must be balanced against this risk.

**Do not conflate:** `period=30s`, `code display duration=30s`, and `interval during which the server may accept a code` are three separate concepts.

## 9. Replay Prevention: Time Validity Does Not Mean Acceptable Twice

TOTP is a **one-time password**, not just a “fast-expiring password”. RFC 6238 requires that a verifier **must not accept a second time** an OTP that was already successfully used. If it merely checks whether the code matches within the window without remembering used state, someone else can replay the same code while it remains in the acceptance span.

Example:

1. The user submits the OTP for step `k` and authenticates successfully.
2. Within the same window, another request containing that exact OTP arrives.
3. The verifier must **reject reuse**, even though the algorithm still computes a matching value.

Distinguish between:

- **Matching code:** cryptographic evidence matches the key and a counter in the candidate set.
- **Accepted code:** the code matches, has not been used under replay-prevention policy, has not exceeded attempt limits, and all related authentication conditions pass.

### Replay-Prevention State in Real Systems

A verifier design should record usage linked to the **account/authenticator and accepted time step**. In server clusters, this state must be consistent across nodes. If two nodes check the same valid code nearly simultaneously without shared state, both could accidentally accept the same OTP.

Essential requirements:

- **Check and record usage atomically** to defeat two parallel requests.
- Do not store used codes only in local memory of a single server when running multi-node.
- Bind state to the **specific authenticator**; a user may have multiple independently registered apps/devices.
- Explicitly define behavior when an accepted counter lies in a **future step** (allowed by the window) and the server clock subsequently reaches that step.
- Do not clear used state just because the user refreshes the page or resends a request.

Some designs track the **last accepted counter** monotonically; others store consumed counters over the replay-protection interval. The choice depends on policy, especially when offsets are permitted and clocks can adjust. What is mandatory is **never re-accepting the same successfully used OTP** during the period the system still considers it valid.

**Note:** because codes have finite digits, two distinct counters can occasionally yield the same digit string. Thus, the verifier must handle matching multiple candidates without breaking the one-time rule, rather than assuming an OTP string uniquely identifies one counter.

## 10. Larger Windows Mean More Guessing Opportunities

Suppose an OTP has `d` digits and code generation is distributed closely enough to uniform without knowledge of the secret. There are `10^d` possible strings. If the verifier tests `N` candidate counters, a random guess can match any candidate.

To illustrate **per-attempt guessing risk**, the approximate probability in a simple model is:

\[
P_{\text{hit per attempt}} \approx \frac{N}{10^d}
\]

Example with window `[-1,0,+1]` giving `N=3`:

| OTP Digits | Possible Strings | Approximate probability for **one guess** with 3 candidates |
| --- | ---: | ---: |
| 6 | 1,000,000 | `3/1,000,000`, about `0.0003%` |
| 8 | 100,000,000 | `3/100,000,000`, about `0.000003%` |

This is an **approximation to understand trade-offs**, not a guarantee of strict code independence or that bypassing OTP alone completes a login. Real strength also depends on the secret key, HMAC, implementation, attempt count, other factors, and accepted login/recovery paths.

If a system permits thousands of unlimited guesses, cumulative risk changes drastically compared to a single request. Therefore:

1. **Rate-limit failed attempts** per account and appropriate signals.
2. Apply backoff, blocks/delays, and risk-based alerts without making mass account lockouts overly easy to trigger.
3. Never return error messages revealing “code invalid because it was off by one step” to external users.
4. Enforce replay protection even when an OTP lies within the valid window.
5. Consider adding step-up or stronger authentication for sensitive actions.
6. Never widen the window simply to reduce support tickets if the real cause is clock or enrollment error.

**Principle:** the window is only a time-sync tolerance, not a substitute for strong authentication, rate limiting, and anomaly monitoring.

## 11. Clock Synchronization and Handling Device Drift

When users report “code just appeared but got rejected”, inspect starting from the **least intrusive causes**:

### 11.1. For Users

- Select the right account in the authenticator app; multiple accounts often have similar names.
- Enable automatic **date/time** and **time zone** updates when the device supports it. What matters for TOTP is absolute time.
- Ensure the device time was not altered manually for other purposes; recheck after travel, device restores, or running virtual environments.
- Use a fresh code at the **beginning or middle of a step**, avoiding entry when the countdown bar is nearly empty.
- Retry only within allowed limits; do not submit bursts of consecutive codes that could trigger anti-guessing defenses.
- If errors persist, use backup methods or official support channels to check **enrollment**, without disabling MFA.

Some authenticator apps offer time sync/correction features; implementation varies by product. Do not treat “having Internet” as proof the clock is definitely accurate.

### 11.2. For Operators/Verifiers

- Use a reliable time source and proper sync mechanism, such as managed NTP, across servers.
- Monitor **clock offset**, sync status, and abnormal time adjustments across all nodes.
- Ensure verification nodes share identical `T0`, `X`, algorithm, digit count, and window policies.
- Do not assume containers or VMs automatically keep accurate clocks; they still depend on host/time infrastructure.
- Monitor TOTP failure rates by time region/host; one drifted node can cause intermittent user login failures.
- When detecting a server clock stepped backward or jumped forward, assess impact on **windows, replay state, and sessions**.
- Never change the system-wide window size just because one user's device has an incorrect date/time.

**Operational practice:** inspect verifier time infrastructure before blaming thousands of client devices. If only one cluster/node fails, inspect inter-node sync; if only one user fails, check their clock, correct authenticator, and enrollment parameters.

## 12. Should Clock Drift Be Learned Automatically per Authenticator?

Some systems seek higher usability by **remembering a bounded offset** for devices whose clocks consistently skew. For example, the verifier detects that an authenticator consistently computes one step ahead of the server across trusted auth sessions, and records that offset for policy-governed checks.

This approach can reduce demands on users to constantly fix their clocks, but must be strictly controlled:

- **Never learn offsets from failed unauthenticated requests.** Attackers must not be able to steer the verifier into shifting its window via guessed codes.
- Only calibrate after **appropriate authentication evidence** and a securely designed verification flow.
- Cap maximum offset, per-adjustment delta, and retention duration; excessive drift warrants investigation or verified re-enrollment.
- Bind offsets to the **authenticator**, never apply one default shift across all users in an organization.
- Ensure replay-prevention rules remain intact when the center window moves by the stored offset.
- Log and alert on unusual offset changes; avoid turning auto-calibration into a mechanism that accepts overly stale/early codes.

Illustrative logic:

```text
Authenticator A has verified and approved drift: +1 step.
Current server step T_s = 5000.

Instead of checking only around 5000, policy may
check around 5001 within a narrow defined range.

Must verify offset bounds, replay resistance, and
drift update conditions before acceptance.
```

This is a state-management pattern, **not a default setting applied to every service**. Some systems choose not to auto-calibrate and require users to fix their device time; either choice must rest on risk analysis and operational support.

## 13. Illustrating RFC 6238 with Public Test Data

RFC 6238 provides **public test vectors** for checking TOTP code generators. They are meant for learning and testing, **not** real user secrets.

Example from the HMAC-SHA-1 test vector set:

| Parameter | Value |
| --- | --- |
| Test secret `K` | ASCII string `12345678901234567890` (public in RFC). |
| `T0` | `0` |
| `X` | `30` seconds |
| Unix time `t` | `59` |
| Counter `T` | `floor(59/30)=1` |
| Algorithm | HMAC-SHA-1 |
| Output length | 8 digits |
| RFC OTP | **`94287082`** |

Changing `t` from `59` to `60` moves the counter from `1` to `2`. The algorithm's expected code will change, barring rare random collisions due to finite output.

**Do not compare an eight-digit code in a test vector against an app configured for six digits** and conclude the software is broken. Digit length is a parameter of both the authenticator and verifier.

### A Calculation Without Software

Suppose the server is at `t_s=89` seconds and the device is at `t_c=120` seconds, both with `T0=0`, `X=30`:

\[
T_s=\left\lfloor\frac{89}{30}\right\rfloor=2,\qquad
T_c=\left\lfloor\frac{120}{30}\right\rfloor=4
\]

The device is **31 seconds fast** yet off by **two steps**. If the server only inspects `T_s-1`, `T_s`, and `T_s+1`, i.e., `1,2,3`, the code for step `4` falls **outside the window**.

Compare with the device at `119` seconds: `T_c=3`, so the code lies within window `1,2,3` (assuming unused and other checks pass).

This is why a tiny time discrepancy near a boundary can change the outcome under a window policy.

## 14. Principle-Level Verification Flow

Below is a **language-independent logic description**, not production implementation code.

```text
Inputs:
  - Account identity / registered authenticator
  - User-supplied OTP
  - Protected secret K of the authenticator
  - Algorithm, digits, T0, X
  - Attempt limits, replay-prevention state, window policy

Step 1: Validate request and attempt rate limits.
Step 2: Obtain verifier's trusted timestamp.
Step 3: T_s = floor((timestamp - T0) / X).
Step 4: Build permitted candidate counter set,
        considering per-authenticator offset if policy allows.
Step 5: Compute expected OTP for each valid counter.
Step 6: Check submitted code against corresponding outputs,
        applying an appropriate constant-time comparison.
Step 7: Verify counter/code has not been accepted previously.
Step 8: Record consumed state atomically.
Step 9: Only then accept TOTP factor in the
        account authentication workflow.

If any step fails:
  - Reject, apply attempt limits, and write security log
    without exposing codes/secrets.
```

**Never trust a client-submitted timestamp as the source of truth** allowing the server to treat any code as valid: an attacker can arbitrarily forge client-side timestamps. The verifier must rely on its own clock and defined tolerance.

### What State Needs Protection?

Beyond secret `K`, the verifier may need to manage algorithm parameters, enrollment time, authenticator status, accepted counters, trusted offsets, and attempt limits. This data must be isolated per identity, access-controlled, and kept out of unnecessary logs.

Proper time configuration **cannot save** a system if an attacker can read all user TOTP keys. Quality of secret protection and enrollment/revocation workflows are prerequisites.

## 15. TOTP Enrollment: Why Parameter Mismatches Look Like Clock Drift

When a user binds a TOTP app to an account, the service supplies the secret and parameters in a format the authenticator understands. Commonly this is a QR code containing a URI following the `otpauth://totp/...` convention. Common fields include:

| Component | Purpose | Configuration Risk |
| --- | --- | --- |
| `secret` | Secret key used for HMAC, typically Base32-encoded for app entry. | Exposing the QR/secret allows someone else to generate identical codes. |
| `issuer` and account label | Helps users pick the right service/account. | Duplicate or ambiguous labels cause entering another account's code. |
| `algorithm` | HMAC-SHA-1, SHA-256, or SHA-512 as supported. | Mismatched algorithms between sides prevent codes from matching. |
| `digits` | Digit count, typically 6 or 8. | Different length causes rejection despite matching secret. |
| `period` | Step `X` (seconds), commonly 30. | Different periods between app and server cause constant drift. |
| `T0` | Epoch base for step counting if configurable. | Epoch disagreement shifts time step indices. |

Some authenticator apps **do not fully support every algorithm/period value specified in the URI**. Before broad rollout, test actual compatibility across approved apps; do not just generate a properly formatted QR and assume all phones produce identical codes.

**Enrollment security:**

- Generate secrets with sufficient entropy from a secure random source.
- Provision the secret over an authenticated enrollment session and protected connection.
- Require the user to prove the app generates valid codes before completing binding.
- Never include QRs, URIs with `secret`, TOTP seeds, or active codes in guide screenshots, analytics, or support tickets.
- Manage secrets on the verifier with appropriate access controls and encryption. Because the verifier must compute expected codes, **it cannot store only a one-way hash of the seed as with password checking**.
- When a device is lost or seed exposure is suspected, **revoke and reissue the authenticator**, rather than just resetting time.
- Maintain controlled backup/recovery methods so fixing time does not turn into a weak MFA-bypass workflow.

A sound support workflow never asks users to **read TOTP codes or send secret QR images** to staff to “sync the clock”.

## 16. Diagnosing TOTP Failures by Symptom

| Symptom | Hypothesis to Check | Appropriate Action |
| --- | --- | --- |
| **Fails only when entered near code rollover** | Typing/submission latency, step boundary, overly tight window. | Check server verification timestamp; advise entering earlier, tune bounded tolerance if policy permits. |
| **Every code wrong on one device** | Wrong clock, wrong account, stale seed, mismatched algorithm/digits/period. | Compare timestamps, enrollment status, and parameters; never ask user to send seed/QR. |
| **Same account succeeds intermittently** | Clock skew among verifier nodes; load balancer routes to different nodes. | Check time sync, config, and used-code state across nodes. |
| **Recently accepted code gets rejected on retry** | Replay prevention working properly. | Wait for next code or initiate a new auth flow; never disable replay protection. |
| **Device fast by roughly one step** | Future code falls outside current window. | Fix clock or apply approved drift policy; never open unboundedly. |
| **New device generates different codes from old device** | Different seed, period, or algorithm; new instance not fully enrolled. | Check device replacement workflow and initial code confirmation state. |
| **Code works on account A but fails on B** | Each account has a distinct seed; user picked wrong entry. | Check issuer/account labels; never share seeds across accounts. |
| **TOTP rejected after multiple attempts** | Rate limiting, temporary lockout, login risk, or step-up policy. | Follow support workflow, review secret-scrubbed logs; stop rapid retries. |
| **After reboot/VM restore, many users fail** | Server time skewed or sync unstable. | Check time infrastructure and nodes before altering enrollments. |
| **After changing MFA, old device codes still work** | Old authenticator not revoked or multiple factors still registered. | Audit authenticator list and revoke the proper device. |
| **MFA enabled but account hijacked via phishing** | OTP relayed in real time, or recovery/session compromised. | Investigate logs/sessions, revoke credentials, consider phishing-resistant methods. |

**Do not rely solely on an “invalid code” message.** One message can mask many states: wrong OTP, expired, already used, revoked authenticator, or attempt-limit lockout. The verifier should keep **sufficient internal logs for diagnosis**, while external responses must limit information that aids code guessing.

## 17. Time and Window Testing Matrix

When designing or evaluating a TOTP system, create **dedicated test accounts/seeds** and simulate time in an authorized environment. Never alter production OS clocks or disable NTP on live user-facing systems.

Table assumptions: `X=30` seconds, `T0=0`, server window `[-1,0,+1]`, no stored offset. Goal is to check *whether the step index lies in the window*; actual acceptance still depends on matching code, unused status, rate limiting, and account status.

| Case | Server Step `T_s` | App Step `T_c` | Expected **Window** Outcome |
| --- | ---: | ---: | --- |
| Both at second 75 | 2 | 2 | Inside window. |
| Server sec 59, app sec 60 | 1 | 2 | Inside window: app one step ahead. |
| Server sec 60, app sec 59 | 2 | 1 | Inside window: app one step behind. |
| Server sec 89, app sec 119 | 2 | 3 | Inside window: one step ahead. |
| Server sec 89, app sec 120 | 2 | 4 | Outside window: two steps ahead. |
| Server sec 90, app sec 29 | 3 | 0 | Outside window: three steps behind. |
| Server sec 90, app sec 120 | 3 | 4 | Inside window: one step ahead. |
| Reuse exact already-accepted OTP | Any valid step | Consumed counter | **Must reject for replay**, even if code still matches. |

### Mandatory Non-Time Tests

1. **Wrong algorithm/digits/period:** use lab credentials with mismatched parameters; system must reject without guessing secrets or silently downgrading policy.
2. **Wrong seed or wrong account:** same timestamp with different keys must not be treated as the same factor.
3. **Consecutive failures:** verify attempt limits, logging, and safe error responses.
4. **Concurrent submission of same OTP:** at most one valid request accepted under replay-protection rules, even across two distinct nodes.
5. **Node time skew:** verify clock sync before adding tolerance; detect anomalous nodes.
6. **Stepping server clock backward/forward in lab:** verify replay prevention and window enforcement follow policy after adjustment.
7. **Replacing authenticator:** verify old seed is revoked and new device's codes work after enrollment.
8. **Lost device:** test recovery workflow with lab accounts without dropping identity verification requirements.
9. **Login from fake page:** by design, OTP does not stop real-time relay; sensitive accounts require evaluating phishing-resistant methods rather than assuming passing TOTP tests suffices.

Do not conclude a system “meets all MFA standards” solely from testing rows in this table; this is a learning matrix focused on timing and safe code verification.

## 18. Exercises and Self-Assessment Questions

### Exercise A – Compute Counters Without Software

With `T0=0`, `X=30`, compute `T` at:

- `t=0`, `t=29`, `t=30`, `t=59`, `t=60`.
- `t=89`, `t=90`, `t=119`, `t=120`.

**Check answer:** respectively `0, 0, 1, 1, 2, 2, 3, 3, 4`. Explain why one second across a boundary can change the code.

### Exercise B – Evaluate Three Window Policies

Suppose `T_s=100`. List candidate counters for three policies:

- Current only `(0,0)`.
- One past step and no future step `(1,0)`.
- One past step and one future step `(1,1)`.

**Answer:** `{100}`; `{99,100}`; `{99,100,101}`. State pros and cons of opening an extra counter; explain why guessing attempts must be limited.

### Exercise C – Fast Clock Yet Code May Still Be Valid

Server is at second `89`, phone is at second `119`. One real-time second later, both remain 30 seconds apart. Compute each side's new counter and compare against window `[-1,0,+1]`.

**Hint:** initially `T_s=2`, `T_c=3`; afterward `T_s=3`, `T_c=4`, still one step apart. However, having the phone at second `120` **while server is at 89** creates a two-step offset. Boundary position matters more than saying “off by about 30 seconds”.

### Exercise D – Replay Prevention in a Two-Server Cluster

A valid OTP is submitted concurrently to two nodes. Both nodes compute a matching code inside the window.

**Question:** if “used code” state is stored only in each node's private RAM, what can happen? Propose principles for atomic recording and shared state without writing code.

**Hint:** both nodes can simultaneously accept the same OTP. Consistent shared state is needed, bound to the proper account/authenticator and counter.

### Exercise E – Analyze Product Choices

Service A uses 6-digit TOTP, ±2 step window, and no attempt limit. Service B uses 6-digit TOTP, ±1 step window, replay protection, and reasonable rate limiting. Service C uses WebAuthn with user verification.

**Question:** which service has the highest code-guessing risk, which offers better phishing resistance, and why can't a method be declared secure solely from a 30-second period?

### Review Questions

1. In TOTP, what do `T0`, `X`, `T`, and `K` mean?
2. Why can TOTP work offline?
3. Does Vietnam's time zone differing from UTC break TOTP if timestamps are accurate?
4. Why is a one-second skew sometimes enough for two sides to produce different codes?
5. How many candidate counters correspond to window `[-1,0,+1]`?
6. Does an OTP displayed for 30 seconds necessarily mean the server only accepts it for exactly 30 seconds?
7. Why is accepting a valid code a second time a security flaw?
8. Why must wide windows be paired with attempt limits?
9. Why should clock offset never be learned from failed authentication requests?
10. Does TOTP provide real-time phishing resistance equivalent to WebAuthn/FIDO2?
11. Which enrollment parameter mismatches can create the illusion of “clock drift”?
12. If multiple verification nodes have out-of-sync clocks or replay state, what errors can users encounter?

## 19. References and Conclusion

The following documents serve as baselines when building or evaluating a real-world TOTP policy:

- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://datatracker.ietf.org/doc/html/rfc6238): time formula, time step, test vectors, skew, and security requirements for code verification.
- [IETF RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://datatracker.ietf.org/doc/html/rfc4226): HOTP, dynamic truncation, verification requirements, and anti-guessing.
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator concepts, code-based authentication, verifier protection, lifecycle, and assurance levels.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): secret protection, enrollment, recovery, rate limiting, and OTP limitations against phishing.

**Remember three operational rules:**

1. **Accurate time:** both sides must share the key and parameters, computing steps from an appropriate Unix timestamp; offset in seconds does not map directly to offset in counters.
2. **Bounded tolerance:** acceptance windows accommodate boundary codes or clock skew, yet wider windows increase candidates; never use large windows as a substitute for time sync.
3. **Truly one-time:** accept a matching code only when valid, unused, within attempt limits, and all other conditions pass; replay protection must work across multi-server systems.

TOTP is a convenient way to strengthen account protection when used in a proper authentication mechanism, yet it **does not inherently resist real-time phishing**. For high-impact accounts, consider phishing-resistant cryptographic methods, session protection, and strict recovery workflows alongside accurate clocks and acceptance windows.
