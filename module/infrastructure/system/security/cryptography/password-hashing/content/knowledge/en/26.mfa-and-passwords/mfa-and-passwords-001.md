# Passwords and MFA: Two Layers of Defense, One Consistent Authentication Workflow

## 1. Why Learn Passwords and MFA Together?

A **password** is a secret that a user enters to prove access rights. **MFA** (*Multi-Factor Authentication*) requires authentication evidence belonging to **at least two independent factor categories** within a single authentication workflow, or uses a multi-factor authenticator that meets system requirements. Combining them appropriately helps reduce the risk of an attacker signing in with only a guessed, stolen, or leaked password.

However, **MFA does not replace secure password storage**, and strong password hashing **does not replace MFA**. The two measures protect different attack surfaces:

- **Password hashing:** stores a record with a salt and algorithm parameters to verify passwords, avoiding plaintext storage and slowing down offline guessing against stolen hashes.
- **MFA:** requires additional evidence during sign-in or sensitive operations, limiting the impact when knowing only a password is enough to take over an account.
- **Protecting the login flow:** attempt limits, bot mitigation, phishing prevention, session management, recovery, and secure factor changes.

The lesson **"Passwords and MFA"** belongs to the **MFA and passwords** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's scope covers storing and verifying passwords securely against offline guessing; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting sign-in flows. This lesson connects those topics into **a multi-layered authentication architecture**, from entering a password to issuing a session after MFA.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish the **knowledge, possession, and inherence** categories and explain what truly constitutes MFA.
- Compare password + TOTP, SMS, push, security keys/WebAuthn, and passkeys by phishing resistance and operational risks.
- Analyze the differences between **offline guessing**, **online guessing**, **phishing**, **session hijacking**, and **recovery takeover**.
- Design a **password → pending MFA → authentication completion → session** workflow without granting privileges prematurely.
- Protect authentication stages against replay, brute force, MFA bypass, race conditions, and secret leakage in logs.
- Design the lifecycle for MFA enrollment, replacement, and recovery, integrated with password hash change/upgrade policies.

## 2. What Are Authentication Factors Really?

A system typically distinguishes three factor categories:

| Factor Category | Description | Examples |
| --- | --- | --- |
| **Knowledge – something the user knows** | A memorized secret. | Password, standalone PIN used as an authentication secret. |
| **Possession – something the user owns/controls** | An authenticator or key on a device for which control is proven. | FIDO2 security key, TOTP app holding a seed, device holding a passkey key. |
| **Inherence – a characteristic of the user** | A characteristic used within an appropriate authentication mechanism. | Biometrics used to unlock a bound authenticator. |

**Two steps do not necessarily equal two factors.** For example, entering a password followed by entering another secret question answer is usually still **two knowledge secrets**, which does not automatically become MFA. Conversely, entering a password and using an independent FIDO2 key can prove **knowledge + possession**.

Some details that are easy to confuse:

- An OTP code does not automatically imply "possession" merely because it has six digits; the assurance level depends on **how the authenticator generating the code is provisioned, stored, transmitted, and verified**.
- An **email link or email code** is a mailbox-control channel, and should not be assumed by default to be an independent factor with assurance equivalent to a security key. The mailbox may already be open on the same device or compromised.
- **Biometrics** typically act as the step to **unlock/activate a key on the device**. Do not infer that merely capturing a face photo or using a fingerprint in isolation satisfies MFA across all systems.
- **Device unlock PIN + passkey** can be a component of multi-factor authentication when the authenticator proves both possession and user verification according to the protocol; it is not equivalent to sending two secret strings to the server.

### Can Passwordless Satisfy MFA?

Yes, depending on **the type of authenticator and how it is used**. A **multi-factor cryptographic authenticator** can combine control of a cryptographic key on the device with user verification via PIN/biometrics, in accordance with the protocol and required assurance level. Therefore, not every case requires "password followed by OTP" to achieve strong authentication.

**Passkeys** based on FIDO/WebAuthn can support passwordless sign-in and provide phishing resistance by binding the key to the *relying party*. However, synchronization properties, device recovery mechanisms, attestation, user verification, and provider policies still need to be evaluated. Never claim that **every passkey automatically satisfies every assurance level** for every organization.

## 3. Which Attack Types Do Password Hashing and MFA Prevent?

### Different Attack Surfaces

| Attack | Password KDF + Salt | MFA | What Else Is Needed? |
| --- | --- | --- | --- |
| **Stolen hash database** | Proper Argon2id/scrypt/bcrypt/PBKDF2 makes offline plaintext guessing expensive. | Does not prevent the attacker from running guesses on the stolen hashes. | Data access controls, backup protection, strong passwords, incident response. |
| **Trying many passwords via API** | Server must compute the KDF to verify; overly high cost can also create DoS load. | Can block access after a password match if the second factor remains secure. | Rate limiting, KDF concurrency limits, bot detection. |
| **Credential stuffing** | A valid password reused from elsewhere can still match on the first attempt. | Often helps block access when the attacker only possesses the password. | Unique passwords, breach screening, MFA, and monitoring. |
| **Password phishing** | KDF does not stop users from entering their password on a fake site. | TOTP/SMS can be relayed; FIDO2/WebAuthn resists phishing better. | Phishing resistance, user education, origin checking, and cryptographic protocols. |
| **Stealing an authenticated cookie/session** | Does not directly protect the session token. | Prior MFA does not automatically stop an adversary from using a stolen session. | Cookie/session security, risk detection, and step-up. |
| **Taking over the recovery channel** | KDF does not stop password resets over a weak channel. | If recovery allows removing MFA easily, the second factor is bypassed. | Strong recovery factors, rate limiting, change controls. |
| **MFA fatigue or real-time relay** | Does not address this. | Unconstrained push approvals or OTPs can be tricked into being approved/relayed. | Number matching, challenge context, prioritizing phishing-resistant methods. |

**Key takeaway:** an attacker who knows the password can be blocked by MFA, but if they obtain an **authenticated session token**, the second factor might not be requested again unless appropriate step-up is enforced. Each layer needs explicit trust boundaries.

### A Practical Example

An employee uses the same password across two services. The external service leaks plaintext passwords; an adversary tries that password against the corporate account.

- With password only, the first attempt can succeed even if the company's password hash is stored with well-configured Argon2id.
- With password + TOTP, the adversary must also compromise the code or trick the victim into relaying it while the code is still valid.
- With properly implemented WebAuthn/FIDO2, a fake website on a different *origin/relying party* will not be able to obtain a valid assertion for the real service.
- If the attacker has already hijacked an active logged-in session, **session controls** and step-up for sensitive actions are required; MFA from an earlier sign-in is not enough.

## 4. Store Passwords Correctly Before Adding MFA

MFA is **not an excuse** to store passwords in plaintext, fast SHA-1/SHA-256, or two-way encryption merely for sign-in. Passwords must still be stored using a **password KDF with a unique salt and appropriate cost parameters**, such as Argon2id where operational conditions permit.

### Comparing KDFs in an MFA-Enabled System

| Algorithm | Key Characteristics | Role When MFA Is Present |
| --- | --- | --- |
| **Argon2id** | Password KDF with memory, time, and parallelism costs `m,t,p`. | Usually the preferred choice for new systems if libraries/platforms are suitable. |
| **scrypt** | Memory cost controlled by `N,r,p`. | A memory-hard option in suitable environments. |
| **bcrypt** | Work factor via `cost`, broad deployment history; input length limits in some implementations. | Can continue verifying legacy records or be used where already evaluated, alongside an upgrade plan. |
| **PBKDF2-HMAC** | KDF increasing CPU cost via iteration count, using a PRF such as SHA-256/SHA-512. | Useful in certain compatibility/regulatory environments; requires iteration counts aligned with current guidance and benchmarks. |

**Each record** needs to store the algorithm, version, salt, work factor, and derived hash so the verifier uses the exact stored configuration. Do not compare a newly generated hash with the old string because a random salt will produce a different output.

### Password Hashing Differs from Encryption

- **Verification hash/KDF:** password → KDF(salt, params) → record matched via a verify API; it is not decrypted to recover the password.
- **Encryption:** data is encrypted with a key to be **decrypted later when authorized**. Do not store passwords using two-way encryption just to verify logins.
- **Pepper**, if used, is an additional secret managed separately; do not store the pepper in the same database containing password hashes.
- **MFA secrets** (such as a TOTP seed) have their own storage mechanism and lifecycle; they are neither password hash records nor salts.

### KDFs Must Not Become a DoS Vector

Even when MFA is required after the password, every wrong-password request can force the server to compute memory-heavy Argon2id/scrypt or CPU-heavy bcrypt/PBKDF2. You must apply **rate limiting before the KDF**, limit concurrent KDF operations, validate the hash record profile, and manage queues. Do not arbitrarily crank up KDF cost assuming MFA protects everything.

## 5. MFA Options Paired with Passwords

| Authentication Pair | Strengths | Risks/Limitations |
| --- | --- | --- |
| **Password + TOTP** | Works offline on the code-generating device; widely supported. | Manually entered OTPs are vulnerable to phishing/relay; requires replay protection, guess limits, and seed protection. |
| **Password + SMS OTP** | Broad reach, requires no TOTP app. | SIM swap, number porting, SMS interception, phishing; not a strong phishing-resistant factor. |
| **Password + Push approval** | Convenient when a device is enrolled. | MFA fatigue, accidental user approval; should use number matching and confirmation context. |
| **Password + FIDO2/WebAuthn security key** | Proves key possession, bound to origin/RP, strong phishing resistance. | Requires enrollment, device/browser support, and appropriate recovery. |
| **Passkey with user verification (passwordless)** | Enables strong cryptographic authentication without sending a password. | Sync/recovery/UV properties must be evaluated against policy. |
| **Password + backup code recovery** | Enables recovery when the primary factor is lost. | Should not be treated as a routine second step; must be protected, rate-limited, and consumed once. |

**Prioritize phishing-resistant options** for sensitive accounts whenever possible. For TOTP/SMS, recognize that an attacker sitting in the middle of a fake login session can **relay both the password and OTP in real time**. Having two separate input screens does not solve this on its own.

### The Concept of Phishing-Resistant MFA

With WebAuthn/FIDO2, the authenticator signs a challenge according to the protocol, bound to the *relying party* and client-side context. The backend verifies the signature, challenge, origin, RP ID, and required flags/counters per the protocol. A fake site on another origin cannot simply capture a code entered by the user and submit it to produce a valid assertion for the real relying party the way traditional OTPs can.

Phishing resistance **depends on correct implementation**: protecting enrollment, requiring appropriate user verification, enforcing single-use challenges, and managing sessions. Do not roll your own WebAuthn parser or merely check a client-sent "authenticated" flag.

## 6. The Right Password + MFA Flow: Incomplete Means No Full Session

A system has two distinct stages that must be separated:

1. **Password verified:** the candidate password matches the stored record; the additional factor has **not** been proven yet.
2. **Fully authenticated:** all required factors/policies for the specific session have been verified; only then may a session or token with corresponding privileges be issued.

```mermaid
flowchart TD
    A["POST login over TLS"] --> B["Limit body size, validate types, and rate limit"]
    B --> C["Look up account, check account status"]
    C --> D["Validate hash record/cost and verify password"]
    D --> E{"Password matches?"}
    E -- "No" --> F["Record failure safely, do not disclose account existence"]
    E -- "Yes" --> G{"Policy requires MFA?"}
    G -- "Yes" --> H["Create short-lived pending challenge with minimal privileges"]
    H --> I["Verify second-factor proof using dedicated verifier"]
    I --> J{"MFA valid and not replayed?"}
    J -- "No" --> K["Limit attempts, do not issue full session"]
    J -- "Yes" --> L["Consume challenge, check account/risk"]
    G -- "No, permitted by policy" --> L
    L --> M["Issue session at proper assurance level, rotate session ID"]
```

**Privilege separation point:** a `pending_mfa` state must never be a full authenticated session. If a token is used during the pending stage, that token must only be authorized to **continue the authentication workflow**, never to call account data APIs or disable the second factor.

### Minimum Data for a Pending Challenge

| Field | Role | Requirements |
| --- | --- | --- |
| `pending_id` | Unpredictable random identifier for the pending flow. | Generated via CSPRNG; never use account ID as the token. |
| `account_id` | Links the MFA proof to the account whose password was just checked. | Stored server-side; never trust an account value sent by the client in step two. |
| `created_at` / `expires_at` | Bounds the waiting window. | Short TTL per policy; checked against server clock. |
| `allowed_methods` | Registered authenticators permitted for use. | Never allow client requests to inject weaker channels. |
| `attempt_count` / rate-limit state | Limits MFA guessing attempts. | Updated atomically, scoped to account + source. |
| `challenge` / `nonce` | Protocol one-time data (if applicable). | Generated per library/protocol, preventing replay/cross-flow attacks. |
| `auth_context` | Binds the pending state to policy and assurance level. | Cannot be escalated via client-asserted fields. |

Some systems may use a **pending session cookie** or appropriately signed/encrypted token. Regardless of mechanism, the backend must still maintain **state or primitives for replay prevention and invalidation**; do not blindly trust a self-contained JWT while ignoring that the user has changed their password, locked the account, or already used a prior challenge.

### Two Illustrative Endpoints

```http
POST /auth/login
Content-Type: application/json

{"account":"user@example.test","password":"<user-input>"}

HTTP/1.1 202 Accepted
Content-Type: application/json

{"next":"mfa_required","pending_id":"<opaque-random-id>"}
```

```http
POST /auth/mfa/complete
Content-Type: application/json

{"pending_id":"<opaque-random-id>","proof":"<factor-specific-proof>"}

HTTP/1.1 200 OK
Set-Cookie: session=<opaque-session-id>; Secure; HttpOnly; SameSite=Lax
```

This example **only illustrates the shape**. Never hardcode plaintext passwords, pending IDs, proofs, or cookies in source code or logs. Proper CSRF protection when using cookies, anti-replay, session fixation defense, HTTPS, request quotas, and server-side session storage are required. `SameSite=Lax` in the example does not replace an application-specific CSRF evaluation.

An API may use a different response shape to avoid leaking account existence or MFA enrollment; do not return `mfa_required` for any arbitrary username before a valid password check.

## 7. Code Example: Separating Password Verification from MFA Completion

This Python pseudocode highlights trust boundaries. The components `attempt_gate`, `pending_store`, `mfa_verifier`, and `session_service` are **services that must be implemented and tested separately**; this is **not a complete production-ready endpoint**.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # Demo, not a mandatory default
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def check_password(candidate: str, stored_hash: str) -> bool:
    # Caller has already validated types/UTF-8/limits, record format, and cost.
    try:
        return password_hasher.verify(stored_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Corrupted record or verifier failure must be classified separately.
        raise PasswordVerificationUnavailable()


def start_login(account_name, candidate_password, request_context):
    attempt_gate.require_admission(request_context, account_name)
    account = accounts.lookup(account_name)
    if account is None:
        apply_anti_enumeration_policy_with_bounded_cost()
        return generic_rejection()

    account_policy.require_eligible_for_auth(account)
    validate_password_record_profile(account.password_hash)
    if not check_password(candidate_password, account.password_hash):
        attempt_gate.record_password_failure(account.id)
        return generic_rejection()

    # Valid password is NOT yet a full session.
    pending = pending_store.create_one_time(
        account_id=account.id,
        allowed_methods=account_policy.allowed_mfa_methods(account),
        context=request_context,
        ttl_seconds=180,  # Illustrative only.
    )
    return pending_challenge_response(pending.public_id)


def complete_mfa(pending_id, proof, request_context):
    pending = pending_store.load_and_reserve_atomically(pending_id)
    if pending is None or pending.is_expired:
        return generic_rejection()

    mfa_limits.require_admission(pending.account_id, request_context)
    evidence = mfa_verifier.verify_registered_factor(
        account_id=pending.account_id,
        allowed_methods=pending.allowed_methods,
        proof=proof,
        challenge_context=pending,
    )
    if not evidence.success:
        pending_store.record_failure_and_release_atomically(pending)
        return generic_rejection()

    # Atomic consume/commit so neither proof nor pending state can be reused.
    pending_store.complete_one_time_atomically(pending, evidence)
    account_policy.require_eligible_for_auth_id(pending.account_id)
    return session_service.create_fully_authenticated_session(
        pending.account_id, evidence, rotate_identifier=True
    )
```

**Do not copy this pseudocode and assume it is secure**:

- The functions/services invoked are hypothetical interfaces; the snippet does not run standalone.
- A real system must ensure that **consuming the pending state and issuing the session** cannot race with password changes, MFA factor revocation, or account locking. If commit succeeds but session creation fails, retry and idempotency semantics must be clearly defined.
- If the password verifier uses Argon2id, some stored hashes may have older `m,t,p` values; the profile must be checked before running the KDF. For bcrypt/scrypt/PBKDF2, dispatch to the appropriate verifier for the format.
- If an account does not require MFA by policy, the single-factor flow must be handled explicitly **rather than pretending** pending MFA is always mandatory.
- `mfa_verifier` must verify the actual protocol of a registered factor; never accept `evidence.success` supplied directly by the client.
- All infrastructure exceptions, timeouts, and rate limits must be classified separately; never conflate them with invalid user input.

## 8. Specifically for TOTP: A Correct Code Still Needs Replay Protection

**TOTP** (*Time-based One-Time Password*) generates short codes from a secret seed and time intervals. TOTP is popular because it is easy to use, but it **does not provide origin-binding phishing resistance**: an adversary can trick a user into entering the code and relay it immediately before it expires.

A properly designed TOTP verifier must:

1. Generate a **unique seed per authenticator** and bind it only after appropriate user authentication.
2. Protect the seed with secrets management/encryption at rest and strict access controls; never log or export seeds to analytics.
3. Verify codes within a **narrow time window** appropriate for clock skew, with drift monitoring.
4. Limit **attempt counts for short codes**, since a few digits do not provide enough entropy for unlimited guessing.
5. **Prevent replay:** for time-steps already accepted for an account/authenticator, do not accept the same proof again within policy bounds. This state must be updated atomically under concurrent requests.
6. Bind each TOTP verification to the **pending login** of the right account and flow, rather than letting a code from account A complete a pending login for account B.

```text
TOTP authenticator secret
       + time
       -> short code
       -> user enters code for pending login
       -> verifier validates and locks the accepted time-step
       -> pending login is consumed
```

**Never verify a TOTP code by logging the expected code and comparing manually.** Use a vetted HOTP/TOTP library and a state primitive storing the **last accepted step/used step** as required for replay prevention. If a `±1` time-step tolerance is accepted, the logic must identify **which exact step matched** to record it accurately, rather than blindly storing `now`.

### TOTP, SMS, and Push Differ in Risk

A TOTP seed and an SMS OTP must not be treated as the same container. SMS relies on telecom infrastructure and control of the phone number; push relies on the device/app and confirmation UX. For push, **number matching, origin/transaction context, and spam limits** help reduce MFA fatigue, though they do not automatically provide origin-binding guarantees equivalent to WebAuthn.

## 9. With FIDO2/WebAuthn: Verify Cryptographic Proof, Not a Manually Typed Code

A WebAuthn flow can look like this:

```text
Server generates random challenge for account/session
    |
Browser calls WebAuthn API under a valid origin
    |
Authenticator uses private key to produce assertion for RP/challenge
    |
Server receives assertion
    |
Verifier checks challenge, origin, RP ID hash, signature,
credential ID, and flags/user verification per policy
    |
Challenge is consumed, completing the factor per policy
```

The server stores the credential's **public key and metadata**; it does not need to store the authenticator's private key. This differs from TOTP, where the server needs a **shared secret** to verify codes.

Key controls to enforce:

- **Random, single-use challenge with TTL**, bound to the intended session/account.
- Only accept approved **origins and relying-party IDs**; never trust a client-claimed origin.
- Verify the signature using the **public key matching the registered credential** for the right account.
- Evaluate **user presence (UP)** and **user verification (UV)** according to the required assurance level; do not assume every assertion includes UV.
- Update metadata/counters per library rules and authenticator type; **a counter of 0 does not automatically prove cloning** across passkey ecosystems.
- Treat adding/removing credentials as sensitive operations requiring appropriate authentication and audit logging.

Use a maintained WebAuthn/FIDO2 library; do not roll your own parser for CBOR, `clientDataJSON`, `authenticatorData`, or cryptographic signatures from short snippets.

## 10. Per-Stage Rate Limiting and Lockout

Password and MFA are two separate gates, so **attempt limits must be separate yet coordinated by policy**:

| Stage | Limits to Consider | Notes |
| --- | --- | --- |
| **Password** | Per account, network source, device, risk signals; KDF concurrency. | Hard lockouts are easily abused for account-targeted DoS. |
| **Pending login** | New flows created, concurrent flows, TTL, replay prevention. | Do not issue unlimited pending challenges after repeated correct passwords. |
| **TOTP/SMS** | Code guesses per window, per account and pending flow; OTP resend retries. | Short codes require attempt limits even when a bot rotates across many IPs. |
| **Push** | Rejected push requests/approvals, notification rate limits. | Mitigates MFA fatigue and notification spamming. |
| **WebAuthn** | Request quotas, challenges, credential enumeration, assertion size. | Prevents DoS and misuse even though the protocol does not rely on six-digit codes. |
| **Recovery** | Backup codes, reset emails, manual support, and factor changes. | Weak fallbacks must not become a bypass around the whole policy. |

**Do not blindly increment the password failure counter on every error.** For instance, a DB timeout, parser failure, unreadable TOTP seed, or transient SMS provider outage does not prove the password was wrong. Likewise, MFA counters should not automatically penalize a proof **that has not even been parsed/evaluated by the verifier** in a way that locks out legitimate users unnecessarily; clearly define error categories and enforce input/rate limits at the edge.

### State Must Be Safe Across Multiple Instances

If two concurrent requests submit the same OTP for a time-step or the same pending ID, at most one request may consume it successfully. Use transactions/CAS/atomic primitives on shared state to record the **used challenge** or **last accepted step** and prevent issuing two sessions from a single-use proof, depending on the protocol.

Do not hold a DB lock on the account across an expensive Argon2id computation if a short reservation and proper state update can be used instead. However, splitting transactions must not break the consistency of the authentication decision.

## 11. Enrollment, Factor Changes, and Preventing MFA Bypass

**Enrolling a new factor** is a highly sensitive action: if an adversary holding only a stolen session can add their own device, they can take over the account permanently without needing the old MFA factor.

An enrollment flow typically requires:

1. The user is sufficiently authenticated and performs **reauthentication/step-up** where appropriate.
2. Select allowed factors per policy; never let the client directly set `mfa_enabled=true` or inject arbitrary shared secrets.
3. Generate or initiate authenticator registration through a secure flow; TOTP seeds/credential challenges are only exposed over appropriate channels.
4. **Prove control of the new factor** (e.g., verify a test TOTP code or complete a WebAuthn registration ceremony).
5. **Commit factor state** and emit secure audit logs; notify existing trusted channels of the change.
6. Issue or update **recovery options** per policy; do not allow disabling MFA silently without leaving an appropriate fallback or recovery policy.

When replacing factors, control **removal of old factors**. Simply knowing the password is not necessarily enough to delete a registered security key, especially when policy mandates two factors. Changing recovery email/phone numbers must also be treated as high-risk.

### "Remember This Device" Is Not Permanent MFA Removal

Some applications reduce MFA prompt frequency on trusted devices. If used:

- Use a **random, protected device token with a TTL**, bound to the user and device/session by design.
- Allow revocation upon password change, elevated risk, lost device, or MFA changes.
- Never trust a client-sent boolean like `remembered=true`, unprotected `localStorage`, or a `User-Agent` string alone.
- Never let a "remembered device" bypass step-up requirements for sensitive operations.

Policies reducing MFA frequency must be evaluated against the required assurance level and service characteristics; "entered MFA once years ago" is not valid current evidence.

## 12. When Users Forget Passwords or Lose MFA

Account recovery is a **frequently targeted bypass path**. If an email link can both reset the password and strip all MFA factors, compromising the mailbox alone is enough to take over the account, regardless of how strong normal login is.

| Scenario | Recovery Path to Consider | Key Defenses |
| --- | --- | --- |
| Forgot password, backup authenticator available | Reset password per recovery policy, optionally requiring an independent factor. | Random token, TTL, single-use, scoped; hash new password with a fresh salt. |
| Knows password, lost MFA device | Use another authenticator/backup code or appropriate proofing. | Do not allow password alone to remove MFA. |
| Lost both password and MFA | Recovery workflow with stronger evidence/verification. | Avoid relying only on public personal data or a newly changed email. |
| Recovery code already used | Reject reuse; allow generating a new set via valid workflow. | Atomic consumption and rate limiting. |
| Account suspected of compromise | Verify ownership, manage sessions, and replace factors under strict control. | Prevent someone holding a stolen session from resetting every factor. |

**Recovery codes** generated by a CSPRNG with high entropy and single-use semantics follow different storage/verification rules than user-chosen passwords. Never store codes in plaintext or write them to logs. If using an HMAC/digest for high-entropy tokens, still bind **account, purpose, TTL, and used state**; never use that fast digest as a password hash.

User notifications for password/MFA changes or recovery usage should go over **trusted channels and contain no secrets**. Do not allow unverified recovery requests to arbitrarily lock out an account or revoke all of a victim's sessions.

## 13. Relationship to Password Changes and Hash Upgrades

A system may upgrade from bcrypt/PBKDF2 to Argon2id or increase work factors over time. MFA **does not** alter password verification principles:

1. When the user enters a password, the verifier reads the stored hash record (`algorithm/version/salt/cost`).
2. After the password matches, the system may determine that the record needs a **rehash**; however, replacing hashes/credentials must follow policy and valid authentication state.
3. For flows requiring MFA, login is only complete **after valid MFA**; rehashing can be performed after full authentication using CAS/version checks to avoid overwriting concurrent changes.
4. Generate the new record using a **fresh random salt and current KDF settings**. Do not edit parameters on an old hash string, and do not re-hash an old digest as if it were the raw password.
5. If a password is identified as breached, require a password change and review sessions/risk. **Passing MFA does not make a compromised password safe to reuse.**

### Changing Passwords Within an Authenticated Session

Changing a password is a sensitive operation and may require **reauthentication/step-up** even if the current session previously completed MFA. After committing, consider revoking other sessions/refresh tokens, invalidating remember-device tokens, and sending change notifications. Never disable MFA automatically to "make logging in easier" after a password change.

### Resetting a Password via Recovery

A password reset token **is not equivalent to an MFA-completed session**. After the user chooses a new password and the system stores it with a proper KDF, application access and factor-modification privileges must be decided separately. In many cases, the user should sign in again and complete MFA normally.

## 14. Sessions, Tokens, and Post-MFA Assurance Levels

A dangerous bug is setting `is_authenticated=true` immediately after the password matches while the frontend merely **displays** an OTP screen. If backend data APIs rely on that boolean, an attacker can skip the MFA screen and call APIs directly.

Instead, session state must explicitly distinguish:

```text
Anonymous
  -> PasswordVerifiedPendingMFA   (very limited permissions)
  -> FullyAuthenticated           (policy-permitted access, MFA completed)
  -> StepUpAuthenticated          (time-bound permission for sensitive actions)
```

Server-side middleware and authorization must verify the **actual authentication level and factor freshness**, rather than trusting a UI flag. Endpoints to change email, modify MFA, generate recovery codes, manage billing, or view sensitive data may require dedicated step-up.

### Boundaries to Maintain

- **Rotate the session identifier** when transitioning from pre-auth/pending to fully authenticated to mitigate session fixation.
- **Protect cookies** with `Secure`, `HttpOnly`, and appropriate `SameSite`; enforce CSRF defenses on cookie-backed endpoints and verify permissions server-side.
- **Never log or leak** JWTs/refresh tokens, passwords, TOTP codes, or sensitive FIDO challenges into URLs, logs, or analytics.
- **Session revocation** upon lost device, password/MFA change, or compromise signals; exact policies depend on risk level.
- **Step-up freshness** is measured from the recent verification time of the required factor, not from account registration time or a "remembered device" cookie.
- **Never grant permissions from client hints** such as client-supplied `amr=["mfa"]`; if token claims are used, they must be issued by a trusted server/identity provider with verified signatures, audience, issuer, and expiry.

## 15. Security and Privacy Monitoring

The system must log events needed to detect brute force, MFA fatigue, anomalous enrollment, and recovery abuse **without collecting secrets**:

| Event | What to Log | Strictly Avoid |
| --- | --- | --- |
| `password_verify_failed` | Event code, request ID, rate-limit/source bucket, timestamp. | Candidate password, full password hash record. |
| `mfa_challenge_issued` | Method type, policy version, aggregate flow counts. | TOTP seed, OTP, private key, secret challenge/token. |
| `mfa_verify_failed` | Outcome, bucketed attempt count, timestamp. | OTP code, raw assertion containing unnecessary data, session token. |
| `mfa_factor_added_or_removed` | Factor type, controlled internal account ID, event code. | Seed, backup codes, secret provisioning QR data. |
| `recovery_completed` | Recovery type, timestamp, session revocation status. | Reset token, recovery code, new password. |
| `session_step_up_completed` | Method/freshness per policy, event code. | Cookie, access token, raw authentication proof. |

Minimize unnecessary PII storage, restrict read access to logs/traces, enforce retention limits, and ensure middleware/gateways/APMs **do not auto-capture request bodies**. Do not treat masking inputs with `type="password"` on the frontend as proof that passwords never enter logs.

### Operational Metrics

- Password verification success/failure rates and KDF cost (p95/p99 latency, peak RAM/CPU, concurrency).
- MFA completion, rejection, timeout, and replay rates, broken down by factor type.
- MFA push fatigue events, high-attempt OTP events, and targeted accounts.
- Recovery/factor-change rates, factor enrollment failures, and sessions revoked post-incident.
- Rate-limit/step-up false positive rates, added latency, and user groups encountering accessibility issues.

Emit only **aggregate** metrics; avoid labels containing usernames, emails, OTPs, or password/hash values; if account correlation is needed, use access-controlled internal IDs.

## 16. Common Mistakes

| Mistake | Why Is It Dangerous? | Correct Approach |
| --- | --- | --- |
| "We have MFA, so `SHA-256(password)` is enough." | On DB leak, fast hashes are cracked offline; MFA does not raise that attack cost. | Use proper Argon2id/scrypt/bcrypt/PBKDF2 with unique salts and vetted costs. |
| Treating password + two security questions as MFA. | Both can be knowledge factors. | Require factors from independent categories or a qualifying multi-factor authenticator. |
| Treating email OTP as a strong independent factor in all contexts. | Email may share the compromised session/device and is not phishing-resistant. | Evaluate the channel and assurance level; prefer phishing-resistant factors where possible. |
| Issuing a full access token right after password match. | Clients can bypass the MFA step and call APIs directly. | Issue only a minimal-privilege pending state; issue full session after all proofs pass. |
| Allowing the same TOTP code to be used multiple times in a window. | Leaked OTPs can be replayed. | Atomically store the accepted time-step and bind it to the pending flow. |
| Skipping MFA rate limits because password attempts are limited. | An attacker with a valid password can brute-force OTPs. | Enforce separate limits on MFA, pending attempts, accounts, and sources. |
| Accepting `mfa_verified=true` from a client request. | Client can self-escalate privileges. | Verify proof server-side against registered factors using a dedicated verifier. |
| Rolling custom WebAuthn validation based only on a JS-returned token. | Misses challenge, origin/RP ID, signature, and user verification checks. | Use a vetted library and enforce protocol checks. |
| Allowing MFA changes/removal with only a password in an active session. | A compromised password/session suffices to establish a bypass. | Enforce reauthentication/step-up, change notifications, and strong recovery policies. |
| Implementing unlimited, non-revocable "remember device" tokens. | Stolen devices/tokens bypass MFA indefinitely. | Use TTL-bound, revocable, bound tokens with risk evaluation. |
| Leaving `pending_id` reusable indefinitely after OTP submission. | Relaying or replaying the flow mints multiple unauthorized sessions. | Make pending states/challenges single-use, atomically consumed, and race-safe. |
| Treating MFA as protection against an already-occurred session hijack. | Stolen session tokens bypass the login flow. | Protect sessions/tokens and enforce step-up for sensitive actions. |
| Writing passwords, TOTP seeds, or backup codes to debug logs. | Direct secret exposure enabling account takeover. | Log only allowlisted metadata and audit telemetry SDKs. |

## 17. Practice Scenarios

**Scenario A — The hash database is stolen, and the system has SMS MFA.** The engineering team concludes SHA-256 password hashes do not need fixing because adversaries still lack SMS.

*Analysis:* A SQL/DB leak allows offline password guessing without touching SMS. Passwords may be reused on other services. Migrate password hashing to a proper KDF with salts/costs while maintaining MFA.

**Scenario B — Two separate APIs, backend issues a JWT in step one.** The UI asks for an OTP, but the `/login/password` response already contains a full access token.

*Analysis:* OTP is merely a UI barrier. Pre-MFA tokens must be strictly scoped or no access token issued at all; the backend must check auth state on every endpoint.

**Scenario C — A user enters a TOTP code on a phishing page.** The fake site relays the password and OTP to the real service immediately.

*Analysis:* TOTP adds a layer of defense but does not stop real-time relays. Prefer WebAuthn/FIDO2 with origin-binding for sensitive accounts, while still securing sessions and recovery.

**Scenario D — A user receives 30 push approvals in a few minutes.** The system does not limit how often confirmation requests can be sent.

*Analysis:* This may be MFA fatigue. Limit challenge frequency, use number matching/context, alert the user, and allow reporting suspicious prompts. If the password is compromised, handle password risk per policy.

**Scenario E — Two concurrent requests submit the same OTP.** Both validate the OTP in the same time-step and mint two sessions.

*Analysis:* Local memory or setting `used=true` after creating the session causes a race condition. Persist the accepted step / consume the challenge atomically before granting access.

**Scenario F — A user loses their MFA phone.** A support agent suggests disabling MFA after hearing their name, date of birth, and password.

*Analysis:* Personal info can be leaked; even a valid password does not prove authority to remove a factor. Use recovery codes/backup authenticators or approved proofing with audits and anti-social-engineering controls.

**Scenario G — WebAuthn registration without origin verification.** The backend receives client data and saves the credential ID without verifying the ceremony/challenge.

*Analysis:* Missing bindings allow registering factors for the wrong account/origin. Always use a compliant WebAuthn registration verifier and strong authentication before adding credentials.

**Scenario H — System upgrades PBKDF2 to Argon2id on login.** The password matches, and the app rehashes and updates the DB before MFA completes; concurrently, the user changes their password in another session.

*Analysis:* Rehashing needs CAS/version checks to avoid overwriting the new password; rehashing timing must follow assurance-level policy. **A password match does not mean the login session has completed MFA.**

### Required Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Wrong password, even with valid/forged OTP | Neither valid pending state nor full session is issued. |
| Valid password, MFA incomplete | Only minimal-privilege pending state exists. |
| Valid MFA, matching account's pending state, unexpired | Session issued after full policy checks pass. |
| Expired or already-consumed pending state | Rejected; no session issued from stale pending state. |
| Valid OTP belonging to a different account | Rejected without disclosing the other account's enrollment. |
| Replayed TOTP within the same time-step | Rejected per anti-replay policy, including concurrent requests. |
| MFA infrastructure error or timeout | Never treated as valid proof; fails closed with internal error logging. |
| Repeated short-code guesses across many IPs | MFA limiters per account/flow and source take effect. |
| Accessing data API with pre-MFA token | Rejected even if the UI hides those endpoints. |
| Adding/removing a factor without step-up | Rejected; enrollment unchanged. |
| WebAuthn assertion with wrong origin, RP ID, challenge, or signature | Rejected by verifier; no session issued. |
| Legacy password hash still permitted | Verified with stored salt/cost; conditionally rehashed at proper privilege level. |
| Lost MFA and already-used recovery code | Replay rejected; requires valid backup flow. |
| Client sends forged `mfa_verified=true` | Backend ignores it; authentication state unchanged. |
| After password change or authenticator lock | Sessions/tokens and trusted devices handled per revocation policy. |
| Logs, APM, and error trackers | Contain no passwords, OTPs, seeds, backup codes, or full hashes. |

## 18. Password + MFA Implementation Checklist

- [ ] Store passwords with appropriate Argon2id/scrypt/bcrypt/PBKDF2, unique salts, and benchmarked work factors; never store plaintext or fast digests.
- [ ] Distinguish password-only, password + independent factor, and multi-factor cryptographic/passwordless authenticators.
- [ ] Prioritize phishing-resistant MFA such as FIDO2/WebAuthn for sensitive accounts where feasible.
- [ ] Never issue a full session/access token when the password succeeds but MFA is unverified.
- [ ] Bind pending MFA state to account, method, challenge, TTL, and source/context per policy with minimal privileges.
- [ ] Verify proofs with real libraries/protocols; never trust client-supplied booleans.
- [ ] Enforce replay protection and atomic handling for pending states, TOTP time-steps, and recovery codes/challenges.
- [ ] Rate-limit password, OTP, push, and recovery attempts; enforce CPU/RAM budgets for KDFs.
- [ ] Prevent account enumeration and response side channels; classify internal errors separately.
- [ ] Use a WebAuthn verifier validating challenge, origin, RP ID, signature, credential ID, and UV/UP per policy.
- [ ] Require appropriate reauthentication/step-up for enrollment and factor changes/removals; verify control of the new factor.
- [ ] Provision recovery codes/backup authenticators early, protecting against social engineering and email/SIM takeover.
- [ ] Avoid unbounded remember-device exemptions; enforce TTLs, revocation, and risk controls.
- [ ] Enforce version/CAS checks, session revocation, and secure notifications on password changes, resets, and rehashes.
- [ ] Log safe metadata only; strictly never log passwords, full hash records, OTPs, seeds, cookies, or recovery codes.
- [ ] Test MFA bypass via direct API calls, replay, races, phishing, legacy accounts, and factor recovery.

## 19. Conclusion

**Passwords and MFA complement each other but do not replace each other.** A strong password KDF with salts and appropriate parameters mitigates the risk when a **password hash database is leaked**; MFA mitigates the risk when **knowing only the password is enough to compromise an account**. Some MFA forms like TOTP/SMS remain vulnerable to phishing or relays, whereas FIDO2/WebAuthn is designed to bind proofs to the relying party and resist phishing better.

A trustworthy system must protect the **entire lifecycle**: creating and storing password hashes, rate-limiting online attempts, verifying the second factor genuinely on the server, issuing sessions only after all factors pass, protecting tokens/sessions, changing authenticators, and recovering accounts securely. Only when these boundaries align do password hashing and MFA fulfill their roles as two defensive layers of the same authentication architecture.

### References

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator types, authentication assurance levels, multi-factor authentication, and session management.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA methods, protecting enrollment, and recovery.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication, error messages, and login policies.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, and choosing between Argon2id, bcrypt, scrypt, and PBKDF2.
- W3C, [Web Authentication: WebAuthn](https://www.w3.org/TR/webauthn-3/) — public-key credentials, relying parties, challenges, origins, and user verification.
- RFC 6238, [TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238) — algorithm and timing/anti-reuse requirements for OTPs.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session ID protection, cookies, session fixation, and session lifecycle.