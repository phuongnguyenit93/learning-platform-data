# Secure OTP Secret Provisioning and QR Code Distribution

When enabling multi-factor authentication with a one-time password app, users typically scan a **QR code** and immediately see a six-digit number changing continuously on their phone. That simple experience conceals a critical security step: the system must generate a **shared secret**, provision the right secret to the right account, protect it while displaying it via QR, and activate it only after verifying that the user's app received a valid secret.

**The OTP code is not the provisioning secret.** A six-digit code is usually usable only for a short time interval or counter step. In contrast, **the secret inside the QR can generate many future OTP codes** until it is revoked or replaced. If someone captures the QR during enrollment, they can generate codes in parallel on their own device.

This lesson belongs to the **One-Time Passwords** chapter of general **multi-factor authentication (MFA)** security. It focuses on principles, workflows, and security controls, **independent of any programming language, framework, or authenticator app provider**.

> **Core principle:** Generate secrets with a cryptographic random source; transmit them to the user only inside a protected enrollment session; verify the first code before activating; protect secrets on the server throughout their lifecycle; never treat a QR as a harmless image.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **OTP**, **shared secret**, **QR provisioning**, and **MFA factor activation state**.
- Explain how HOTP/TOTP uses a shared secret and a counter or time to generate codes.
- Identify requirements for **randomness source, length, and uniqueness** when generating OTP secrets.
- Read common fields in an `otpauth://` URI and recognize risks when encoding the URI into a QR.
- Design a **pending → code verification → active** workflow bound to the account and session.
- Identify secret leakage paths via third-party QR generators, URLs, logs, caches, screenshots, and customer support.
- Explain why a verifier must prevent **code guessing, code reuse, clock skew issues, and concurrent race conditions**.
- Choose how to store, revoke, and replace secrets when a device is changed or lost.
- Verify an MFA enrollment flow using safe test cases and operational checklists.

## 2. Three Entities Often Confused

| Entity | Nature | Lifetime | Security Requirement |
| --- | --- | --- | --- |
| **OTP provisioning secret** | Random key shared between authenticator and verifier | Can persist long-term until rotated/revoked | Keep confidential like an authentication key |
| **OTP code** | Short value computed from key and counter/time | Single use or finite time window | Attempt limits, expiration, and replay protection |
| **Enrollment QR code** | Encoding of key provisioning data, typically containing an `otpauth://` URI | Should only be shown during a short enrollment session | Protect like the **provisioning secret the QR carries** |

A QR code may hold non-sensitive data in other contexts. However, **a QR used to add a TOTP/HOTP account typically holds the authentication secret in a form readable by any scanner app**. Looking like a black-and-white image provides zero encryption or access control.

### Two Participating Sides

- **Authenticator:** app or device holding the secret and computing OTPs.
- **Verifier:** service verifying OTPs using a corresponding copy of the secret and time/counter state.

The two sides do not need to transmit the secret to each other on every login, but they must **share the secret securely during enrollment**.

## 3. How Do HOTP and TOTP Use the Secret?

Both rely on HMAC computation with a secret key. They differ in the *moving factor*:

| Characteristic | HOTP | TOTP |
| --- | --- | --- |
| Reference standard | RFC 4226 | RFC 6238, built on HOTP |
| Moving factor | **Counter** | **Time step** |
| New code appears | When the counter changes | When entering a new time step |
| Verifier state | Must track accepted counters | Tracks time/window and accepted code instances |
| Prominent operational risk | Counter drift between device and server | Clock skew between device and server |
| Characteristic URI parameter | `counter` | `period` |

**HOTP/TOTP does not require the authenticator to stay connected to the network to compute codes.** This is an advantage when SMS is unreliable. However, offline code generation **does not make codes phishing-resistant**: a user can still type the code into a fake site and an attacker can use it immediately on the real site.

### Enrollment Flow Model

```mermaid
sequenceDiagram
    participant U as User
    participant V as Authentication Service
    participant A as Authenticator
    U->>V: Request to add OTP app
    V->>V: Check permissions + generate secret
    V-->>U: Display QR in protected session
    U->>A: Scan QR with trusted app
    A-->>U: Display first OTP code
    U->>V: Enter verification code
    V->>V: Verify OTP, expiration, replay
    V-->>U: Activate factor and notify
```

**Point to remember:** The service must not mark a factor as active **merely because the QR was displayed**. An image appearing on screen does not prove the user succeeded in enrolling an authenticator.

## 4. Generating Secrets with a Cryptographic Random Generator

OTP secrets must be **unpredictable** even if an attacker knows how the system provisions accounts and when a user enables MFA.

### Minimum Design Requirements

1. Use a **CSPRNG** (*cryptographically secure pseudorandom number generator*) provided by a trusted platform, backed by system-managed entropy.
2. Generate a fresh key for **each independent factor enrollment**. Never share one seed across multiple people or devices if the service supports individual management.
3. Use a length suited to the standard/algorithm. For HOTP, RFC 4226 requires a secret key of **at least 128 bits** and recommends **160 bits**. TOTP should use a random key whose length fits the HMAC algorithm and compatibility on both sides.
4. Never use system time, username, phone number, account ID, sequential counters, or simple hashes of those values **as the secret source**.
5. Never generate with ordinary PRNGs meant for statistics/games.
6. Never reuse an old seed when replacing a lost or suspected-compromised factor.

**Size example:** a random **20-byte = 160-bit** seed is a common choice with HMAC-SHA1. In unpadded Base32 encoding, 20 bytes correspond to **32 Base32 characters**. That number describes size, **not an instruction to make up a 32-character string by hand**.

### Why Does a Six-Digit Code Not Prove a Strong Seed?

A six-digit OTP has around one million possible values, so the verifier needs anti-guessing protections. Yet **the OTP code search space** is different from **HMAC key unpredictability**. A low-entropy seed can be guessed or reconstructed from auxiliary data, even though the displayed OTP has six digits and rotates every 30 seconds.

**The most important control is initial key generation quality**, not making the QR bigger or lengthening the account label.

## 5. Base32 Encoding Is Not Security Encryption

Authenticator apps commonly accept secrets in **Base32** to convert binary bytes into a string suitable for manual typing.

- **Random bytes:** original secret generated by the CSPRNG.
- **Base32:** a representational encoding, **directly decodable**, hiding nothing.
- **QR:** a carrier encoding the URI containing the Base32 string, also **not encrypting** the data.
- **Encryption at rest:** a separate control protecting the seed on the server, not Base32.

Hence, just because a seed “isn't readable prose” does not mean it is safe to put in logs, send via email, or share in support tickets.

### Parameters That Must Match

| Parameter | Common Example | What Must Agree |
| --- | --- | --- |
| `algorithm` | `SHA1` | HMAC algorithm supported by both sides |
| `digits` | `6` | Code digit count; both sides must match |
| `period` | `30` | Seconds per TOTP step |
| `counter` | `0` at HOTP init | Initial counter value and increment/sync behavior |
| `issuer` | Service name | Identifies service, prevents mixing up accounts |
| Account label | Login name or display ID | Helps users pick the right OTP entry |

**HMAC-SHA1 in TOTP does not mean using SHA-1 for password hashing or digital signatures.** It is an HMAC algorithm configured per protocol; when choosing SHA-256/SHA-512, ensure both server and authenticator are compatible. Never arbitrarily change algorithm or `digits/period` after issuing a seed without a migration workflow.

## 6. What Does an `otpauth://` URI Actually Contain?

Many OTP apps understand provisioning URIs in the common **Key URI Format**. Conceptual form for TOTP:

```text
otpauth://totp/ISSUER:ACCOUNT?secret=BASE32_SECRET&issuer=ISSUER&algorithm=SHA1&digits=6&period=30
```

For HOTP:

```text
otpauth://hotp/ISSUER:ACCOUNT?secret=BASE32_SECRET&issuer=ISSUER&algorithm=SHA1&digits=6&counter=0
```

These two lines are **illustrative syntax**, not immediately usable URLs. `BASE32_SECRET` is a placeholder to be replaced by a securely generated key; label components must be properly URI-encoded.

Example with a **percent-encoded label**:

```text
otpauth://totp/Example%20Org:alice%40example.test?secret=BASE32_SECRET&issuer=Example%20Org&algorithm=SHA1&digits=6&period=30
```

Fields:

| Field | Meaning | Notes |
| --- | --- | --- |
| `totp` or `hotp` | OTP type | Do not confuse the two algorithms |
| `Example%20Org:alice%40example.test` | Issuer prefix and account label | Encode special characters properly |
| `secret` | **Authentication secret** in Base32 | Never store in logs or public URLs |
| `issuer` | Issuer name | Should match the issuer prefix |
| `algorithm` | HMAC algorithm | Some apps do not support all options |
| `digits` | OTP digit count | Must match the verifier |
| `period` | TOTP time step | Not applicable to HOTP |
| `counter` | Initial HOTP counter | Not applicable to TOTP |

Authenticator apps can have minor differences in how they interpret display names, algorithms, and non-default parameters. Before broad deployment, test on **organization-approved** apps, and **the server must enforce its own policy** rather than trusting client-modified parameters.

**An `otpauth://` URI is not an HTTPS endpoint for browsers to visit.** It is **content encoded into a QR or passed to an OTP app**. However, a remote QR generation service might require sending the full URI over HTTP; doing so sends the secret to a third party. That is a leakage path to avoid.

## 7. Generating and Displaying QRs Without Exposing Secrets

A QR code is a **seed carrier**. Consequently, the lifecycle of the image, URI payload, and display screen must be controlled.

### Proper Practices

1. Generate the secret inside the **service component authorized to issue factors**.
2. Store a **pending verification** record and return provisioning data only to an **authenticated session authorized to enroll**.
3. Generate the QR image **within the service's controlled trust boundary or trusted app**; never send URIs containing seeds to public QR generator websites.
4. Transmit content over properly configured **HTTPS/TLS**; never display QRs over plain HTTP.
5. Keep URIs/QRs **out of browser URLs, query strings, analytics, tracking, error reports, and proxy logs**.
6. Set appropriate cache policies, such as `Cache-Control: no-store`, for sensitive enrollment steps; evaluate client caches, CDNs, and proxies as well.
7. Restrict third-party scripts/assets on the enrollment screen; control XSS, CSRF, and authorization.
8. Minimize the lifetime of the **QR screen and enrollment session**; do not keep the image as a permanent record or email attachment.
9. Once the user scans and verifies the code, close the provisioning step and do not re-display the secret absent an explicitly designed flow.
10. If **manual key entry** is needed for accessibility or devices unable to scan, show it within the same protected area and with the same warnings as the QR.

### Trust Boundaries

```mermaid
flowchart LR
    S["Service generates secret"] --> P["Pending record<br/>access-controlled + encrypted"]
    S --> Q["QR rendered inside trust boundary"]
    Q --> U["User screen"]
    U --> A["Authenticator app"]
    A --> O["OTP for verification"]
    O --> S
    X["External QR service"] -. "DO NOT send URI containing secret" .-> Q
```

**There is no way to make a QR “safe” merely by adding a logo, changing colors, or blurring the image.** The secret can still be recovered if the QR is scanned/decoded by software.

### Places Where Seeds Can Accidentally Appear

- Query strings of image-generation APIs or third-party URLs.
- Access logs of reverse proxies, CDNs, APM systems, or analytics.
- Screenshots, screen sharing, and recorded support sessions.
- Browser history, browser extensions, clipboard, printouts, or downloads folders.
- Tickets, internal chats, support emails, or documentation containing real seeds as examples.
- Backups, database dumps, debug logs, and test artifacts.

**If a real enrollment QR image becomes public, treat that seed as potentially compromised.** The safe action is revoking/requiring re-enrollment with a new seed per procedure, rather than merely hiding the image after the incident.

## 8. Binding Enrollment to the Right Account and Session

A QR displayed on the right page does not guarantee the key is bound securely. Adversaries can exploit a **hijacked session**, **CSRF**, authorization flaws, or account-swap bugs to enroll a factor for someone else.

### Prerequisites Before Generating a QR

- The user is authenticated strongly enough per **factor enrollment policy**.
- If adding a factor to an account that already has MFA, require **step-up** via a still-trusted mechanism when appropriate.
- Requests are protected against CSRF and verified by server-side authorization checks.
- Enrollment binds to the **true account ID**, not solely client-supplied name/email fields.
- The enrollment session has a **dedicated purpose, expiration, and unique ID**, unusable for another account.
- Limit how many times enrollment can be started to prevent spamming/creating many unused seeds.

**Never send QRs via email just because “the email is verified”.** Email can be forwarded, remain open on another machine, or be compromised. MFA enrollment is far more sensitive than routine notifications.

### Suggested State Machine

```text
NONE
  |
  | valid enrollment request + generate new seed
  v
PENDING
  |
  | test OTP succeeds
  v
ACTIVE
  |
  | user/admin revokes per policy
  v
REVOKED

PENDING -- expired / canceled / too many failures --> EXPIRED
```

**PENDING is not ACTIVE.** A pending seed must not be accepted as a regular login factor. If enrollment is canceled/expired, the pending seed must be invalidated and cleaned up per policy. A **pending** timeout can be short; that **does not automatically make a scanned secret inside an app disappear**. Hence, expired pending seeds must never be reactivated or reused as new seeds.

## 9. Verifying the First Code Before Activation

After scanning the QR, the user enters an **OTP generated by their authenticator**. This confirms the device holds the matching secret and parameters agreed upon with the verifier.

### Verifier-Side Steps

1. Look up the **PENDING** record by account and enrollment session; check status, expiration, and authorization.
2. Retrieve the HOTP/TOTP type, algorithm, digits, and period/counter stored server-side.
3. Compute/check the code against the **pending** secret, never using seed data sent back by the client.
4. Apply attempt limits and a reasonable acceptance window.
5. If wrong, return an error that reveals no internal seed/config; keep pending or handle lockout/expiration per policy.
6. If correct, **atomically activate** the record bound to the right account while recording the accepted code/time step to prevent replay.
7. Generate an audit event and notify that a new factor was enrolled on the account.

### Replay Prevention

For TOTP, a code can look identical for about 30 seconds. Yet **“the code hasn't changed on screen” does not mean unlimited reuse is allowed**. Once an OTP has been used to complete enrollment, the system should not accept the exact same OTP within the same window to open a second session if policy requires single use.

In multi-node systems, marking **used time steps/counters** must be synchronized and updated atomically. If two requests with the same code hit two nodes concurrently, at most one valid request should succeed under replay-prevention policy.

### Do Not Enable MFA Too Early

If the system activates the seed immediately upon issuing the QR, a user might close the page before scanning and get locked out of their account. Conversely, allowing authentication without verifying the first code can leave active factors not controlled by the expected user. **Verifying before activating** serves both security and usability.

## 10. TOTP: Time Windows and Clock Skew

TOTP typically uses a **30-second step** and six-digit codes, though implementations must follow actual configuration.

- Device and server clocks may drift; the verifier may accept a **bounded skew window**.
- Widening the window too far increases how many codes are valid at once, expanding the guessing surface.
- Codes still require attempt limits, replay protection, and binding to the right account/secret.
- If a user frequently sees invalid codes, inspect time and parameters rather than continually widening the validation window.
- Short code lifetimes **do not make the secret QR short-lived**: the seed still produces new codes in future intervals.

**Example:** with a 30-second step, a verifier might consider a window of the current step plus a small number of adjacent steps depending on risk. This is a policy decision requiring rate limiting alongside it; there is no “wider is always better” window.

Logs can record **non-sensitive failure reasons** or clock-skew signals; never log the full seed or user-entered OTP codes.

## 11. HOTP: Counter Initialization and Synchronization

HOTP computes codes from a **counter** rather than a clock. At provisioning, server and authenticator must agree on the initial value.

- HOTP URIs typically contain `counter`, such as `counter=0` for a new record.
- Whenever the authenticator generates an HOTP code, its counter may increment; the server needs a finite **look-ahead** window policy to tolerate drift.
- After accepting a code, the server must **advance the counter** properly and block reuse of old codes.
- Do not allow unbounded checks across huge counter ranges or looking backward at consumed counters.

**Real-world error:** the user clicks generate HOTP multiple times before entering the first code; the server remains on the initial counter, so verification fails if the window is too narrow. The fix is a secure resync mechanism, not removing attempt limits.

**Unlike TOTP:** counter increments and state persistence must be atomic across multi-node systems to prevent re-acceptance or counter rollback.

## 12. Server-Side Storage of OTP Secrets

The verifier needs **access to the raw key or the ability to perform HMAC using that key** to verify OTPs. Therefore, you cannot simply replace a seed with a **one-way hash** like password storage and still compute standard TOTP/HOTP.

Necessary controls:

| Control | Purpose |
| --- | --- |
| **Encrypt seeds at rest** | Reduce impact if stored data is accessed without authorization |
| **Separate encryption key management** | Never store the seed-protecting key next to the data such that anyone reading the DB can decrypt |
| **Least-privilege access** | Only the verifier service/component is permitted to retrieve or compute HMAC |
| **Manage keys via KMS/HSM where suitable** | Separate duties, audit key usage, and restrict key export |
| **Never log seeds** | Prevent leakage via monitoring, backups, APM, and support tools |
| **Protect backups** | Prevent old copies containing seeds from becoming an easy access path |
| **Track versions/status** | Distinguish pending, active, revoked, and replacement timestamps |
| **Audit sensitive actions** | Track who added, replaced, or revoked authenticators |

**An HSM does not automatically make every system secure.** One must verify HMAC/secret-handling support, key usage permissions, application isolation, and actual operational workflows.

### Metadata to Store, Without Raw Log Data

An enrollment record may need:

- Account ID and unique authenticator ID.
- OTP type and parameters `algorithm/digits/period` or `counter`.
- Reference to the **protected seed**.
- Status `pending/active/revoked/expired`.
- Creation, verification/activation, and revocation timestamps.
- Most recent accepted time step/counter for replay protection.
- Failed attempt count or rate-limit state per policy.

**Never store user-submitted OTP codes in audit logs**, absent a carefully reviewed security reason; routine operations need only success/failure events and minimal metadata.

## 13. Anti-Guessing and Replay Protection Are Part of Provisioning

Even when the secret is strong, a six-digit OTP has a small value space and must be protected at the **verifier**.

| Risk | Control |
| --- | --- |
| Repeated OTP guessing | Rate-limit attempts per account and context, with suitable progressive delays |
| Concurrent duplicate requests | Atomic state checks and updates |
| Reusing an already accepted TOTP | Record accepted TOTP step and reject replay |
| Reusing an old HOTP | Monotonically advance counter, check synchronization |
| Account enumeration via errors | Avoid overly revealing responses, monitor enumeration |
| Brute force locking out users | Balance rate limits with availability and recovery |
| Phishing stealing OTPs | Prefer phishing-resistant methods for high-risk accounts |

**Do not fix errors by accepting codes across a huge time range or removing rate limits.** Frequent user failures may stem from clock drift, issuer config, OTP type, incompatible algorithms, or picking the wrong account in the authenticator.

## 14. Multi-Device Accounts and Shared Secrets

A user may want to register OTP on two phones. There are two distinct models:

**Model 1 — Scanning the same QR on multiple devices.** Both devices hold the **same seed**, so they produce identical codes. The server typically cannot tell which device generated a code; if one device is lost, **the shared seed must be revoked**, forcing re-enrollment on the remaining device.

**Model 2 — Each device has its own seed and ID.** When the system supports multiple authenticators, users can enroll each device via a controlled workflow. A lost device can be **revoked individually** without forcing removal of other factors.

**Do not automatically treat an OTP app's sync feature as an independent authenticator.** Some apps back up/sync seeds via a vendor account; the risk of sync-account compromise must be included in the threat model.

### When Replacing a Device

1. Authenticate the user strongly enough per policy.
2. Generate a **new seed** for the new authenticator instead of re-exposing the old seed.
3. Let the user scan the QR in a protected session and verify the first code.
4. Confirm the new factor works before revoking the old factor if this is a legitimate swap.
5. When the old device is lost or suspected compromised, revoke immediately prioritizing safety; never keep the old seed just for convenience.
6. Notify of the change and allow reviewing active devices/factors.

Never pass QR seeds over email, chat, or tickets just to help a user “switch phones fast”.

## 15. Recovery Codes Are Not OTP Seeds

A system may provide **recovery codes** so users retain access if they lose their OTP app. They differ from seeds used to generate TOTP/HOTP:

| Criterion | TOTP/HOTP Seed | Recovery Code |
| --- | --- | --- |
| Purpose | Generate streams of OTPs by time/counter | Restore access in exceptional situations |
| Usage count | Long-lived until revoked | Usually each code accepted only once |
| Server-side storage | Needs protected key to verify HMAC | Can use suitable hashing and anti-guessing if designed as single-use tokens |
| Issuance timing | When enrolling authenticator | Per policy after enabling MFA |
| Risk | Leaked seed lets attackers generate continuous OTPs | Leaked recovery codes can bypass MFA |

Users should store recovery codes **in a protected place separate from the primary device**, and the system must control retry limits, regeneration, revocation, and alerts when recovery is used.

**Do not turn recovery channels into an uncontrolled MFA bypass.** If a caller only needs a few public facts for support to remove a factor, all the secret-generation and QR controls above can be bypassed.

## 16. Common Pitfalls and Remediations

| Situation | Symptom | Remediation |
| --- | --- | --- |
| Secret generated from timestamp/username | Seeds follow patterns or are reproducible | Switch to CSPRNG, audit and rotate issued seeds |
| QR sent to public image-generation API | URI containing `secret` appears in provider URLs/logs | Stop using third party, check data exposure, revoke affected seeds |
| QR lacks transport encryption | Served over HTTP or logged by proxy | Enforce TLS and control logs/caches |
| QR activated immediately upon display | User prompted for OTP before scanning | Use PENDING state and verify first code |
| User repeatedly sees invalid code | Clock skew, wrong account, wrong algorithm/period | Check parameters and clock; never widen window arbitrarily |
| HOTP counter drift | New code fails despite matching seed | Sync within finite window, update counter atomically |
| One TOTP accepted multiple times | Missing replay-protection state | Record accepted step and reject reuse |
| QR/seed placed in support ticket | Secret shared out-of-band | Treat as credential leak; revoke and issue new seed |
| Same seed on two phones | Cannot revoke lost phone individually | Use separate seed per authenticator if supported |
| Losing phone loses account | No backup | Design recovery/backup factor enrollment up front |
| MFA enabled yet legacy API skips OTP | Inconsistent enforcement | Audit all flows and close bypass paths |
| OTP app sync compromised | Seed exists on another device | Assess sync account, revoke and rotate as needed |

## 17. End-to-End Secure Enrollment Walkthrough

Assume a user is inside a trusted app and wants to enable TOTP for the first time:

**Preparation phase:**

1. User goes to account security settings and requests adding an OTP app.
2. Service verifies session and requires reauthentication if risk or policy demands it.
3. Service generates a **160-bit seed from CSPRNG** and creates a **PENDING** record bound to the exact account/enrollment ID.
4. Service selects supported TOTP parameters; encodes the seed into Base32 solely for building the URI.

**Distribution phase:**

5. Build the `otpauth://totp/...` URI with accurate issuer and account label.
6. Render the QR **inside the trust boundary**, serve over HTTPS, and prevent cache/logs/analytics from leaking content.
7. Display a notice: “Scan only with an authenticator app you trust; do not photograph or share this QR.”
8. User scans the QR. If unable to scan, allow manual seed entry within the same protected session.

**Verification phase:**

9. Authenticator displays a fresh OTP; user enters the code on the **real service page**.
10. Verifier checks against the PENDING seed, enforcing window, attempt limits, and replay protection.
11. If valid, atomically transition status to **ACTIVE**; if invalid, do not activate.
12. Close the enrollment session, revoke ability to re-view the URI, and log an audit event.

**Completion phase:**

13. Notify the user that MFA was enabled; if available, prompt setting up a backup device or recovery codes.
14. Enforce OTP per policy on subsequent logins.
15. Verify factor replacement and recovery paths are no weaker than overall MFA policy.

**What makes this flow safer than a bare QR screen?** Each stage verifies identity, limits scope, and enforces state; seeds are never trusted prior to verification, and users receive clear recovery paths.

## 18. Security Testing in Authorized Environments

The cases below use **test accounts and test devices**. Never attempt to scan/capture someone else's seed or exploit unauthorized systems.

| Test Case | Expected Result |
| --- | --- |
| Same seed issued to two new accounts | **Never happens**; each enrollment gets a fresh seed |
| Unauthenticated user requests QR | Blocked or redirected to policy-compliant authentication |
| User A's session requests account B's seed | Rejected by server-side authorization checks |
| QR unscanned/unverified | Factor remains **PENDING**, unusable for login |
| Valid first code entered | Activates exact authenticator, audit logged |
| Consecutive invalid codes entered | Attempt limits and proper error controls enforced |
| TOTP period/algorithm mismatch | Not “fixed” by opening an unbounded window |
| Concurrent submission of same OTP | No duplicate acceptance violating policy |
| URI/QR touches analytics or external QR service | **Disallowed**; inspect network/logs and architecture |
| Enrollment content unintentionally cached | Cache policy / sensitive context controlled |
| Expired PENDING record's QR | Cannot reactivate stale seed |
| Revoke authenticator after lost device | OTPs from old seed are no longer accepted |
| Revoke yet old sessions stay active | Must verify **separate session revocation policy**; do not assume complete |
| Recovery channel can bypass MFA | Must be protected by commensurate verification and auditing |

### Evaluating Beyond “Valid Code Works”

A verifier might accept valid OTPs while the system remains insecure if seeds appear in logs or enrollment lacks authorization checks. Test results should cover **inputs, before/after state, non-sensitive logs, and data flows**, not just “login succeeded”.

## 19. Self-Check Exercises

**1. Why shouldn't TOTP QRs be emailed to users for safekeeping?**

Because the QR holds the seed capable of generating many future codes; anyone reading the email or its backups can import the seed into another authenticator. Email is not a default secure vault for shared secrets.

**2. A system generates OTPs every 30 seconds accurately, but the seed is concatenated from username and account creation date. What is the main flaw?**

The key is **predictable** and lacks sufficient entropy. A 30-second rotation does not compensate for insecure key generation. Seeds must be generated freshly with a CSPRNG.

**3. Why require the user to enter the first code after displaying the QR?**

To verify the authenticator received the right seed and prevent activating a factor the user never finished setting up. The verifier moves PENDING to ACTIVE only upon successful verification.

**4. If a user scans the same QR into two phones and loses one, can you block just that lost phone?**

Usually **you cannot distinguish the two phones by OTP** if they share the same seed. To revoke individually, you need two authenticators with independent seeds/IDs or another system-supported device mechanism.

**5. Why not store just a hash of the TOTP seed like storing a password hash?**

The verifier needs the seed as an HMAC key to compute expected codes, so a plain one-way hash cannot supply verification material. Seeds must be stored **protected**, or HMAC must run inside an appropriate security component.

**6. A QR just appeared in a public screenshot. Is deleting the image enough?**

No. The seed may already have been copied; treat it as an incident and **revoke/re-enroll with a new seed** if exposure is possible.

**7. A user changes phones without old OTP access; can the helpdesk remove MFA right after asking their date of birth?**

No. Recovery and factor replacement require commensurate identity verification, privilege limits, and auditing; public information like date of birth gives insufficient assurance.

## 20. Deployment and Operations Checklist

- [ ] Seeds are generated with a **CSPRNG**, have sufficient entropy, and are unique per enrollment.
- [ ] Agreed on `totp`/`hotp` type, `algorithm`, `digits`, `period`, or `counter`.
- [ ] Base32 string is treated strictly as **encoding**, not mistaken for security encryption.
- [ ] `otpauth://` URI has clear issuer/account label, proper percent-encoding, and compatibility with supported authenticators.
- [ ] No public QR services or third-party tracking scripts ever receive the seed.
- [ ] QR/seed is displayed only over protected connections inside an authorized enrollment session.
- [ ] Secrets are excluded from browser URLs, HTTP query strings, logs, analytics, tickets, emails, or unintended caches.
- [ ] CSRF/XSS protections, server-side authorization, and reauthentication/step-up are enforced where appropriate.
- [ ] New seeds start in **PENDING** state with expiration and account/enrollment binding.
- [ ] Activated **only after verifying the first OTP**.
- [ ] Verifier enforces attempt limits, appropriate validation window, and **atomic replay protection**.
- [ ] HOTP has safe counter sync; TOTP handles clock skew within bounds.
- [ ] Seeds are protected at rest, backups are controlled, and access follows least privilege.
- [ ] Auditing exists for adding, verifying, replacing, and revoking authenticators without logging seeds/OTPs.
- [ ] Multi-device registration uses separate secrets when individual device revocation is needed.
- [ ] Lost-device/recovery workflows do not downgrade MFA assurance.
- [ ] On QR/seed exposure, a **revocation and re-issuance** process is ready.
- [ ] Post-revocation, existing sessions/tokens and alternative login paths are evaluated per policy.
- [ ] Tested on authorized systems and authenticators prior to broad rollout.

## Takeaways

- **OTP enrollment QRs hold long-term secrets**, not just a single six-digit one-time code.
- **CSPRNG + strong seed + uniqueness** form the bedrock of HOTP/TOTP.
- **Base32 and QR are representational encodings, not cryptographic encryption.**
- **Secure enrollment is a stateful transaction:** authenticate registrant → issue PENDING seed → protected QR → verify OTP → ACTIVE.
- **Secure login also requires a verifier with brute-force/replay protection**, counter/clock drift handling, and separate session management.
- **Exposed seeds must be revoked**, never “patched” by refreshing QR styling or rotating code colors.
- **Recovery and device migration** are part of the MFA lifecycle and need protection equal to login itself.

### References

- [IETF RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): seed requirements, algorithm, and counter management.
- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP, keys, time steps, and verifiers.
- [IETF RFC 4648 – Base Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base32 and data representation encodings.
- [Google Authenticator – Key URI Format](https://github.com/google/google-authenticator/wiki/Key-Uri-Format): `otpauth://` syntax commonly supported by authenticator apps.
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator protection, verification, lifecycle, and OTP limits.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): enrollment, replacement, recovery, and MFA weaknesses.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login controls, attempt limits, and reauthentication.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session protection and post-authentication token handling.

**Note:** URI, QR code, and workflow examples in this lesson are strictly educational. In real deployments, verify against current standard versions, authenticator apps, assurance levels, and organizational data protection policies.
