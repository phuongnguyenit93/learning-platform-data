# Recovery When Losing a Factor

A user enables multi-factor authentication (*MFA*) with a password and a TOTP authenticator app. Later they lose their phone and no longer have TOTP codes to finish signing in. If the server allows **disabling MFA** simply upon entering the right password, an attacker who knows the password can use that very "recovery" path to take over the account. Conversely, if the server locks out every backup path completely, legitimate users may permanently lose access. **Recovery when losing a factor** balances those two risks through an evidence-backed, privilege-bounded, auditable recovery workflow.

This lesson belongs to the **MFA and passwords** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing/verifying passwords against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning work factors, upgrading hashes, and protecting login flows. This lesson centers on **losing authentication factors, using backup factors or recovery codes, replacing authenticators, protecting password verifiers and login sessions, and preventing recovery paths from becoming MFA bypasses**.

## 1. Understanding "Factor" and "Authenticator" Accurately

Three authentication factor categories are typically described as follows:

| Factor Category | Meaning | Examples | Risk If Lost |
| --- | --- | --- | --- |
| **Knowledge — something known** | Information the user knows | Password, PIN | Can be leaked, guessed, reused, or phished |
| **Possession — something owned** | A device or object the user controls | Security key, device holding passkey key, TOTP app | Device lost/damaged; key copies may exist depending on technology |
| **Inherence — biometric trait** | A characteristic belonging to the user | Fingerprint or face used to unlock an authenticator | Hard to replace if biometric data is compromised |

A **factor** is a category of evidence; an **authenticator** is the specific mechanism used to prove control. A passkey typically uses a cryptographic key stored in an authenticator and may require a local PIN/biometric on the device. Using a fingerprint to unlock a device **does not mean** the website receives and stores the fingerprint.

More importantly, not every pair of secrets constitutes two independent factors. **Password + a security question** is still typically two pieces of "knowledge" information. A recovery code is a pre-issued *lookup secret*; how it is used and the assurance level of the recovery flow must be evaluated by policy — **never assume that having a recovery code achieves the same AAL as a hardware security key**.

### Three Concepts Easy to Confuse

| Concept | Question It Answers |
| --- | --- |
| **Authentication** | Does the person signing in control the authenticator already bound to the account? |
| **Authenticator recovery/replacement** | Is there sufficient authority to replace a lost factor, invalidate the old factor, and bind a new one? |
| **Identity proofing** | Does the evidence support the claim of who this person is, and is that identity bound to the account? |

Someone holding an ID matching a display name is **not automatically** the owner of a pseudonymous account; someone receiving an email is **not necessarily** the subject who originally registered the MFA factor. Recovery evidence must genuinely link to the **specific account**, not merely resemble a public attribute.

## 2. Classifying Factor-Loss Scenarios Before Selecting a Flow

Several states sound similar yet carry vastly different risk levels:

| Scenario | Remaining Evidence | Appropriate Recovery Path |
| --- | --- | --- |
| Lost TOTP phone, still has a registered **security key** | An independent authenticator remains usable | Verify with the key, then replace/re-enroll new TOTP |
| Lost one security key, still has a passkey on another device | Another linked authenticator exists | Authenticate at sufficient level, revoke lost key, enroll backup key |
| Lost TOTP, still has an unused **recovery code** | Pre-issued recovery secret | Use bounded recovery workflow, consuming the code once |
| Forgot password, still has MFA | Password gone; another factor remains | Password reset flow with verified authority, never assuming TOTP alone always suffices |
| Knows password, **lost all MFA** | Has first factor, lacks regular second factor | Risk-based recovery; never auto-disable MFA just because password matches |
| Lost password, MFA, email, and recovery codes | No standard login evidence remains | Escalation/identity proofing if pre-bound; may be unrecoverable |
| Authenticator suspected **stolen**, not merely misplaced | Factor may be controlled by an adversary | Prioritize revocation, session protection, and auditing unauthorized activity |
| **Passkey-only** account | No password credential | Recover via passkey-appropriate methods; never create a password to "simplify" |

**Decision point:** a broken factor differs from a factor controlled by an attacker. If only a device was lost while a backup authenticator remains, factor replacement can proceed faster. If account compromise signals exist, inspect active sessions, recovery channels, and recent changes before allowing new factors to be bound.

## 3. Threat Model: Attackers Will Pick the Weakest Recovery Path

An account with passwords stored via well-configured Argon2id and protected by passkeys can still be compromised if support lets someone "remove MFA" using an ID photo or easily discovered personal details. Recovery must be treated as part **of the authentication surface itself**, not an exception outside security requirements.

| Attack Method | Exploitation Path | Defense |
| --- | --- | --- |
| **Leaked password** | Request MFA removal using valid password | Require independent evidence or sufficiently strong recovery workflow |
| **Helpdesk social engineering** | Fabricate an urgent story impersonating the owner | Standardized verification scripts, risk-based approvals, no arbitrary overrides |
| **SIM swap** | Hijack phone number to receive SMS recovery | Do not treat SMS as a strong default recovery factor; monitor number changes |
| **Email takeover** | Compromise mailbox to grab reset links | Separate password reset from MFA reset; watch recently changed channels |
| **KBA / security questions** | Use date of birth, address, or school from public/leaked data | Never use KBA as sole evidence to remove MFA |
| **Phishing recovery codes** | Trick user into entering backup codes | Accept codes only in official flow; rate-limit and notify |
| **Hijacking active session** | Change email/MFA via stolen cookie | Reauthentication/step-up for sensitive actions |
| **Token replay / race** | Two concurrent requests submit one backup code | Consume code and swap factor inside an atomic transaction |
| **Insider** | Staff member arbitrarily resets or attaches new factor | Least privilege, auditing, dual-control approval when needed |
| **Denial of service** | Intentionally trigger lockouts or spam recovery emails | Multi-layer rate limits, generic responses, no permanent lockouts from anonymous requests |

A proper workflow must specify: **who may request recovery**, **what evidence is accepted**, **what temporary privileges are granted**, **when old factors are revoked**, and **what happens when ownership cannot be proven**.

## 4. Preparing Recovery Right When Enabling MFA

The best time to prepare for losing a factor is **before the device is lost**. During MFA enrollment, after the user proves possession of the new factor, prompt them to:

1. **Enroll at least one backup authenticator** if the product supports it: a second security key, a passkey on an independent device, or a method matching the threat model.
2. **Issue a set of random recovery codes**, displayed once in a controlled view, instructing users to save them in a password manager or secure offline location separate from the sole device.
3. **Confirm the user understands usage**, replacement/expiration policies, remaining code count, and that each code is single-use.
4. **Avoid emailing/SMSing recovery codes by default** if doing so creates easily stolen copies; never write codes to analytics or logs.
5. **Verify users can actually sign in with the backup factor**, without assuming saving a passkey syncs it to every device.
6. **Require step-up to view/regenerate recovery codes**, since a stolen session must not mint extra recovery secrets silently.

### Why Avoid Keeping Backup Factors in the Same Place as the Primary Factor?

If a phone holds both the TOTP app and a synced photo screenshot of all recovery codes in its gallery, losing or compromising that phone compromises both. If a password manager and synced passkeys share the same cloud account, that cloud account's recovery becomes a link in your threat model.

**Backups have value when they reduce single points of failure.** No option guarantees total independence; evaluate correlated loss, sync behavior, phishing, and device-ecosystem access.

## 5. Safe Recovery Flow When a Backup Factor Still Exists

For an account that has an eligible backup factor enrolled:

```mermaid
flowchart TD
    A[User reports lost authenticator] --> B[Rate-limit source, check account and risk events]
    B --> C{Linked backup factor still available?}
    C -->|Yes| D[Perform authentication/step-up with backup factor]
    C -->|No| E[Route to escalated recovery case]
    D --> F{Meets policy for factor replacement?}
    F -->|No| E
    F -->|Yes| G[Issue restricted grant: replace_authenticator]
    G --> H[Initialize new factor, verify possession of new factor]
    H --> I[Transaction: bind new factor, revoke lost factor, consume grant]
    I --> J[Revoke risky sessions, update auth epoch, audit]
    J --> K[Notify trusted channels and recommend a new backup factor]
```

A **restricted grant** authorizes only factor recovery for that purpose, for a short time, bound to the account/event. It is **not a session with full application privileges**. Having the frontend navigate to an "MFA recovery" screen is insufficient; the backend and every sensitive API must enforce the corresponding scope and conditions.

For an account with password + TOTP, if the password is still known and the user supplies a **pre-issued recovery code**, that can be a valid backup flow per policy; however, evaluate whether the combined evidence satisfies the account's assurance requirements. Never assume two user-known strings carry the same assurance as a phishing-resistant authenticator.

## 6. What Is a Recovery Code and Which Properties Must It Have?

A **recovery code** is a pre-issued backup secret provided to the user before an incident. It is usually formatted as a string users can store and re-enter. Its strength lies in **randomness with sufficient entropy, binding to the account, single-use enforcement, and leak protection** — not in looking complex.

| Property | Recommended Design | Why |
| --- | --- | --- |
| **CSPRNG-generated** | `secrets` or equivalent cryptographic random API | Unpredictable from timestamps, emails, or IDs |
| **Sufficient entropy** | Illustrative example: **192 bits** from 24 random bytes | Prevents guessing even if stored records leak |
| **Account- and purpose-bound** | Valid only for replacing MFA on one account | Prevents email-verification codes from working for MFA |
| **Single-use** | Each code consumed via checked transaction | Prevents replay and concurrent-request race |
| **Never stored in plaintext** | Store digest/HMAC with key kept separate from DB where appropriate | Limits impact if code table is copied |
| **No general privileges** | Only mints a recovery/re-enrollment grant | Prevents turning a code into an all-access token |
| **Rate limiting & anti-enumeration** | Limit by source, account/challenge, and globally | Mitigates online brute force and abuse |
| **Lifecycle management** | Re-issue requires step-up, revokes old set, notifies user | Avoids leaving lost codes active forever |

An example set consists of 8 long random codes, each usable once. **The count of 8 and 192-bit entropy are illustrative choices**, not universal mandates for every system or AAL. Production thresholds depend on applicable standards, UX, threat model, and safe storage feasibility.

### How Does This Differ from Password Hashing?

Human-chosen passwords typically have **low entropy and are vulnerable to dictionary guessing**, so verifiers must use Argon2id, scrypt, bcrypt, or PBKDF2-HMAC with salts and appropriate cost. CSPRNG-generated recovery codes can possess very high entropy; for such codes, storing a **server-keyed HMAC-SHA-256** or suitable digest is generally more practical than running a memory-hard KDF.

That does **not** justify storing passwords with a single round of SHA-256. Conversely, for a six-digit OTP, the space is only one million values; stored HMACs **do not stop online guessing**, making attempt limits, TTLs, and rate limiting essential.

## 7. Practical Python: Issuing and Verifying High-Entropy Recovery Codes

The example below uses the Python standard library to generate random codes, compute HMACs, and coordinate a verified factor replacement. `repo` and `factor_service` are **illustrative interfaces**: the critical security properties live inside the transaction and genuine factor verification.

```python
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass


# 24 CSPRNG bytes = 192 bits; token_urlsafe yields a 32-char ASCII string.
CODE_RANDOM_BYTES = 24
CODE_COUNT = 8  # Illustrative LAB policy only.
CODE_PATTERN = re.compile(r"[A-Za-z0-9_-]{32}\Z")


def make_code_digest(account_id: str, code: str, hmac_key: bytes) -> bytes:
    # Domain separation and account binding for MFA recovery.
    message = (
        b"mfa-recovery-v1\x00"
        + account_id.encode("utf-8")
        + b"\x00"
        + code.encode("ascii")
    )
    return hmac.new(hmac_key, message, hashlib.sha256).digest()


@dataclass(frozen=True)
class IssuedCodes:
    # Display once over an authenticated UI channel; DO NOT log this object.
    plaintext_codes: tuple[str, ...]


def issue_codes(account_id: str, *, repo, hmac_key: bytes) -> IssuedCodes:
    # Caller must already have performed appropriate reauthentication/step-up.
    codes = tuple(
        secrets.token_urlsafe(CODE_RANDOM_BYTES)
        for _ in range(CODE_COUNT)
    )
    digests = tuple(
        make_code_digest(account_id, code, hmac_key) for code in codes
    )
    # Repo transaction: replace old set with new digests,
    # increment recovery_code_set_version, audit and outbox.
    # Never write plaintext codes or send codes into queues/emails/logs.
    repo.atomic_replace_code_digests(account_id, digests)
    return IssuedCodes(plaintext_codes=codes)


def complete_factor_recovery(
    account_id: str,
    submitted_code: str,
    pending_factor_id: str,
    *,
    repo,
    factor_service,
    limiter,
    hmac_key: bytes,
) -> bool:
    # account_id must come from trusted recovery case/account resolution;
    # users must not choose whose factor to replace.
    if not limiter.allow_recovery_attempt(account_id):
        return False
    if not isinstance(submitted_code, str):
        return False
    if CODE_PATTERN.fullmatch(submitted_code) is None:
        return False

    # New factor must be registered as pending and prove possession
    # via that authenticator type's own challenge.
    if not factor_service.pending_factor_proof_is_valid(
        account_id, pending_factor_id
    ):
        return False

    digest = make_code_digest(account_id, submitted_code, hmac_key)
    # Critical: server-side transaction must re-verify:
    # - digest belongs to account, is unused, and valid per policy;
    # - pending factor has valid proof, unused/unexpired, right account;
    # - recovery case, auth epoch, and factor replacement limits still hold;
    # - consume code and activate new factor in the SAME transaction;
    # - revoke lost factor, bump auth epoch, write audit/outbox.
    # Never allow one code to be used twice under concurrent requests.
    return repo.atomic_consume_code_and_activate_pending_factor(
        account_id=account_id,
        code_digest=digest,
        pending_factor_id=pending_factor_id,
    )
```

**Checks required before turning this into production code:**

- `hmac_key` must come from a secret manager with key rotation/versioning; **never store it in the same DB** holding the digests. A DB dump must not include every secret needed to forge verifiers.
- `issue_codes()` must only run after sufficient proof/step-up **to reissue recovery codes**; this interface does not enforce that check itself.
- `secrets.token_urlsafe(24)` emits 32 unpadded Base64URL characters from 24 random bytes. If you change byte length, update pattern validation so newly issued codes are not accidentally rejected.
- `make_code_digest` includes **domain separation** and account ID to prevent confusing recovery codes with other tokens. In production, account IDs must have canonical encoding that cannot collide on delimiters.
- `pending_factor_proof_is_valid` is only an early pre-check to save work; **the repo must re-verify that pending proof is still valid at commit time**. Never accept an arbitrary client-asserted `pending_factor_id` as proven.
- `atomic_consume_code_and_activate_pending_factor` is an unspecified interface; marking a code used and activating the factor in two separate transactions **is unacceptable**.
- Never return "this code is valid but belongs to another account"; external errors must stay generic, using internal reason codes for operations.
- If codes are phished or stolen, high entropy cannot stop someone holding **the real code** from using it; protect the flow, send alerts, and add risk-based checks.

## 8. SQL: Preventing Replay with Atomic Transactions

A code is not genuinely "single-use" if the server checks `used=false` first and updates only after attaching the factor. Two parallel requests can both observe it unused and both succeed.

### Table Model for Storing Digests

```sql
-- Illustrative PostgreSQL syntax; other tables omitted.
CREATE TABLE mfa_recovery_codes (
    account_id BIGINT NOT NULL,
    code_digest BYTEA NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    used_at TIMESTAMPTZ NULL,
    set_version BIGINT NOT NULL,
    PRIMARY KEY (account_id, code_digest)
);

-- Pending authenticators and accounts live in separate tables.
-- Never create a plaintext_recovery_code column.
```

This is a **data example**, not a complete schema for WebAuthn/TOTP/MFA. Enforce code-count limits, set-version lifecycles, read/write permissions, cleanup, and unique constraints appropriately.

### Transaction Illustrating Recovery Execution

```sql
-- SQL PSEUDOCODE inside a transaction; do not run verbatim without filling logic.
BEGIN;

-- Select and lock account, verify state/epoch.
SELECT auth_epoch
FROM accounts
WHERE id = :verified_account_id
FOR UPDATE;

-- Lock the code record; accept only unconsumed codes.
SELECT used_at, set_version
FROM mfa_recovery_codes
WHERE account_id = :verified_account_id
  AND code_digest = :server_calculated_digest
FOR UPDATE;

-- Within the same transaction, verify:
-- + code is unused and matches active set version;
-- + pending authenticator proved possession and belongs to account;
-- + recovery case/grant is unexpired and unconsumed;
-- + limits/risk events/epoch remain valid.
-- If any check fails: ROLLBACK.

UPDATE mfa_recovery_codes
SET used_at = CURRENT_TIMESTAMP
WHERE account_id = :verified_account_id
  AND code_digest = :server_calculated_digest
  AND used_at IS NULL;

-- Activate pending authenticator, revoke lost authenticator,
-- update accounts.auth_epoch, and write audit/outbox here.
-- Check affected row counts on every UPDATE before COMMIT.

COMMIT;
```

**Critical invariant:** consuming the code, activating the new factor, and updating related security state **must succeed together or roll back together**. If the DB commits yet the response is lost, retries must fail because the code is spent; never issue extra factors or undo security state by overwriting credentials.

If a design **consumes the code upfront** to grant a pending token, perform that in its own transaction, giving the grant a short TTL, narrow scope, and single-use behavior. If registering the new factor fails and the grant expires, handle it safely; **never restore a spent code** as if it were never presented.

## 9. Replacing a Factor Is More Than Updating One DB Field

The `replace_authenticator` action requires controlling multiple steps:

1. Verify **recovery evidence** for the exact account and purpose.
2. **Initialize the new authenticator** per its protocol: a new TOTP seed or a new WebAuthn credential; never treat a client-submitted string as already enrolled.
3. **Verify possession of the new factor** before activation: a valid TOTP code for the newly issued seed, or a valid WebAuthn registration ceremony matching RP/origin/challenge/user verification per policy.
4. **Consume recovery evidence** and activate the new factor inside a concurrency-safe transaction/flow.
5. **Invalidate the lost or suspected-compromised old factor** per policy. Do not delete unrelated backup factors without cause.
6. **Update session version / auth epoch**, handle untrusted sessions, and write audit/outbox events.
7. **Notify trusted channels**; provide a way to report unwanted changes and encourage generating new backup factors/recovery codes.

```mermaid
flowchart LR
    A[Policy-compliant recovery code or backup factor] --> B[Restricted grant]
    B --> C[Register new factor in pending state]
    C --> D[Possession verification challenge]
    D --> E{Proof valid?}
    E -->|No| F[Do not activate]
    E -->|Yes| G[Atomic commit: code + factor + epoch]
    G --> H[Revoke lost factor and risky sessions]
    H --> I[Audit, notify, create new backups]
```

Some backends keep the **old authenticator** active until the new authenticator proves possession and commits cleanly, preventing users from losing both mid-flow. However, if the old authenticator is confirmed stolen, policy may revoke it immediately and put the account into a restricted state. No single ordering fits every threat model unconditionally.

## 10. Losing a TOTP App: Common Pitfalls

TOTP (*Time-Based One-Time Password*) uses a **shared secret** between authenticator and server plus time to generate short codes. When a user loses their phone:

- **You cannot "recover" TOTP codes from a password hash.** Password verifiers and TOTP secrets are completely different credential types.
- If the user still has TOTP on a second device, another authenticator, or a recovery code, verify that method per policy.
- When re-enrolling TOTP, generate a **fresh random secret**, deliver it via a protected channel, and require a valid TOTP code before marking the factor active.
- Protect stored TOTP seeds: TOTP secrets **must remain usable by the server TOTP verifier**, so storage/encryption and access permissions differ from one-way password verifiers. Never dump seeds into logs, unvetted backups, or QR analytics.
- Never replace the old secret in the DB merely because a user submitted a "lost device" request; verify recovery authority first.
- TOTP codes have a small value space and depend on time; enforce attempt limits, replay protection within the time window, and clock drift handling.

### Is a TOTP QR Code a Recovery Code?

**No.** Setup QR codes typically encode a provisioning URI containing the **TOTP seed**. Anyone holding a copy of that QR code can generate future TOTP codes, making screenshots or shared copies dangerous. Recovery codes are separate backup secrets, typically **single-use**, with distinct generation, storage, and revocation rules. Do not encourage users to keep QR photos in synced photo galleries as a "backup" if that exposes the seed.

## 11. Losing a Passkey or Security Key: Pay Attention to Key Lifecycle

**Passkeys/WebAuthn** rely on public-key cryptography: the server stores **public key/credential metadata**; the private key resides in the authenticator or is securely synced per ecosystem capabilities. You cannot "recreate a lost private key" from the server's public key.

Different scenarios:

| Scenario | Approach |
| --- | --- |
| Lost one security key, still has another key | Authenticate with remaining key, remove lost key, enroll new key |
| Lost phone, but passkey syncs via provider | Check provider policy and recovery on a new device; **never assume** a copy exists |
| Lost sole device-bound authenticator, no backup | Requires recovery workflow external to that authenticator |
| Sync provider account compromised | Assess trust-boundary risk of cloud account and newly added factors |
| Passkey-only account | Do not force creating a password or using "forgot password" by default |

When registering a new passkey, the backend must run a valid **WebAuthn registration ceremony**: server challenge, origin/RP ID verification, credential type/properties, user verification per policy, and required metadata. A recovery grant only **permits starting the ceremony**; it does not replace cryptographic checks during registration.

### Synced Passkeys Are Not Automatically "Independent Backups"

A passkey may sync across multiple devices depending on the provider. This improves recoverability when one device is lost, yet makes **the sync account and provider recovery** a shared dependency. For high-risk accounts, consider adding an authenticator managed by another ecosystem or a hardware security key per policy.

## 12. SMS, Email, and Push Notifications in Recovery

Email and SMS can participate in a recovery flow, provided you understand exactly what they prove:

| Channel | What Can Be Checked | Risks |
| --- | --- | --- |
| **Email link** | Mailbox control at receipt time | Compromised mailbox, auto-forwarding, recently changed email, phishing |
| **SMS OTP** | Ability to receive messages at the phone number | SIM swap, number porting, malware, SS7/telecom risks |
| **Push to trusted device** | Response permission in linked app/device | Push fatigue, compromised session/device, cannot tell who tapped |
| **Independent recovery code** | Requester possesses pre-issued backup secret | Leaked via screenshots, synced notes, phishing, or sharing |

There is no universal rule that "email is always enough" or "SMS can never be used" across all account tiers; methods must be evaluated by **assurance level, threat model, and pre-bound data**. For privileged/sensitive accounts, an SMS right after a SIM swap is very weak evidence for wiping all MFA.

**Never log or trace OTPs or recovery codes.** Do not let password-reset request endpoints leak account existence via obvious messages, HTTP responses, or timing. Rate-limit both code **issuance** and code **verification**; curb user-facing spam.

## 13. Losing All Factors: Identity Proofing and Manual Support

When a user loses their password, MFA, email, recovery codes, and backup devices, **no standard login evidence may remain to prove account control**. Some services can run additional identity proofing if a strong identity link existed since enrollment; others, especially pseudonymous accounts, may be **unrecoverable safely**.

An escalation workflow can:

1. Open a **tracked recovery case with an ID** and classify the operation: replace MFA, reset password, change email, or all of the above.
2. Identify the account server-side; inspect account status, recent email/phone/factor changes, and takeover signals.
3. Check any backup factors or bindings established **prior to the incident**.
4. If grounded, apply policy-compliant proofing verifying both **the person presenting evidence** and the evidence–account link. Never treat an ID photo or matching display name as sufficient alone.
5. For high-privilege accounts, require independent review/approval, restrict support permissions, and audit everything.
6. Issue a **narrow-scope, short-TTL, single-use recovery grant** if eligible; use it solely to enroll a new factor, never issuing a full session automatically.
7. Revoke suspected-compromised factors/sessions, notify trusted channels, and monitor post-change activity.
8. If **evidence is insufficient**, deny recovery and explain viable support options; **never lower standards just to close a ticket**.

```mermaid
flowchart TD
    A[User loses all factors] --> B[Open recovery case + risk analysis]
    B --> C[Inspect pre-existing identity/factor bindings]
    C --> D{Sufficiently trusted proofing path available?}
    D -->|No| E[Refuse arbitrary recovery, explain policy]
    D -->|Yes| F[Verify evidence and account ownership]
    F --> G{Meets required assurance?}
    G -->|No| E
    G -->|Yes| H[Issue limited authenticator-replacement grant]
    H --> I[Enroll and verify new factor]
    I --> J[Atomic commit, audit, revoke, notification]
```

Never rely on **security questions / KBA** (date of birth, school, pet's name) as sole proof; answers are often obtainable from public/leaked data. Helpdesk staff must never have a "reset MFA" button clickable solely on a caller's story: support privileges must be scoped, multi-party approved where appropriate, and audited.

### Privacy During Proofing

If collecting IDs, photos/videos, or sensitive records, define purpose, legal basis, retention limits, vendor vetting, access controls, and error handling. Never place ID photos into password verifier tables or general logs. Saving an ID photo "for next time" creates long-term breach exposure without increasing assurance when account bindings are absent.

## 14. How Does Recovery Interact with Password Hashing?

Losing MFA **does not invalidate the password verifier**. Passwords and second factors have separate lifecycles:

| Event | Password Verifier | MFA / Recovery State |
| --- | --- | --- |
| Lost TOTP phone, password uncompromised | Typically keep existing verifier | Revoke/replace TOTP, issue new backup factors |
| Password leaked, second factor still secure | **Force password reset** per incident policy | Do not strip independent factor; audit sessions |
| Lost both password and MFA | Set new password via authorized recovery | Re-enroll factor per policy without conflating grants |
| Successful login needs higher work factor | Can **rehash same password** after valid verify | Does not count as changing MFA or recovery |
| Migrating legacy bcrypt/PBKDF2 to Argon2id | Verify old hash, create new verifier on valid password or reset | Algorithm migration is not factor-recovery evidence |

If policy requires resetting the password during recovery, **hash before storing** using a reputable password hasher like Argon2id or scrypt; bcrypt/PBKDF2 may be used where compatibility/compliance requires, with proper salts and costs. Never use single-pass SHA-256 or two-way encryption as a password verifier.

Users do not need to expose their old password to prove TOTP loss. If a recovering user forgot their password, the server **cannot decrypt the hash** to return the old password; a new password must be set via an authorized grant. Remember that **online rate limiting** and **offline-resistant password hashing** mitigate two separate threats.

## 15. Sessions, Tokens, and State After Replacing a Factor

If a new factor is attached while compromised sessions stay active, an attacker holding an old session can keep accessing the account or attach rogue factors. Recovery must therefore handle:

- **Recovery session privileges:** allow calling only recovery endpoints, never accessing assets or altering other sensitive fields.
- **Session/token revocation:** revoke refresh tokens, remember-me cookies, device trust, and stale sessions tied to the lost factor.
- **Auth/session epoch:** increment version upon authenticator replacement, forcing backends performing state checks to reject older-epoch tokens.
- **Stateless JWTs:** if APIs skip revocation/epoch checks and tokens are unexpired, changing MFA **does not automatically** invalidate old tokens immediately.
- **Notifications:** alert previously bound trusted channels about newly added/removed factors and provide a way to report unwanted recovery.
- **Audit/outbox:** durably persist factor-change events and revocation/notification tasks so retries succeed after dependency failures.

```text
Transaction commit:
    1. Consume recovery proof/grant
    2. Activate new authenticator, revoke lost authenticator
    3. Increment auth_epoch / factor_set_version
    4. Append audit / outbox event

After commit:
    5. Revoke relevant sessions/tokens (idempotent retry)
    6. Notify trusted channels
    7. Monitor recovery and login anomalies
```

This ordering is a general pattern: if **immediate** session revocation is required, `auth_epoch` checks must actively take effect at transaction commit rather than waiting solely on an asynchronous worker. Never claim "signed out all devices" while APIs still honor old tokens.

## 16. Preventing Enumeration, Spam, and Denial of Service

A recovery endpoint can accidentally disclose whether an account exists and which MFA method it uses:

```text
Non-existent email -> "Account does not exist".
Email with TOTP    -> "We sent a link to replace TOTP".
Email with passkey -> "You need to reset your passkey".
```

Such responses feed targeted attacks. **Pre-authentication recovery requests** should return generic messages; factor details should appear only to sufficiently authenticated subjects.

Defensive layers:

| Layer | Target |
| --- | --- |
| Rate limit by trusted IP/prefix | Curbs bulk requests and challenge spam |
| Rate limit by attempted identifier | Blocks targeting one account across many IPs, including non-existent accounts |
| Limits per recovery case/challenge | Prevents brute-forcing OTP/recovery codes or generating unlimited codes |
| Global and per-tenant limits | Protects email/SMS providers, DB, KDF, and helpdesk |
| KDF semaphore/worker pool | Prevents CPU/RAM exhaustion during recovery password resets |
| CSRF protection and anti-replay | Stops factor changes triggered from cross-site or unintended sessions |
| Bot/risk detection | Detects distributed probes while avoiding targeted hard lockouts |

With long random recovery codes, guessing odds are negligible when generated and guarded properly; rate limits still remain vital to curb spam/abuse, avoid side-channel leaks, and protect databases. **Never rely on CAPTCHA alone** as your sole protection; it replaces neither authentication, recovery proofs, nor resource controls.

**Never let anyone knowing only a victim's email lock the account indefinitely by clicking "lost MFA."** Setting severe lock flags or disabling factors must rely on approved signals, never anonymous unauthenticated requests alone.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Valid password alone removes lost MFA | Anyone with a leaked password takes over the account | Independent backup factor/recovery or strong proofing |
| Letting helpdesk disable MFA via name/DOB | Social engineering / KBA bypass | Bound-evidence workflow, RBAC, auditing |
| Sending full recovery codes via unprotected email | Compromised mailbox steals all codes | Pre-issue before loss, show securely once, store separately |
| Storing plaintext recovery codes in DB/logs | DB dump/log leak yields direct credentials | Store digests/HMACs, never log plaintext |
| Using six-digit codes without rate limits | Easy online brute force | TTLs, attempt caps, anti-replay |
| Marking code used only after swapping factor | Concurrent requests reuse one code | Atomic consume + activate/revoke factor |
| Skipping possession check on new factor | Attacker attaches arbitrary authenticator | Verify new TOTP code or WebAuthn registration ceremony |
| Restoring spent code on client retry | Enables replay and policy bypass | One-time codes; handle retries via transaction state |
| Using password hash to recover TOTP seed | Cryptographic category error | Manage TOTP secrets and password verifiers independently |
| Saving TOTP QR photo as a public backup | Exposes TOTP seed so attackers generate OTPs | Treat seeds as secrets; use separate recovery codes |
| Assuming passkey sync guarantees availability on new devices | Users can still lose all authenticators | Check provider, device support, and pre-configured backups |
| Accepting any ID photo as account authority | Fails to verify identity–account link | Identity proofing bound by policy |
| Keeping risky sessions/tokens active post-recovery | Attacker keeps access after MFA swap | Auth epoch, revocation, and enforcement checks |
| Writing raw tokens/recovery codes to outbox | Secrets copied into queues/logs | Record only event IDs and minimal metadata |
| Forcing password change on every lost TOTP | Unnecessary friction when password isn't leaked | Reset password only when risk/policy demands |
| Having no plan when all factors are lost | Legitimate users locked out or support skips checks | Design recovery at enrollment; build escalation workflows |

## 18. Applied Scenarios

### Scenario A — Lost Phone, Backup Security Key Remains

User enters valid password, lacks TOTP, but has a previously enrolled security key.

**Handling:** authenticate with the key per policy, issue a grant scoped strictly to replacing TOTP, generate a new TOTP seed, verify a code from the new device, then revoke the old TOTP. Do not force a password reset without leak indicators.

### Scenario B — Attacker Holds Old Password

The password appeared in a breach; the attacker clicks "I lost my MFA" and enters the valid password.

**Handling:** a potentially leaked password is not strong enough independent evidence to disable MFA. Demand a recovery code, another linked factor, or approved recovery; force a password change and audit compromised sessions.

### Scenario C — Same Recovery Code Submitted Twice in Parallel

Two requests carry the same valid recovery code, each trying to attach a different authenticator.

**Handling:** transaction locks the code and account; only one transaction consumes the code and activates its factor. The other request must fail closed — never last-writer-wins.

### Scenario D — New TOTP Not Yet Verified

The app shows a provisioning QR code for a new phone and immediately deletes the old TOTP, marking the new factor active.

**Handling:** keep the new factor pending, require the user to prove registration of the new seed with a valid TOTP code, and only then commit the replacement.

### Scenario E — User Only Has Synced Passkeys

A user loses their phone and asks whether their passkey is on their laptop.

**Handling:** verify sync availability / actual login capability on the remaining device; never promise every passkey is synced. Once signed in, enroll a backup authenticator and remove the lost device.

### Scenario F — Pseudonymous Account Loses All Factors

A forum account owner loses password, email, TOTP, and recovery codes, yet offers to send a government ID.

**Handling:** an ID document does not prove ownership without a pre-existing identity binding. Safe recovery may be impossible; never relax rules out of sympathy for user hardship.

### Scenario G — SMS Number Just SIM-Swapped

The OTP phone number was just ported to another SIM, followed by requests to replace passkeys and MFA.

**Handling:** SMS carries elevated risk; require independent proof, inspect channel history, send alerts, and enforce escalated recovery checks.

### Scenario H — Helpdesk Pressured for Urgent Bypass

A caller claims they are in an urgent meeting and pressures staff to skip checks and disable MFA.

**Handling:** never grant access based on urgency stories. Open a recovery case, verify evidence per policy, require approvals where mandated, and log audits.

### Scenario I — Old Session Still Active After Factor Replacement

A recovery code was consumed and a new security key enrolled, yet a refresh token on the lost device still works.

**Handling:** handle sessions/tokens via auth epochs and revocation policies, verify APIs actually reject old tokens, and monitor revocation lag.

### Scenario J — User Sends Photo of All Recovery Codes to Support

A user photographs their backup code sheet and asks support which codes are still unused.

**Handling:** never ask users to email/chat plaintext codes. If exposure risk exists, revoke/reissue the code set via step-up or authorized recovery; support may view only remaining-count status, never plaintext.

### Scenario K — Replacing TOTP While Password Verifier Is Legacy bcrypt

The system replaces TOTP for a recovered user while their old password verifier is still bcrypt.

**Handling:** MFA recovery does not require altering the password hash. When the user next signs in normally or changes passwords, migrate the verifier to Argon2id via proper rehashing; never swap the bcrypt prefix to Argon2id.

## 19. Architecture and Testing Checklist

| Question | Passing Indicator |
| --- | --- |
| Are losing one factor, losing all factors, and suspected compromise distinguished? | Separate workflows/assurance levels without conflation |
| Are backup authenticators or recovery codes issued at enrollment? | Users guided to store safely and test before incidents |
| Are recovery codes high-entropy and CSPRNG-generated? | Never derived from email, timestamps, or weak PRNGs |
| Are HMACs/digests stored instead of plaintext? | HMAC key separated from DB; no plaintext logged |
| Are codes bound to account/purpose and single-use? | One code cannot span accounts or endpoints |
| Are requests throttled before KDF and OTP checks? | Source, identifier, challenge, and global rate limits |
| Is proof/step-up verified independently of a potentially leaked password? | Password alone never disables MFA |
| Is possession of the new factor verified before activation? | Valid TOTP challenge or WebAuthn registration |
| Do transactions/CAS prevent races between two requests? | One recovery code commits at most once |
| Are pending states, TTLs, and restricted grants enforced? | No full session before recovery completes |
| Are lost factors and risky sessions/tokens revoked? | Auth epoch/session version or true enforcement |
| Are passkey-only accounts handled cleanly? | Never forced to invent dummy passwords |
| Is escalated recovery available when all factors are lost? | Proofing/binding checked; declines when proof is lacking |
| Are helpdesk privileges scoped and audited? | No unaudited admin overrides |
| Are ID photos, TOTP seeds, QR codes, and recovery codes protected? | Least privilege and policy-defined TTL/retention |
| Is pre-auth reset protected against enumeration? | Generic responses without revealing MFA types |
| Are password changes and factor replacements separated? | Password verifier untouched merely by losing TOTP |
| Is consistency tested across multiple nodes/DBs/session stores? | Stale sessions and code replays rejected |

### Suggested Test Suite

```text
01. Lost TOTP, valid backup security key          -> allow policy-compliant factor-swap grant
02. Valid password, no factor/recovery            -> must not auto-disable MFA
03. Valid, unused recovery code                   -> may proceed with restricted flow
04. Wrong recovery code                           -> generic rejection; increment limiter
05. Already-used recovery code                    -> reject; no replay
06. Two concurrent requests using same code       -> at most one transaction commits
07. Code belonging to another account/purpose     -> reject
08. Malformed or oversized code input             -> reject before expensive DB/KDF work
09. Reissuing recovery codes                      -> revoke old set, display once
10. New TOTP without possession proof             -> do not activate factor
11. Pending WebAuthn missing challenge/origin     -> reject registration
12. Lost factor while password remains safe       -> do not force password reset needlessly
13. Leaked password and lost MFA                  -> sufficient-evidence recovery/password change
14. Lost all factors, account lacks identity link -> never trust ID photo blindly
15. Unapproved helpdesk action                    -> cannot disable MFA
16. Recently changed SMS/email                    -> check risk signals, require step-up
17. Recovery session calling normal APIs          -> reject due to restricted scope
18. Old session token after authenticator change  -> verify revocation/epoch rejection
19. Redis/secret manager outage                   -> never fail open
20. Logs, telemetry, and outbox                   -> contain no secrets/codes/seeds
21. Passkey-only account                          -> no password created by recovery
22. High recovery traffic causing KDF spike       -> concurrency and rate limits hold
23. DB commit failure                             -> code/factor roll back together
24. DB commit succeeds, response dropped          -> retry cannot reuse code
```

## 20. Takeaways

- **Recovery for lost factors is part of the MFA system**, not an exception allowing authentication bypass. A valid password alone does not grant authority to disable MFA, especially since passwords may be leaked.
- **Distinguish losing one authenticator from losing all evidence**, and misplacing a device from device theft. Choose recovery via risk assessment, backup authenticators, recovery codes, or account-bound proofing.
- **Provision backup factors and recovery codes at enrollment.** Codes must have high random entropy, never be stored in plaintext, bind to account/purpose, enforce attempt limits, and be single-use.
- **Enrolling a new factor requires proving possession**; generating a TOTP seed or receiving a WebAuthn credential ID does not prove the user controls the factor.
- **Atomically consume recovery evidence and activate the new factor**, preventing replay/races. Issue narrow-scope, short-TTL grants; never issue full sessions before completion.
- **MFA and passwords have separate lifecycles.** Replacing TOTP does not alter the password verifier; if resetting a password, use a password KDF like Argon2id/scrypt/bcrypt/PBKDF2 with a fresh salt and proper parameters.
- **Protect post-recovery state:** revoke lost factors and risky sessions/tokens, constrain helpdesk powers, notify users, and monitor; never assume changing a factor automatically invalidates stateless JWTs.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator types, recovery, lookup secrets, binding, AALs, and authentication lifecycle management.
- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity assurance, evidence binding, and proofing during recovery.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovering lost MFA, recovery codes, factor replacement, and social engineering.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, generic error messages, online guessing defense, and login flow protection.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery tokens, rate limiting, anti-enumeration, TTLs, and single-use tokens.
- [W3C — Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): public/private credential model, authenticator registration, and challenge/origin/RP validation.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): storing password verifiers with Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, and rehashing.