# HOTP Resynchronization, Device Replacement, and Handling OTP Secret Exposure

A user presses the code-generation button on a hardware token many times without logging in. Next time, the service reports the HOTP code is wrong even though the token still works. Another person moves their authenticator app to a new phone, yet the two devices display different codes. More seriously, an OTP enrollment QR code ends up in a shared screenshot: now someone without the device can generate codes too.

These three situations look alike in the UI—“OTP not working”—yet require **three very different responses**:

- **HOTP counter drift:** re-verify usage authority and resynchronize the counter within a safe range.
- **Device replacement:** prefer enrolling a new authenticator with a new secret and revoking the old authenticator; do not treat copying secrets as a safe default handover.
- **OTP secret exposure:** treat that authenticator as compromised, **revoke the old secret, and issue a new secret**; merely resyncing counters does not resolve the incident.

This lesson belongs to the **One-Time Passwords** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to understand the nature of multi-factor authentication and related factors. The scope is general information security, **independent of any programming language, platform, or vendor**.

## Learning Objectives

After this lesson, you can:

1. Explain why HOTP uses a counter and how user-side and service-side counters fall out of sync.
2. Describe the *look-ahead window* and the resynchronization procedure using two consecutive HOTPs.
3. Identify indispensable controls: attempt limits, reuse prevention, atomic counter updates, and authorization checks before resync.
4. Distinguish app transfer, secret copying, re-enrollment with a new secret, and lost-device recovery.
5. Properly handle exposure of **one OTP code** versus exposure of the **root OTP secret**.
6. Build operational checklists, incident response scenarios, and post-change verification criteria.

## 1. How Does HOTP Work?

**HOTP — HMAC-based One-Time Password** is a one-time code mechanism relying on a **shared secret `K`** and an **event counter `C`**. The user's authenticator and verification system must hold the same secret while maintaining aligned counter states.

Per RFC 4226, the condensed representation is:

\[
\operatorname{HOTP}(K,C)=\operatorname{Truncate}(\operatorname{HMAC\!-\!SHA1}(K,C))\bmod 10^d
\]

Where:

| Symbol | Meaning |
| --- | --- |
| `K` | Secret provisioned at authenticator enrollment; **not a six-digit code** |
| `C` | Counter advancing on code generation or consumption, depending on side |
| `d` | Number of OTP digits, commonly 6 or 8 per compatible config |
| HMAC and Truncate | Cryptographic computation and truncation per HOTP specification |

HOTP **does not rely on a clock**. Whenever the token advances `C`, a new code is computed from the same `K` and new counter value. The server does not need to receive `K` on every login: it holds a secure secret record mapped to that authenticator.

```mermaid
flowchart LR
    subgraph A["User Authenticator"]
      K1["Secret K"] --> F1["HOTP(K, C_client)"]
      C1["Counter C_client"] --> F1
      F1 --> CODE["OTP Code"]
    end
    CODE --> V["Verification Service"]
    subgraph B["Service Side"]
      K2["Matching Secret K"] --> F2["Compute HOTPs in allowed window"]
      C2["Counter C_server"] --> F2
      F2 --> V
    end
    V --> RESULT{"Valid, unused, within attempt limit?"}
    RESULT -->|Yes| NEXT["Consume code and update C_server"]
    RESULT -->|No| NO["Reject and enforce attempt limits"]
```

**An HOTP code being single-use does not mean secret `K` is single-use.** `K` can generate a very long stream of distinct codes. If `K` leaks, someone else can generate future codes until the authenticator is revoked, regardless of whether an earlier code expired.

### Separating User Side and Service Side

Let:

- `C_client`: the value the token will use to generate its next code.
- `C_server`: the lowest counter value the service still permits checking for this token.

This is a convention used in this lesson for clarity; **specific devices and servers may define slightly different counter-increment timing**. The invariant to preserve is that the service must never re-accept an already-consumed code/event.

## 2. Why Do HOTP Counters Drift Apart?

HOTP advances on events, unlike TOTP: the device can move ahead of the server even while both hold the exact same secret `K`.

Common causes:

| Situation | Consequence |
| --- | --- |
| User clicks generate multiple times without submitting any code | `C_client` advances while `C_server` stays put |
| User generates code then closes page before verifying | Both counters diverge |
| Login session times out or network fails | Client may have advanced counter while server never consumed code |
| Restoring an old token state backup | Device may roll back to an already-used counter |
| Two apps copy the same HOTP secret and generate codes independently | Each copy increments separately, drifting and blurring attribution |
| Multiple verification servers persist counters inconsistently | Old codes may be re-accepted or new codes rejected |

**Not every rejected HOTP code is counter drift.** It could also be wrong account, wrong secret, locked account, mistaking TOTP for HOTP, already-consumed code, or a verification service outage.

### Small Drift Example

Suppose the service expects `C_server = 120`. The user generated five codes without submitting, so the next generation uses `C_client = 125`.

```text
Service expecting: 120
Token about to make: 125
Gap:               5 events
```

If the service checks only counter 120, code 125 is rejected. A **look-ahead window** checking several upcoming counters resolves this legitimate case.

## 3. Look-Ahead Window

Instead of computing only `HOTP(K, C_server)`, the service can check a finite range of consecutive next counters. For example, a 10-value window:

```text
C_server = 120
Evaluated values: 120, 121, 122, ..., 129
Received code:    HOTP(K, 125)
If valid:         new C_server = 126
```

Upon accepting code 125, the service must treat **all values up through 125 as bypassed**, never continuing to accept old codes in 120–125. This preserves single-use.

| Decision | Appropriate Behavior |
| --- | --- |
| Code matches an unconsumed value in window | Accept if all other checks pass; advance counter past matched value |
| Code belongs to an already-consumed value | Reject; block replay |
| Code matches nothing in window | Reject or route to a protected resynchronization workflow |
| Repeated wrong codes | Enforce attempt limits and detect abuse |
| Two requests submit same code | At most one request successfully consumes code against shared state |

### Is a Wider Window Always Better?

No. A larger window tolerates greater drift yet increases how many values are checked per request. For short codes, checking more candidates raises the odds of an accidental hit during a guess. Thus, **bound both window size and attempt counts**, rather than expanding indefinitely.

A simple estimate for a `d`-digit code and a window of `s` values, assuming random guesses and ignoring collision details, puts the hit probability per guess around:

\[
P_{\text{single guess}}\lesssim \frac{s}{10^d}
\]

This is an **estimate to understand trade-offs**, not overall system attack success probability: attempt limits, lockouts, protocol traits, information leakage, and other defenses all matter.

**Never pick a window size by guesswork.** Consider the specification, device behavior, attempt caps, code length, and account risk level.

## 4. Resynchronizing HOTP When Drift Exceeds the Normal Window

If a token advances very far, new codes can fall **outside the login verification window**. Expanding every login's window to search huge ranges is a poor solution because it widens the guessing surface.

Instead, RFC 4226 describes resynchronizing via **two consecutive HOTP codes**. The goal is gaining stronger proof that the authenticator is following the counter sequence while searching a larger range under strict controls.

### Principle-Level Workflow

1. User enters the service's **official resynchronization flow**, not a third-party form.
2. Service verifies the requester is authorized for this sensitive action; depending on risk, this may require an independent factor, fresh session, or recovery flow.
3. Authenticator generates **two consecutive codes** using the same secret `K` at adjacent counters `C` and `C+1`.
4. Service searches for two codes matching in sequence within a **bounded, configured, rate-limited resync range**.
5. If both match a consecutive pair, the secret/authenticator is unrevoked, and risk checks pass, the service **updates the next counter to `C+2`**.
6. Service logs the resync event, lets the user proceed per policy, and alerts on unusual activity.

```mermaid
flowchart TD
    A["HOTP misses normal window"] --> B["Open protected resync flow"]
    B --> C{"Authorization & attempt limit OK?"}
    C -->|No| X["Reject / controlled recovery"]
    C -->|Yes| D["Receive two consecutive HOTPs"]
    D --> E{"Pair C, C+1 matches in allowed range?"}
    E -->|No| F["Keep counter unchanged; handle error/limits"]
    E -->|Yes| G["Atomically update counter to C+2"]
    G --> H["Audit, complete resync"]
```

**Crucial condition:** the two codes must be **two consecutive codes from the same authenticator**, not an old photographed code paired with a code from an unknown device. Never use two codes alone to “prove” account ownership without controls governing who can initiate resync.

### Concrete Numeric Example

Suppose:

```text
Initial C_server:       200
Login window:           200..209
Token reached:          230
Two resync codes made:  HOTP(K,230) and HOTP(K,231)
After valid resync:     C_server = 232
```

The service **no longer accepts** codes for counters 230 or 231; both were consumed during resync. Never expose real OTP values or secret `K` in examples.

### Why Must the Resync Flow Be Restricted?

Searching further ahead is an elevated verification privilege. If anyone could submit unlimited code pairs against a huge range, resync becomes an **OTP brute-force vector**. Thus, require:

- Limiting resync attempts per account, authenticator, and suitable risk signals.
- Capping search range size; never auto-expanding indefinitely after failures.
- Access-controlled flow with error messages revealing minimal counter details.
- Never re-accepting consumed codes.
- Secure event logging, anomaly detection, and official support channels.
- If a safe match fails, **re-enroll the authenticator** instead of relaxing checks just to “find it eventually”.

## 5. Replay Prevention and Atomic Counter Updates

An easily overlooked design flaw: a service runs multiple server replicas or handles concurrent requests. Two requests can both read `C_server = 120`, both match 125, and both write `126`. Without concurrency control, **the same code can be accepted multiple times**.

The system needs to **verify and consume the code as one consistent operation**. This can use transactions, locks, or conditional updates on a versioned state depending on architecture. Logical rule:

```text
Prior state: C_server = S

1. Check code within allowed range starting at S.
2. Find match at counter M, where M >= S.
3. Confirm success ONLY IF able to concurrently write:
      C_server = M + 1
   while ensuring state was not consumed by another request.
4. On update conflict: re-evaluate against new state;
   never return success to both requests.
```

This description is a **security invariant**, not sample code for a specific language or database.

Points to maintain:

- Every verification session for a given authenticator must use **appropriately consistent counter state**.
- Once a code is accepted, older counters must never regain validity.
- Resync must likewise use atomic updates and never permit backward counter writes.
- Messages from the authenticator or app must never unilaterally overwrite `C_server`.

**“HOTP codes are single-use” cannot be assumed as an automatic property of six digits.** Single-use is enforced by service-side logic and state.

## 6. HOTP vs. TOTP: Do Not Apply the Wrong Sync Fix

TOTP also relies on HMAC and a shared secret, yet replaces the event counter with a **discrete time value** derived from a clock. Therefore, failures have different causes and remedies.

| Aspect | HOTP | TOTP |
| --- | --- | --- |
| Code-changing factor | Event-incremented counter | Time step |
| Common error | Device generates many codes, counter leads server | Clock skew, wrong time step, just-expired code |
| Flexible check | Look-ahead counter window | Finite time window around current time |
| Resync | Controlled two-consecutive-HOTP verification | Check clock and offset; do not increment counters like HOTP |
| Risk if `K` leaks | Others compute future codes by counter | Others compute codes by time |
| Action on `K` leak | Revoke and issue new `K` | Revoke and issue new `K` |

**Never instruct “adjust your phone's clock” for a pure HOTP token.** Conversely, do not ask users for two consecutive codes to resync counters if the system actually uses TOTP.

One app can support both algorithms. App name or six-digit formatting **is insufficient** to identify OTP type; verify the registered authenticator configuration.

## 7. Device Replacement: Migrate Secret or Enroll Anew?

With HOTP, each authenticator is identified by secret `K` and its counter state. Switching phones is not just changing display UI: the core question is **does the new device copy old `K` or receive a distinct `K_new`?**

### Two Models

| Approach | Behavior | Assessment |
| --- | --- | --- |
| **Copy/import old `K`** onto new device | Both old and new devices generate codes from the same HOTP sequence | Prone to counter drift and widens secret copies; does not disable old device |
| **Enroll new authenticator with `K_new`** | Service creates new record and revokes old record per policy | **Preferred** when supported; easy to attribute and revoke specific devices |

Seed copying may be an official feature in some apps, yet it **should not be treated as proof of secure ownership transfer**. Especially for HOTP, if two copies do not share counter state, they drift apart and make users think one device is “broken”.

### Controlled Device Replacement Workflow

1. **Initiate from trusted account:** require appropriate user reauthentication, not just an ancient session.
2. **Enroll new device:** generate a fresh secret with adequate randomness and protection, bound to the account and a unique authenticator ID.
3. **Deliver secret via protected channel:** keep QR/seed strings out of photos, public URLs, logs, or support tickets.
4. **Verify new device:** require a test code from the new device and confirm operation per configured mechanism.
5. **Revoke old device:** disable old secret/record and update related privileges or sessions per policy.
6. **Notify and audit:** record timestamp, account, change type, and status—**never store raw seeds or OTPs**.
7. **Confirm backup options:** ensure the user is not locked out if the new device malfunctions.

```mermaid
flowchart TD
    A["Device change request"] --> B["Reauthenticate & assess risk"]
    B --> C{"Authorized to alter factors?"}
    C -->|No| X["Reject or controlled recovery"]
    C -->|Yes| D["Generate K_new & new authenticator record"]
    D --> E["Transmit seed via secure channel"]
    E --> F{"Verify new device with OTP?"}
    F -->|No| G["Do not activate / cancel pending"]
    F -->|Yes| H["Activate new record, revoke old record"]
    H --> I["Notify, audit, and confirm login capability"]
```

During a brief transition, systems may set rules to avoid user lockouts. **Never prolong dual validity arbitrarily.** For sensitive accounts or suspected old-device compromise, prioritize immediate revocation and rely on pre-established backup factors.

### When the Old Device Is Gone

Lost, broken, or stolen devices **must never be handled by asking users to email their seed to support**. Recovery requires:

- Account ownership proof commensurate with risk.
- Registered backup methods (e.g., security keys, passkeys, or protected recovery codes) when available.
- Helpdesk controls, approval rights, and change alerts for high-value accounts.
- Revoking secrets/records on the missing device when no longer trusted.
- Inspecting existing sessions and unusual activity, not just OTP enrollment.

An overly weak recovery workflow lets attackers **bypass strong HOTP/TOTP factors** even when the cryptography itself is flawless.

## 8. Are OTP QR Codes and Provisioning Strings Sensitive?

**Yes.** During OTP enrollment, services typically show a QR code or manual key string containing data for the authenticator to obtain `K`. In many systems, the provisioning URI follows this conceptual format:

```text
otpauth://hotp/<issuer>:<account>?secret=<BASE32_SECRET>&issuer=<issuer>&counter=<C_INITIAL>
```

This is a **symbolic template**, not a real seed; angle brackets mark placeholders. Use exact encoding conventions and registered data in real implementations.

Note:

- `secret` holds the **long-term secret**, not a short-lived OTP.
- `counter` is initial state; **not a secret replacing `K`**.
- `issuer`/`account` helps apps label accounts; display names **do not prove** a seed came from a legitimate service.
- QR screenshots, exports, or backups can create **clones of the possession factor**.

Never send QR codes or seed strings over chat, email, internal docs, or tickets without approved protections. **Never scan a QR on a user's behalf or have support “test it” by importing the seed into another app.**

## 9. Single OTP Exposure vs. Generator Secret Exposure

This is the single most critical distinction in incident response.

| Exposed Asset | What the Holder Gains | Primary Response |
| --- | --- | --- |
| **One HOTP/TOTP code** | Might try spending the code while valid/unconsumed; constrained by replay checks, timing/counters, and relay | Block suspicious sessions/challenges, enforce anti-replay, review activity and phishing |
| **Shared secret `K` / seed** | Can generate endless new codes until revoked | **Revoke old authenticator, issue new secret**, scope full impact |
| **Enrollment QR holding `K`** | Equivalent to knowing the seed if scanned | Handle as `K` exposure, not just deleting the image |
| **Device holding seed stolen** | May expose or permit use of authenticator depending on device locks | Assess access/extraction likelihood; revoke if safety cannot be assured |
| **OTP app backup/export file** | May hold seeds for many accounts | Assess **all** affected accounts/seeds; rotate across scope |
| **Account password** | Defeats knowledge factor yet does not automatically yield OTP seed | Rotate password and check other MFA paths; do not mistake for seed leak |

**HOTP does not inherently resist phishing.** Short codes can be entered into fake sites and relayed immediately. Replay protection stops reuse of consumed codes, yet cannot reliably block the **first** unauthorized use of a valid code.

**Advancing the counter does not make `K` secret again.** Anyone knowing `K` can keep computing new codes if they know or probe the counter range. Thus **resync works only for state drift while the secret remains trustworthy**; once `K` leaks, revoke and reissue.

## 10. Incident Response When OTP Secret Exposure Is Suspected

Incidents can stem from shared QR screenshots, improperly encrypted backups, seed logging, lost devices, operator privilege abuse, or compromised third-party services.

### A. Scope the Incident

1. **Classify the asset:** one short-lived code, secret `K`, enrollment QR, export file, or the entire seed vault?
2. **Identify accounts/authenticators:** which accounts, environments, and services own the seed; might multiple seeds be impacted?
3. **Assess likelihood of misuse:** time of leak, who had access, unusual logins, device swaps, and recovery events.
4. **Preserve evidence:** record source, scope, timeline, access rights, and handlers; never copy seeds into investigation reports.

### B. Contain and Revoke

5. **Revoke suspected-compromised secrets/authenticator records** under emergency policy. If multiple seeds are involved, act across the scoped set.
6. **Inspect or revoke active sessions** if account takeover is indicated. Revoking a seed does not automatically kill previously issued cookies or session tokens.
7. **Check persistence paths:** unauthorized added authenticators, recovery emails, recovery codes, API keys, or privilege changes.
8. If leaked via logs, backups, photos, devices, or vendors, **stop ongoing exposure**; never rely on deleting copies to declare an old seed safe.

### C. Recover and Close

9. **Re-enroll with a securely generated `K_new`**; never reuse old secrets or merely reset counters to 0.
10. Require appropriate authorization proof before changing factors; never deliver a new seed to unverified channels.
11. Confirm the new authenticator works, old records fail, and suspicious sessions/devices are resolved.
12. Notify users or stakeholders per policy; remediate root causes in storage/logging/recovery.

```mermaid
flowchart TD
    A["Potential OTP/QR/seed leak detected"] --> B{"Single code only or K/seed exposed?"}
    B -->|Single code| C["Check code usage, sessions & phishing signs"]
    B -->|K or cannot rule out| D["Revoke old authenticator"]
    D --> E["Assess sessions, account, backups & leak source"]
    E --> F["Re-verify account ownership"]
    F --> G["Generate K_new and enroll new authenticator"]
    G --> H["Prove old record is rejected"]
    C --> I["Monitor, mitigate risk & notify appropriately"]
    H --> I
```

**If unsure whether a seed leaked**, decide based on risk and evidence rather than assuming an exposed QR “probably wasn't scanned”. For admin accounts or sensitive systems, early revocation is typically warranted.

## 11. Protecting HOTP/TOTP Secrets from Enrollment to Revocation

OTP secrets are **keys to an authentication factor**, not harmless configuration strings.

| Stage | Required Controls |
| --- | --- |
| **Secret generation** | Cryptographically strong randomness, unique seed per authenticator record; never derive from predictable info |
| **Provisioning** | Protected channel, only authorized registrant views seed/QR; bound display time and scope |
| **Service storage** | Protect seeds for verification: encrypt/protect keys, least-privilege access, access audits, system isolation |
| **Device storage** | Prefer secure storage/apps, device lock, control backups and app permissions |
| **Sync/backup** | Know whether seeds copy, where they live, and recovery controls; never treat “convenient sync” as zero trade-off |
| **In use** | Protect sessions, attempt limits, anti-replay; never write codes/seeds to logs |
| **Change/revocation** | Reauthenticate, issue fresh seed, revoke old seed, notify, and check active sessions |

### Why Plain Password-Style Hashing of Seeds Often Fails

An HOTP server typically must **compute HMAC from `K` itself** across candidate counters. A standard one-way hash of `K` cannot substitute for `K` in the HOTP formula. Thus you must design **usable secret protection**, such as encryption at rest, separated access privileges, and infrastructure-guarded encryption keys.

That does not mean operations staff should ever read seeds. Restrict permissions and block plaintext display; where possible, isolate cryptographic verification inside a dedicated component to narrow exposure.

### Cloud-Synced Authenticators

Some apps back up or sync OTP entries. Users gain easier device switches, yet you must evaluate:

- Which secrets sync and how are they encrypted?
- Can the sync account be recovered more weakly than the accounts it protects?
- Can old copies be signed out or revoked?
- For **HOTP**, do copies share counter state or increment independently?
- Does a single sync-account breach compromise many seeds at once?

Neither assume OTP backup services always copy readable `K`, nor assume an “encrypted backup” badge eliminates all threat models. Inspect the specific product's security architecture and policies.

## 12. MFA, Factor Independence, and Alternatives

HOTP/TOTP usually serves as **proof of possession or control of a registered authenticator**, pairing with a password into two factors in common designs. Distinguish carefully:

- **Having OTP does not mean phishing-resistant.** Valid codes can be relayed while live.
- **Two apps holding the same seed do not form two independent factors.** They are two clones of one secret.
- **Lost seeds cannot be recovered by knowing the counter.** The counter is not the root secret.
- **Adding a new OTP device does not prove the legitimate owner did it.** Enrollment and recovery security determine whether attackers can bind their own authenticators.

Where services support it and risk is high, **phishing-resistant authenticators** like FIDO2/WebAuthn security keys or properly user-verified passkeys are preferred over OTP, especially for privileged accounts. Even they require sound lifecycle, session, and recovery governance.

### Fallback When Resync Fails

Never weaken policy by:

- Allowing unlimited OTP tries.
- Turning off MFA just because an app errors.
- Sending seeds over email/chat so support can “verify for you”.
- Letting users pick arbitrary new counters without proving ownership.
- Letting accounts recover via easily searchable security questions.

Instead, rely on **registered backup methods**, protected recovery codes, or controlled recovery flows, then issue a new authenticator with a fresh seed.

## 13. HOTP Triage Runbook

When receiving an “OTP code isn't working” ticket, triage before taking action.

| Symptom | Diagnostic Question | Handling |
| --- | --- | --- |
| Working HOTP token pressed repeatedly | Has `C_client` exceeded normal window? | Protected resync flow, two consecutive codes, attempt limits |
| User just switched to a new phone | Was the same seed copied? Are counters consistent? | Prefer re-enrolling new seed and revoking old device |
| Codes rotate steadily by time | Is this TOTP rather than HOTP? Is clock skewed? | Check time sync and TOTP policy |
| Previous OTP was just submitted and accepted | Was the code consumed / replayed? | Reject reuse; ask for next code if needed |
| QR image or seed string in ticket or logs | Was the long-term secret exposed? | Treat as seed exposure: revoke and reissue |
| Device lost or app compromised | Can the current seed still be trusted? | Assess risk, revoke, recover, and check sessions |
| Many users failing simultaneously | Counter storage, replication, or verifier outage? | Investigate system incident; avoid mass arbitrary seed resets |
| Repeated resync attempts failing | Wrong account/seed or guessing attack? | Stop widening window; route to controlled recovery/re-enroll |

### Information Support May Collect

Ask for **authenticator type**, timestamp of failure, whether devices changed, supported app used, account identifier (on a verified channel), and secret-free error messages.

**Never ask users to read OTPs over the phone or send enrollment QRs, seeds, recovery codes, or backup images.** If two codes are needed for resync, enter them strictly through the **official protected flow**, never via general support chat.

## 14. Practice Scenarios

### Scenario 1 — Minor Drift and Look-Ahead

Server expects `C_server=50`, window `50..57`. Token generates a code at `C=55`; none of these codes were used before.

**Question:** if all other checks pass and the code matches, what should the server's new counter become?

**Suggested answer:** `56`, so codes from 50–55 are no longer accepted. Consumption must be consistent under concurrent requests.

### Scenario 2 — Excessive Drift

Service checks `100..109`, yet token reached `C=145`. Support suggests raising the normal window to 10,000 for every account.

**Suggested answer:** No. Large windows widen the guessing surface. Use a dedicated, authorized resync flow with consecutive pairs and bounded range/attempts; if unmatchable safely, re-enroll.

### Scenario 3 — Two Resync Codes

Resync matches the first code at `C=145` and second at `C=146` under `K`.

**Question:** what should the service's next expected counter be?

**Suggested answer:** `147`; both resync codes are consumed and cannot be reused to log in.

### Scenario 4 — Two Devices Sharing One Seed

A user exports HOTP from old phone to new phone and keeps generating codes on both. Phone A reaches counter 80 while phone B is at 72.

**Suggested answer:** Two copies drift in state and break single-use predictability. Enroll the new device with its own seed and revoke the old record per policy rather than sharing `K` across two devices.

### Scenario 5 — One OTP Code Seen

A user accidentally exposes one unsubmitted HOTP code. No evidence suggests the seed leaked.

**Suggested answer:** That code could be exploited before consumption. Check sessions, watch for phishing, and ensure single-use acceptance; do not assume `K` leaked solely from one seen code.

### Scenario 6 — Enrollment QR Posted Publicly

An employee screenshots an OTP enrollment QR and posts it on a forum.

**Suggested answer:** The QR likely holds `K`, so treat it as a long-term secret leak: revoke old seed, enroll fresh seed, audit sessions and leak source. Deleting the post later does not make the old seed safe.

### Scenario 7 — Bumping Counter After Seed Leak

Operations learns a seed may have been copied, so they increment `C_server` by 1,000 to “invalidate old codes”.

**Suggested answer:** Ineffective. Anyone holding `K` can keep computing the HOTP sequence, especially if they know or probe the counter range. Revoke and issue `K_new`.

### Scenario 8 — Race Condition

Two requests carrying the same HOTP hit two servers. Both read pre-consumption state and return success.

**Suggested answer:** Violates single-use. Design atomic verification and counter update over consistent shared state.

### Scenario 9 — Lost Phone

A user loses their phone yet still has a registered backup security key. Support wants to disable MFA so they can log in fast.

**Suggested answer:** No need to disable MFA. Reauthenticate using the secure backup factor, revoke the lost authenticator, enroll a new one, and log alerts/audits.

### Scenario 10 — Confusing HOTP with TOTP

An app generates codes changing periodically even without button presses. Support plans to ask for two button presses to resync counters.

**Suggested answer:** Confirm whether it is TOTP. If so, check clocks and time policies instead of blindly applying HOTP counter resync.

## 15. Technical and Operational Checklist

| Item | Verification Question |
| --- | --- |
| **OTP Type** | Is the authenticator HOTP or TOTP; right account and config? |
| **Seed** | Is `K` strongly random, unique per record, and still trustworthy? |
| **Counter** | Is `C_server` maintained accurately, monotonically, and updated atomically? |
| **Look-Ahead** | Is the window finite and suited to code length, attempt limits, and risk? |
| **Resync** | Does it verify authority, require two consecutive codes, bound range, and audit? |
| **Replay Protection** | Are consumed codes rejected on a second try, even across multiple servers? |
| **New Device** | Are fresh seeds and revoking old records prioritized? |
| **Lost Device** | Are secure fallbacks/recovery and session reviews in place? |
| **Secret Exposure** | Does response distinguish single-OTP exposure from seed/QR/export exposure? |
| **Revocation** | Are old seeds genuinely rejected, not just hidden in UI? |
| **Storage** | Are seeds guarded from logs, tickets, uncontrolled backups, and broad access? |
| **Phishing Defense** | Are OTP limits recognized with phishing-resistant authenticators for high-risk accounts? |
| **Audit** | Are enrollment, resync, and revocation logged without recording OTPs/seeds? |
| **Testing** | Have minor/major drift, replay, races, device swaps, and seed leaks been tested in authorized labs? |

## 16. Takeaways

1. **HOTP uses `K` and counter `C`**, independent of clocks; generating codes outside login flows causes counter drift.
2. **Look-ahead windows have finite bounds.** After consuming a code, the server advances past it and rejects older codes.
3. **Resynchronization uses two consecutive HOTPs** inside an access-controlled, rate-limited, bounded-range flow; never expand standard windows infinitely.
4. **Replay protection relies on server-side state** and atomic updates, especially across concurrent requests or multi-server deployments.
5. **Safe device replacement prefers a new seed, new record, and revoking the old seed.** Copying one HOTP seed across devices invites drift and widens risk.
6. **Losing one OTP differs from losing `K`.** Seed or QR exposure is a long-term breach; resyncing, bumping counters, or deleting images does not replace revocation and re-issuance.
7. **Protecting enrollment and recovery matters just as much as checking OTPs.** Never let weak support paths bypass MFA.
8. **OTP does not inherently stop phishing.** For high-risk accounts, evaluate appropriately phishing-resistant authenticators.

### References

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): HOTP algorithm, counters, look-ahead windows, resynchronization, and attempt limits.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): time-based algorithm and differences from HOTP.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator protection, OTP, attempt limits, and assurance-aligned recovery.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA design, factor changes, and recovery.
- [Google Authenticator Key URI Format](https://github.com/google/google-authenticator/wiki/Key-Uri-Format): common OTP provisioning URI format including `hotp`, `secret`, `counter`, and compatibility.

Counter values in this lesson illustrate principles only and are **not mandatory default settings**. In real deployments, verify against specifications, devices, security policies, and system operations.
