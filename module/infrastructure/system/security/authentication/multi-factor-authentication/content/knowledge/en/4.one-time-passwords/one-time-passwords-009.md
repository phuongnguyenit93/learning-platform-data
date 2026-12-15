# How HOTP Uses HMAC, Counters, and Dynamic Truncation

**HOTP (HMAC-Based One-Time Password)** is a mechanism for generating one-time authentication codes from a **shared secret key** and an **event counter**. Instead of sending the root secret over the network on every login, the device produces a short code, commonly 6 or 8 digits, for the user to enter into the service. Because the service holds the same secret and counter state, it can independently compute the expected code to verify.

Three components make up HOTP:

1. **HMAC:** uses the secret key together with the counter message to produce a cryptographically authenticated value.
2. **Counter:** each time a code is generated, the authenticator advances to a new event value; HOTP **does not rely on a clock**.
3. **Dynamic truncation:** selects a slice from the HMAC output, forms a 31-bit non-negative integer, and takes the remainder to yield a fixed-length code.

HOTP is standardized in **RFC 4226**. This lesson belongs to the **One-Time Passwords** chapter of the general security module on multi-factor authentication (MFA), independent of any specific programming language, operating system, or vendor.

After this lesson, you will be able to accurately explain the HOTP computation, verify a public test vector by hand, describe how a service verifies codes and synchronizes counters, and assess HOTP's security limitations in real MFA systems.

## 1. What Problem Does HOTP Solve?

Suppose someone already knows an account's password, yet the service demands an additional code from a registered device. Having only the password does not provide enough proof to finish signing in under policy.

With HOTP, the authenticator and service pre-share a secret `K`. When the user requests a code, the device computes a value from `K` and counter `C`. The code is displayed for the user to enter; the service recomputes the code for its expected counter and compares.

```mermaid
sequenceDiagram
    participant U as User
    participant A as HOTP Authenticator
    participant V as Verification Service
    Note over A,V: Secret K and initial counter registered
    U->>A: Request code generation
    A->>A: HOTP(K, C); increment local counter
    A-->>U: d-digit code
    U->>V: Enter code in login flow
    V->>V: Compute HOTP for allowed counters
    alt Code valid and policy satisfied
        V->>V: Consume matching counter, persist state
        V-->>U: HOTP authentication step succeeds
    else Wrong code or policy violated
        V-->>U: Reject, enforce attempt limit
    end
```

Key distinctions:

- The user **does not send secret key `K`** during routine authentication.
- The code is derived from an **event/counter**, not the current time in seconds.
- The service must manage counter state so a used code **can no longer remain valid at that same counter position**.
- HOTP **does not automatically constitute MFA**: an HOTP code is one authentication proof; whether it serves as a second factor depends on enrollment, authenticator protection, and combination with another factor.

## 2. Algorithm Components and Notation

| Symbol | Meaning | Core Requirement |
| --- | --- | --- |
| `K` | Secret key shared between authenticator and service | Generated via cryptographic randomness, kept secret on both sides |
| `C` | Counter value for a code generation event | Non-negative integer encoded as **8 bytes**, most significant byte first (*big-endian*) |
| `HMAC-SHA-1` | Keyed message authentication function based on SHA-1 | Standard mechanism of HOTP in RFC 4226 |
| `HS` | Output of HMAC-SHA-1 | **20-byte** sequence |
| `DT` | Dynamic truncation operation | Produces a **31-bit** non-negative integer from 4 selected bytes |
| `Digit` | Output digit count | Commonly **6 or 8** |
| `HOTP` | Output code | Remainder formatted to exact `Digit` characters, **preserving leading zeros** |

General formula:

\[
\operatorname{HOTP}(K,C)=\operatorname{DT}(\operatorname{HMAC\!-\!SHA1}(K,C))\bmod 10^{\mathrm{Digit}}
\]

In this formula, `C` must be encoded as **8 unsigned bytes, big-endian** before feeding into HMAC. This is part of the protocol, not an arbitrary formatting choice.

For instance, counter `C = 1` must be encoded as:

```text
00 00 00 00 00 00 00 01
```

Never substitute the text string `"1"`, a single byte `01`, or little-endian order. Different encodings produce completely different HMACs even when the numeric counter value appears identical.

### A Shared Secret, Yet Not a Public Secret

The authenticator needs `K` to compute codes. The verifier also needs sufficient key material to recompute expected codes. Therefore, the system must protect **secret provisioning**, **storage on the authenticator**, and **storage on the service**.

RFC 4226 requires a sufficiently strong secret: **minimum 128 bits** and recommending **160 bits**. Secrets must come from a cryptographic random source, never derived from usernames, phone numbers, or guessable passwords.

## 3. Why Use HMAC Instead of a Plain Hash?

HMAC is a message authentication mechanism using a **secret key** alongside a hash function. For the same message `C`, two different keys yield distinct outputs with overwhelming probability.

Conceptually:

```text
Secret key K + counter C (8 bytes)
                 |
                 v
            HMAC-SHA-1
                 |
                 v
        Result string HS (20 bytes)
```

HMAC is **not** simply a custom concatenation hash `SHA1(K || C)` improvised by a designer. The HMAC algorithm has a dedicated nested key-mixing construction, independently defined and analyzed.

In standard HOTP:

- `K` stays secret and is pre-shared.
- `C` need not be secret; it is the input identifying the event position.
- HMAC turns the pair `(K, C)` into an output unpredictable without knowing the key.
- The verifier can reproduce the output because it holds the same `K` and counter `C`.

### Does SHA-1 Render HOTP Useless?

RFC 4226 specifies **HMAC-SHA-1**. Known collision weaknesses of **SHA-1 used as an unkeyed hash function** do not automatically mean an attacker can recover the secret key or predict HOTP values from HMAC-SHA-1.

Even so, choosing or keeping algorithms in a new system must account for cryptographic policy, organizational standards, and device compatibility. **Never arbitrarily swap SHA-1 for SHA-256** and call the result RFC 4226-compatible HOTP: if both sides disagree on the algorithm, codes will fail to match. Other OTP systems may define algorithm variants, requiring matching specifications and configurations.

## 4. How Does Dynamic Truncation Work?

HMAC-SHA-1 produces **160 bits (20 bytes)**, far longer than a 6-digit code a user can comfortably type. HOTP applies **dynamic truncation** to extract 4 bytes from that output, form a 31-bit integer, and convert it to decimal digits.

### 4.1. Selecting the Offset via the Low Nibble of the Last Byte

Let the HMAC output bytes be `HS[0]` through `HS[19]`.

First take:

```text
offset = HS[19] AND 0x0F
```

`0x0F` masks the **low 4 bits** of the final byte. Because `offset` ranges from `0` to `15`, the algorithm can safely read 4 consecutive bytes starting at `offset` within `HS[0]` through `HS[18]`.

The name **“dynamic truncation”** comes from **the starting offset being determined by the HMAC output itself**, rather than always taking the first 4 bytes or last 4 bytes.

### 4.2. Combining Four Bytes into a 31-Bit Integer

Select the four bytes:

```text
HS[offset], HS[offset+1], HS[offset+2], HS[offset+3]
```

Assemble them in big-endian order while masking off the most significant bit of the first byte to guarantee a non-negative 31-bit value:

```text
binary =
    ((HS[offset]   AND 0x7F) << 24)
  OR ((HS[offset+1] AND 0xFF) << 16)
  OR ((HS[offset+2] AND 0xFF) << 8)
  OR  (HS[offset+3] AND 0xFF)
```

Key details:

- `0x7F` preserves the low 7 bits of the first byte, clearing the highest sign bit.
- The next three bytes retain all 8 bits.
- Bit shifting and ORing combine them into an **integer from 0 to \(2^{31}-1\)**.
- This is a deterministic data step; **it does not guarantee codes never repeat** across two distinct counters.

### 4.3. Taking Modulo to Get the Exact Digit Count

For `Digit = 6`:

```text
otp_number = binary MOD 1000000
otp_text   = represent otp_number with exactly 6 digits
```

If `otp_number` is `4821`, the displayed code must be `004821`. Never convert the code into an integer and drop leading `0`s during transmission or comparison.

For 8 digits, take modulo `100000000` and left-pad with `0`s as needed.

**Note:** modulo reduction introduces a tiny probability bias because \(2^{31}\) is not divisible by \(10^{\mathrm{Digit}}\). Do not claim every output has strictly identical probability; when analyzing guessing risk, approximating by digit count and valid candidate count is sufficient.

## 5. Step-by-Step HOTP Calculation with Public Test Data

RFC 4226 provides a test vector using the key:

```text
K = ASCII("12345678901234567890")
C = 0
Digit = 6
```

**This is a published test key, never a secret permitted for real accounts.**

Counter `0` encodes into 8 bytes as:

```text
00 00 00 00 00 00 00 00
```

HMAC-SHA-1 output:

```text
HS = cc93cf18508d94934c64b65d8ba7667fb7cde4b0
```

Truncation steps:

1. The last byte is `b0` (hex); `b0 AND 0f = 0`, so `offset = 0`.
2. Take 4 bytes starting at index 0: `cc 93 cf 18`.
3. Clear the top bit of the first byte: `cc AND 7f = 4c`.
4. Resulting 31-bit value: `4c93cf18` (hex), which is **1,284,755,224** (decimal).
5. `1,284,755,224 MOD 1,000,000 = 755224`.
6. The 6-digit HOTP code is **`755224`**.

```mermaid
flowchart TD
    A["Public test K + C = 0"] --> B["HMAC-SHA-1: 20 bytes"]
    B --> C["Last byte b0: offset = 0"]
    C --> D["Select cc 93 cf 18"]
    D --> E["Clear high bit: 4c 93 cf 18"]
    E --> F["31-bit number: 1284755224"]
    F --> G["MOD 1000000"]
    G --> H["HOTP: 755224"]
```

This is a **test vector** for verifying calculation compatibility. It does not prove an implementation is secure in enrollment, key storage, attempt limiting, replay protection, or account recovery.

### Subsequent Test Codes

With the same public key and `Digit = 6`:

| Counter `C` | Expected HOTP |
| ---: | :--- |
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |
| 3 | `969429` |
| 4 | `338314` |
| 5 | `254676` |
| 6 | `287922` |
| 7 | `162583` |
| 8 | `399871` |
| 9 | `520489` |

These values are for verifying standard HOTP math in learning or testing environments. **Never use the test key in production systems.**

## 6. Conceptual Pseudocode of an HOTP Generator

To stay language-agnostic, the algorithm can be written as pseudocode:

```text
FUNCTION HOTP(K, C, digits):
    REQUIRE C is a non-negative integer within 64-bit counter range
    REQUIRE digits is the digit count agreed by both sides

    message = ENCODE_UNSIGNED_64_BIT_BIG_ENDIAN(C)
    HS = HMAC_SHA1(K, message)             # 20 bytes

    offset = HS[19] AND 0x0F
    binary =
        ((HS[offset]   AND 0x7F) << 24)
      OR ((HS[offset+1] AND 0xFF) << 16)
      OR ((HS[offset+2] AND 0xFF) <<  8)
      OR  (HS[offset+3] AND 0xFF)

    number = binary MOD (10 ^ digits)
    RETURN LEFT_PAD_WITH_ZERO(number, digits)
END
```

Mistakes that cause the two sides to compute different codes:

- Using the decimal text string of the counter instead of **8-byte big-endian**.
- Starting array indexing at 1 without adjusting offsets properly.
- Taking the **high** nibble instead of the **low** nibble of the last byte.
- Forgetting to mask the top bit of the first byte and mishandling signed integers.
- Assembling the 4 bytes in little-endian order.
- Using rounding instead of **modulo remainder**.
- Dropping leading `0`s from the code.
- Corrupting the key during provisioning import/decoding.
- Disagreeing on digit count or HMAC algorithm between the two sides.

For real products, use vetted cryptographic and HOTP components, test against official test vectors, and stick to supported configurations rather than hand-coding HMAC.

## 7. How Does the Counter Make Codes “One-Time”?

The HOTP authenticator holds a **local counter**. The verifier holds a **service-side counter** or next expected position.

For example, both start at `C = 20`:

1. Authenticator generates `HOTP(K,20)` and advances its local counter to `21`.
2. User submits the code for `20`.
3. Service accepts the code at counter `20` and persists `21` as the next expected counter.
4. If another request re-submits **the exact code for event `20`**, the service no longer accepts that position.
5. The next generation at counter `21` yields the following code.

**The “one-time” property is enforced by counter verification state**, not because a 6-digit string never recurs. With one million 6-digit strings, **two different counters can produce the exact same digit string**. The service must track consumed counter positions; it cannot just keep a list of OTP numbers and declare matching numbers permanently invalid.

### Codes Generated but Never Sent

Suppose a user clicks generate three times without submitting:

- The device advanced its counter by three steps.
- The service received no code, so its counter state **did not advance automatically**.
- The next submitted code sits several steps “ahead” of the service's expected position.

That is why a **bounded counter synchronization mechanism** is needed.

## 8. Verifying with a Look-Ahead Window

If the service checks only a single value `C_server`, generating a few unused codes would desynchronize the device and server.

A standard technique checks a finite window of upcoming counter values. Suppose:

```text
Service expected counter: C_server = 100
Look-ahead steps:         s = 3
Positions checked:        100, 101, 102, 103
```

The service computes HOTP for these positions looking for a match. If the submitted code matches `C = 102`, the service stores **next expected counter `103`**, not `101`.

```text
C_server = 100
  |
  +-- 100: no match
  +-- 101: no match
  +-- 102: MATCH
  +-- 103: not needed for update
              |
              v
new C_server = 103
```

### Verifier-Side Pseudocode

```text
FUNCTION VERIFY_HOTP(account, submitted_code):
    LOAD K, expected_counter, policy_for_account

    REQUIRE submitted_code matches format and digit count
    ENFORCE attempt limits, lockouts/delays, and risk policy

    FOR candidate IN expected_counter ... expected_counter + s:
        expected_code = HOTP(K, candidate, digits)
        IF SAFE_COMPARE(submitted_code, expected_code):
            ATOMICALLY:
                RECHECK account status and expected_counter
                CONSUME candidate, disallow reuse
                SET expected_counter = candidate + 1
            RETURN ACCEPT

    RECORD failure per policy without exposing K or counter position
    RETURN REJECT
END
```

This is a **logical model**, not production code handling all concurrency nuances. In real deployments, state updates must prevent two simultaneous requests from consuming the same code. If both observe the old counter and both succeed, replay protection fails.

**Why does a larger window raise risk?** If a service accepts `s+1` candidate codes at once, a random guess has more chances to hit than against a single code. With 6-digit codes and 11 checked positions, the chance of an accidental match on one attempt is roughly at most `11 / 1,000,000`, ignoring distribution and collision nuances.

Hence, choose the window based on real usage experience—**never enlarge it indefinitely just to avoid ever handling resynchronization**.

### Two Mandatory Safety Properties

**Replay protection:** after accepting a position, skipped or passed positions must no longer be usable in that context. Keeping the counter only in volatile RAM without durable persistence can make old codes valid again after a restart/rollback.

**Atomicity:** updating the counter and deciding consumption must be synchronized so two parallel login requests never both accept the same `C`.

## 9. Desynchronization and Counter Recovery

HOTP can fall out of sync when:

- The user presses the generate button multiple times without submitting.
- An app generates a new code when refreshing UI or retrying.
- Authenticator and service are restored from backups holding different states.
- A system stores state non-durably or replicates data inconsistently.
- Multiple copies of an authenticator share one `K` while incrementing independently.

### 9.1. Recovering from Small Drift

If within the permitted window, the service finds the match at a higher position and advances its counter past it. The user needs no special action.

### 9.2. Recovering from Large Drift

When exceeding the window, the service can require a dedicated **resynchronization** flow—such as two consecutive HOTP codes from the same authenticator—governed by verification policy and attempt limits.

Rationale: two consecutive codes provide stronger evidence that the user genuinely controls the authenticator advancing along the counter sequence. However:

- The service should not scan a massive counter range based on **a single 6-digit code**.
- The codes must be verified as **strictly consecutive in order**, not just any two numbers.
- The flow still needs attempt limits and anti-abuse controls.
- If the authenticator is gone, this is no longer a sync problem—it is **account/authenticator recovery**.
- Never wipe the server counter back to `0` with the **same key `K`** as a “quick fix”: doing so revives codes from old positions.

A clean administrative option when old state cannot be trusted is to **revoke the existing credential and issue a new key `K`**, after properly verifying the account owner.

## 10. Defenses Needed Beyond the Algorithm

Whether HOTP is strong or weak in practice depends on far more than HMAC.

| Risk | Control |
| --- | --- |
| Guessing 6-digit codes | **Attempt limits**, rate throttling, anomaly monitoring |
| Searching too many counter positions | Bound window `s` and separate resynchronization flow |
| Replaying accepted OTPs | Persist next counter; consume codes **atomically and durably** |
| Key `K` exposure | Strong random generation, secure storage/provisioning, revocation/rotation |
| Key leak via QR or provisioning URI | Protect screens, provisioning channels, logs, clipboard, backups |
| Two devices sharing `K`/counter | Give each authenticator its own secret and counter |
| Phishing OTP codes | Risk awareness, session monitoring; prefer phishing-resistant methods for sensitive needs |
| Session hijacking post-OTP | Protect sessions/tokens, detect and revoke compromised sessions |
| Unauthorized factor enrollment | Reauthentication, enrollment verification, alerts, and auditing |
| Data leak via logs | Never log `K`, active OTPs, or secret-bearing provisioning URIs |
| State reset from backup | Durable state sync, evaluate rollback replay, key re-issuance workflow |
| Helpdesk disabling MFA too easily | Recovery with proper owner verification, approval, and auditing |

### 10.1. Why Are Attempt Limits Essential?

A 6-digit code has roughly **one million possibilities**. If a service allows unlimited guesses, adversaries can exploit the small code space without knowing the HMAC key.

A risk assessment must consider **together**:

- Code length.
- Accepted counter window.
- Number of guesses permitted in a time interval.
- Ability to test across multiple accounts, sessions, or channels.
- System response after failures (throttling, temporary lock, alternate verification).
- Impact on legitimate users if attackers intentionally trigger lockouts.

Merely increasing codes to 8 digits without controlling retries is still not a complete security design.

### 10.2. When Comparing Codes, Protect Both Format and Timing

Treat OTPs as **fixed-length strings**, not arbitrary integers. The service must reject malformed strings and avoid unexpectedly accepting alternative representations.

In real implementations, constant-time comparison can avoid leaking character-by-character timing info; simultaneously never expose **the key, counter position, or which candidate matched** in error messages. Still, the primary defense against automated guessing remains **attempt limits and strict valid-state checks**.

## 11. Key `K` Lifecycle and Authenticator Enrollment

Computing codes properly cannot save a system if key provisioning is flawed from the start.

### 11.1. Initial Enrollment

A typical provisioning workflow:

1. System verifies the account is authorized to enroll an authenticator.
2. Generates a strong random `K` and sets the initial counter value.
3. Transmits provisioning info over a protected channel to the **right authenticator of the right account owner**.
4. User verifies enrollment using a test code per policy; system confirms matching `K` and counter state.
5. Activates the credential and logs an audit event without recording the plaintext key.
6. Provides usage instructions and backup procedures for lost authenticators.

Some ecosystems represent `K` in Base32 inside a URI or QR code so apps can import configuration. **Base32 is only representational encoding, not secret encryption**. Anyone reading provisioning data obtains enough information to produce the same HOTP sequence.

Therefore, never put QRs with real keys in documentation, support tickets, screenshots, logs, analytics tools, or uncontrolled backups.

### 11.2. Each Authenticator Should Have Separate State

If a user registers two devices, issue a **separate `K` and counter** per device instead of copying the same secret and hoping counters stay aligned.

Using the same `K` on multiple devices can lead to:

- Two devices showing identical codes at the same counter.
- Counters advancing differently, causing baffling verification errors.
- Inability to revoke one device independently without breaking the other.
- Difficulty identifying which credential was used during investigations.

Systems should maintain a per-account authenticator list capable of **revoking individual credentials** per policy.

### 11.3. When Must a Key Be Replaced?

When a device is lost or compromised, a provisioning key leaks, provisioning data is exposed, evidence shows a credential was cloned, or reliable counter state cannot be determined, evaluate **revocation and re-issuance**.

Changing the login password **does not rotate HOTP `K`**. Anyone holding `K` can keep generating valid future codes until that credential is revoked or replaced.

## 12. HOTP and TOTP: Same OTP Family, Different Moving Factors

| Criterion | HOTP | TOTP |
| --- | --- | --- |
| Moving parameter | Event counter `C` | Time-step counter derived from clock |
| When a new code is generated | On action or counter-increment event | Over time, typically each fixed interval |
| Requires synced clock? | No | Yes, must control time skew |
| Sync management needed | Counter between device and service | Time/time step between both sides |
| Characteristic risk | Repeated presses causing counter drift | Clock skew, codes expiring over time |
| Reuse prevention | Consume and advance counter on service | Policy rejecting reuse within already-consumed time step |
| Phishing | Codes can be phished/relayed | Codes can also be phished/relayed |

**TOTP (RFC 6238)** inherits HMAC-based OTP and truncation, yet feeds in a **time-step value** instead of an action-driven event counter. Never describe HOTP as “codes expiring after 30 seconds”: that is common TOTP behavior, **not an inherent HOTP rule**.

A generated, unused HOTP code can remain acceptable as long as the service still permits its counter position, depending on policy and state. Applications may enforce session or challenge timeouts, yet those are **layered controls**, not because HOTP carries an internal clock.

## 13. Does HOTP Resist Phishing?

**Never consider HOTP phishing-resistant in the sense of domain binding.** HOTP does not include the origin/service name in its standard calculation the way public-key methods can.

A fake site can prompt a user for a freshly generated HOTP code and attempt to **relay that still-valid code** to the real service. If the attacker completes verification before the user and the service lacks extra controls, unauthorized login can succeed.

Risks that persist even without breaking HMAC:

- Users tricked into reading and typing codes into fake sites.
- Malware reading codes on screen or hijacking the session flow.
- Recovery workflows letting weak channels delete HOTP.
- Attackers stealing sessions/tokens after the user passes HOTP.
- Strong authentication paired with **broken authorization**, exposing out-of-scope resources.

For admin accounts or high-risk transactions, consider **phishing-resistant cryptographic authentication like FIDO2/WebAuthn**, suited to policy and user support. HOTP retains value where event-based tokens or offline generation are required, provided its limits are understood.

## 14. Operational Scenarios and Incident Handling

### Scenario A — User Presses Token Too Many Times

**Symptom:** token displays a code properly, yet the service repeatedly rejects it.

**Possible cause:** authenticator counter moved past the service's validation window.

**Resolution:** confirm account and authenticator match, check attempt-limit policy, and use a protected resynchronization workflow if available. Never expand the window indefinitely or reset backward to an old counter with the same key.

### Scenario B — Already-Used Code Accepted Again

**Symptom:** two close requests both succeed for one counter position.

**Possible cause:** non-atomic state consumption, non-durable persistence, or multiple server replicas reading the same stale counter.

**Resolution:** inspect atomic state updates and durable persistence, audit acceptances, assess replay impact, and fix state synchronization. Never just hide the submit button in the UI.

### Scenario C — Codes Always Wrong Immediately After Enrollment

**Possible cause:** mismatched key `K`, secret encryption/decryption bug, mismatched initial counter, digit count, or algorithm mismatch.

**Resolution:** test against **public test vectors and non-sensitive metadata** first, then verify provisioning over a secure channel. Never ask users to send QR photos with real secrets into public support channels.

### Scenario D — User Loses Authenticator

This is an **account revocation and recovery** problem, not merely “resyncing the counter”. Verify the account owner commensurately, revoke the lost credential, issue a new authenticator, and review open sessions.

### Scenario E — HOTP Matches Yet Access Is Still Denied

A valid HOTP proof does not guarantee **all authentication and authorization rules** passed. The account may be locked, login session invalid, transaction requiring extra checks, or user lacking permissions. Diagnose **OTP verification**, **login policy**, and **authorization decisions** separately rather than lumping every failure into “wrong HOTP”.

## 15. Thought Exercises and Test Vector Practice

The exercises below use **public test data**, requiring no real OTP codes or secrets.

### Exercise 1 — Explain a Calculation

With test key `"12345678901234567890"`, counter `0`, and 6 digits, walk through 8-byte encoding, HMAC, offset, 31-bit truncation, and code `755224`. Explain why `offset` equals 0.

### Exercise 2 — Check Compatibility

Compare codes for `C=0` through `C=9` from Section 5. If a system outputs different codes, list the inspection order: counter encoding, key, HMAC, dynamic truncation, modulo, leading-zero formatting, and digit count.

### Exercise 3 — Synchronization Model

A service expects `C_server=50` and allows looking ahead 5 steps. The device generated two unsubmitted codes, then the user submits the code at counter `52`. State the checked window and the counter saved after acceptance. **Self-check:** checks 50 through 55; if matching 52, next counter is **53**.

### Exercise 4 — Replay Protection

Suppose two nearly simultaneous requests carry the same HOTP code at counter 200. Describe why accepting both is a bug and where state must be updated atomically.

### Exercise 5 — Assess Wide Windows

A service uses 6-digit codes and a 100-position window with no attempt limit. Explain why guessing probability rises, why HMAC alone cannot protect it, and which operational controls take priority.

### Exercise 6 — Separate Two Authenticators

A person has a hardware token and an HOTP phone app. Propose how to manage keys, counters, and per-device revocation so losing the phone does not require disabling the hardware token.

### Exercise 7 — Distinguish HOTP/TOTP

Classify “press button for new code”, “code changes automatically per time step”, “token desynced after repeated presses”, and “device clock drifted”. Explain the underlying mechanics rather than just naming products.

### Exercise 8 — Brief Threat Model

For a password + HOTP system, identify assets and attack points at: QR provisioning, entering codes on fake sites, automated guessing, device loss, helpdesk MFA resets, and session theft. Propose one primary control per point.

### Self-Assessment Questions

1. Which changing parameter distinguishes HOTP from TOTP?
2. Why is `C` encoded as 8 bytes big-endian rather than a decimal string?
3. How does HMAC differ from an arbitrary concatenated hash?
4. How many bytes does HMAC-SHA-1 return in RFC 4226?
5. Why does `offset` in dynamic truncation fall between 0 and 15?
6. What is the purpose of `AND 0x7F` on the first byte?
7. Why must leading `0`s be preserved in codes?
8. When accepting a code at counter 103, what is the next expected counter?
9. Can two different counters yield the same 6-digit string?
10. Why must checking and updating the counter be atomic?
11. What risk increases when widening the look-ahead window?
12. Why should a counter never be reset to 0 with the same key after prior use?
13. Can a leaked secret key be fixed merely by changing the account password?
14. Does HOTP inherently protect against phishing sites relaying codes?
15. Why does a valid HOTP code not automatically grant access to every resource?

## 16. HOTP Design and Review Checklist

- [ ] Key `K` is strongly randomly generated and protected on both authenticator and service.
- [ ] Each authenticator has its own `K` and counter for management, sync, and revocation.
- [ ] Message `C` is encoded as **8 bytes big-endian** with matching HMAC algorithm on both sides.
- [ ] Truncation uses the **low nibble of the last byte**, combines four bytes, clears the top bit, and applies modulo properly.
- [ ] Output codes are treated as **fixed-digit strings**, preserving leading zeros.
- [ ] RFC 4226 public test vectors are verified prior to integration.
- [ ] Service checks only counters in a **bounded window** with a separate resynchronization flow.
- [ ] Accepted codes cannot be reused at the same counter; state updates are **atomic and durable**.
- [ ] Attempt limits, guessing monitoring, and appropriate lockouts/delays are in place.
- [ ] Provisioning `K`, enrollment, device replacement, lost devices, and recovery are protected.
- [ ] Logs, support tools, and artifacts never expose `K`, active codes, or provisioning secrets.
- [ ] Sessions/tokens and authorization remain protected after the HOTP step succeeds.
- [ ] Users understand **HOTP can be phished** and have reliable incident reporting paths.

## 17. Takeaways

- **HOTP = HMAC over secret key and counter, followed by dynamic truncation and modulo** to yield a fixed-digit short code.
- **HMAC-SHA-1** in RFC 4226 yields 20 bytes; **dynamic truncation** derives an offset from the low 4 bits of the last byte and combines 4 bytes into a 31-bit non-negative integer.
- **The counter is security state.** Successful login must consume the matching counter and advance past it; state must persist reliably against reuse and concurrent requests.
- **Look-ahead** handles unsubmitted code generations yet must stay bounded because expanding valid candidates raises guessing odds.
- **No clock sync needed**, yet counter sync must be governed; severe drift requires protected resynchronization or authenticator re-issuance.
- **Keep `K` secret from provisioning through revocation**; secret-bearing QRs/URIs are sensitive credentials, not harmless help graphics.
- **HOTP does not inherently resist phishing or create MFA alone.** Security relies on combined factors, attempt limits, device governance, session protection, and authorization.
