# Cost for Password Reset

**Chapter:** Work factor  
**Topic:** Cost for reset  
**Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing risks; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning cost, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Analyze the **computational cost of each step** in the forgot-password workflow, reset-token verification, and setting a new password.
2. Explain why a new password requires a password KDF with the **current work factor**, while a sufficiently strong random recovery token can be stored as a fast digest.
3. Estimate the impact of Argon2id, scrypt, bcrypt, and PBKDF2 on **CPU, memory, latency, throughput, and concurrency** in the reset flow.
4. Design attempt limits, load throttling, and single-use mechanisms to avoid turning the reset endpoint into a denial-of-service or account-takeover vector.
5. Build a process to upgrade password hashes during reset, log security events safely, and test race conditions.

## 1. Which Costs Are Involved in "Cost for Reset"?

**Password reset** is the process of giving an account owner a way to set a new password when they can no longer use their old one, or when the system forces a change after an incident. The workflow typically consists of two distinct stages:

1. **Recovery request:** receive the request, determine the appropriate recovery flow, generate a random token/confirmation code, store a token verifier, and send instructions through a registered channel.
2. **Recovery completion:** verify the token or recovery proof, check account status, process the new password with a password KDF, replace the old password hash, and revoke necessary access privileges.

Here the word **cost** spans at least four layers:

| Cost layer | Source | Optimize for |
| --- | --- | --- |
| **Password KDF cost** | Hashing the new password with Argon2id/scrypt/bcrypt/PBKDF2 | Increasing offline guessing cost while preserving legitimate auth performance |
| **Token verification cost** | Checking the random token and expiration / single-use state | Accurate, fast verification without wasting KDF work |
| **System cost** | Database, Redis, mail queue, KMS/secret manager, logs, memory, and network | Availability and load capacity |
| **Security / operational cost** | Anti-abuse, concurrency locks, account support, incident response | Avoiding account-takeover paths or DoS vectors |

**Core principle:** resetting a password is no excuse to use a fast hash for the new password, yet it is also **not** a reason to run Argon2id before checking whether a reset token is valid. Each secret has its own origin and threat model.

## 2. Separating User Passwords from Random Reset Tokens

A **human-chosen password** typically has lower entropy than a random string of the same length; adversaries can try dictionary words, common patterns, or breached datasets. When a password hash database is exposed, attackers can test candidates offline. A password KDF is intentionally expensive to reduce the efficiency of bulk guessing.

A **CSPRNG-generated reset token** can have very high entropy—for instance, 32 random bytes corresponding to **256 bits of entropy** before URL-safe encoding. There is no practical dictionary to prioritize like user passwords. For a properly generated token, storing `SHA-256(token)` in the database is viable: even if the DB is exposed, finding the original token from a 256-bit random digest remains infeasible in practice. There is no need to apply a resource-heavy password KDF merely to hash this kind of token.

| Secret handled | Generation source | Typical storage / verification | Rationale |
| --- | --- | --- | --- |
| New password | User or password manager | Argon2id with unique salt and suitable parameters; or another properly chosen KDF | Slows offline guessing speed |
| Long, random reset token | Backend CSPRNG | Store SHA-256 digest only (or appropriate keyed token verifier), short expiration, single-use | High-entropy token; fast lookup/verification |
| Short numeric OTP | Authentication server | Protect separately with strict attempt limits, short TTL, and suitable verifier mechanism | Never treat a short code as a 256-bit secret; a plain fast digest is insufficient if DB leaks |
| Password hash salt | KDF library / CSPRNG | Stored with hash and parameters | Salt is not secret; prevents reusing precomputed results |
| Pepper (if any) | System secret | Secret manager/KMS/HSM, outside database | Adds a defense boundary when only DB is exposed |

**Note:** a long random token and a six-digit OTP are two different models. Do not mechanically apply the conclusion "SHA-256 is enough for a 256-bit reset token" to all recovery codes. For recovery tokens, pay close attention to delivery channels, expiration, single-use enforcement, and attempt limits.

## 3. When Does the Work Factor Apply?

The work factor is the configuration that makes password derivation/verification consume a defined amount of work. It **must be applied when hashing the new password**, even when that password arrives through a reset flow.

| Reset step | Needs password KDF? | Explanation |
| --- | --- | --- |
| User clicks "Forgot password" | **No** | Only intake the request, rate-limit, and prepare the recovery token |
| Generate 256-bit reset token | **No** | Use CSPRNG, store appropriate digest/token verifier |
| Verify reset token | **Normally no** | Look up digest, check expiration, state, and account binding |
| Validate new password policy | **Not yet** | Check length, validity, and breached-password lists per policy |
| Compute new password hash | **Yes** | Run Argon2id or selected KDF with fresh salt and current work factor |
| Optional check if new password matches old password | **Possibly** | If policy requires comparing against old hashes, each extra verification consumes resources |
| Write hash and consume token | **No extra KDF once hash is computed** | Use a transaction/atomic condition for consistent update |
| Revoke old sessions and refresh tokens | **No** | Handled by session/token management, independent of KDF |

Do not require users to recall their **old password** in a forgot-password flow already authenticated by a trustworthy reset token; this differs from an **in-session password change**, which typically requires re-verifying the current password or step-up authentication. If an organization mandates extra verification, clearly define the accepted channels and proofs.

## 4. Why Not Lower the Work Factor Specifically for Reset?

A common design flaw is storing a post-reset password hash with lower parameters than registration: "Reset should be faster because the user is already waiting on email." The result is that some accounts hold weaker password verifiers than the rest if the DB leaks.

Example:

```text
Normal registration:
  Argon2id(memory_cost = M, time_cost = T, parallelism = P)

Password reset (WRONG design):
  Argon2id(memory_cost = M/8, time_cost = 1, parallelism = P)
  because of wanting the reset API to run fast
```

If hashes are stored at a lower cost, an **offline** attacker can target those records to save resources. This is especially dangerous when the reset flow creates an untracked cohort of weak hashes.

**Right policy:** every path that **creates a new password** uses the same current KDF policy or an approved equivalent strong policy. When parameters are upgraded, a reset is an opportunity to generate a new hash with the new configuration and a fresh salt. You do not need to verify the old password to "upgrade" during a valid reset: the user's newly supplied password is hashed directly.

To speed up resets, optimize the non-KDF parts (token lookup, mail queue, resource bounds, safe caching) and re-benchmark the KDF config instead of arbitrarily weakening hash strength on a single endpoint.

## 5. Comparing Costs of Argon2id, bcrypt, scrypt, and PBKDF2 on Reset

| Algorithm | Work factor configuration | Primary resource | Considerations in the reset flow |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | CPU and working memory | Pick appropriate RAM/concurrency; library generates salt; parameters stored in hash |
| **scrypt** | `N`/`n`, `r`, `p` | CPU, memory, and memory bandwidth | Load-test per parameters and library; limit concurrent hashes |
| **bcrypt** | `cost` (logarithmic scale) | CPU, relatively less memory than memory-hard KDFs | Many implementations have a **72-byte** input limit; never truncate silently |
| **PBKDF2-HMAC** | `iterations` count, HMAC function | Primarily CPU | Tune iteration count per current guidance; not memory-hard like Argon2id/scrypt |
| **Direct SHA-256** | No password work factor | Very fast | **Never use to store passwords**, even with salt; usable for sufficiently random tokens |

Values like bcrypt `cost=12`, Argon2id `time_cost=3`, and PBKDF2 `iterations=600000` **cannot be compared numerically**. They are parameters for distinct algorithms with different CPU/memory profiles.

An illustrative Argon2id config is `m=65536 KiB` (64 MiB), `t=3`, `p=1`. This is included to illustrate resource calculations, **not as a hard recommendation**. Cross-check current guidance and benchmark on deployment hardware before adopting.

## 6. Calculating Resource Costs and Capacity for Reset

Suppose a server uses Argon2id with roughly **64 MiB of working memory per hash** and permits 30 concurrent reset completions:

```text
Approx KDF RAM = concurrency × memory_cost
               = 30 × 64 MiB
               = 1,920 MiB ≈ 1.875 GiB

Actual RAM also needs room for:
  - application process and runtime
  - HTTP request bodies / serialization
  - database connections, queues, caches, and OS
  - KDF library overhead and safety margin
```

The figure above is **not a benchmark result** and does not guarantee 30 hashes always run smoothly. CPU, memory bandwidth, container limits, and other login traffic also consume resources.

A simple throughput estimate can use Little's Law:

```text
Average active hashes ≈
    accepted hash rate (ops/sec) ×
    single hash duration (sec)
```

For example, if the server accepts an average of 8 hashes/sec and each takes 0.25 seconds under measured conditions, an average of around 2 operations run concurrently. However, **peak load can far exceed the average**; during automated request bursts, bounded queues/concurrency caps and active load shedding are necessary.

Set `max_concurrent_kdf` against the **whole service's** budget, because login, registration, password change, and reset may all invoke the same library on the same host. If each endpoint independently allows 30 operations, total execution can vastly exceed 30.

### Metrics to Measure

- p50/p95/p99 of **new-password hashing time**, isolated from email delivery and DB transactions.
- CPU, peak RSS/memory, memory/GC wait time, active and queued KDF counts.
- Incoming reset requests, valid token ratio, rate-limit hit count.
- End-to-end flow latency from request to reset completion, excluding mail-delivery latency.
- Timeouts, OOM errors, expired tokens, and concurrent reset events.

Do not conclude "attackers are 10x slower" from raising server latency 10x: an adversary's GPU/ASIC setup, memory bandwidth, and parallel optimizations can differ. Benchmarks help **pick suitable costs for the server**; threat modeling evaluates offline guessing resistance.

## 7. Designing the Reset Flow to Run the KDF Only When Needed

```mermaid
flowchart TD
    A["User requests reset"] --> B["Rate limit; generic response"]
    B --> C["Generate random token and store digest + TTL"]
    C --> D["Send instructions over verified channel"]
    D --> E["User submits token and new password"]
    E --> F["Enforce size limits, verify token, expiration, and status"]
    F --> G{"Token valid and unused?"}
    G -->|No| H["Generic rejection; skip password KDF"]
    G -->|Yes| I["Throttle load; claim token to prevent concurrent processing"]
    I --> J["Validate new password policy"]
    J --> K["Hash new password with current KDF + fresh salt"]
    K --> L["Transaction: verify claim; save hash; consume token; revoke old privileges"]
    L --> M["Send password-changed notification; monitor event"]
```

### Stage A — Request Intake

The `POST /forgot-password` endpoint must respond consistently so attackers cannot learn whether an address has an account. Rate-limit across multiple dimensions such as account, IP/source, device, and anomaly signals; never allow unbounded bulk recovery emails.

Generate tokens with a CSPRNG, high entropy, and short expiration. Store the **digest**, account, expiration timestamp, and single-use status in an appropriate data store. Deliver the token via a verified channel; never write plaintext tokens to logs, analytics, crash reports, or traces.

### Stage B — Submitting the Token and New Password

Before running the password KDF:

1. Bound HTTP body, lengths, and input formats to prevent huge allocations.
2. Compute the token digest and look up the record; validate intended purpose, account owner, expiration, consumed state, permissions, and account status.
3. Apply rate limits to both wrong token guesses and repeated submissions of the same token.
4. If multiple valid requests arrive with the **same token**, use a claim/reservation state or appropriate lock so one token cannot trigger endless concurrent KDF calls.
5. Validate the new password against policy (length, breached-password list, no silent truncation) before starting the hash.

An attacker holding only random invalid tokens **must not** be able to use the reset endpoint as a free service running thousands of Argon2id calls.

### Stage C — Committing the Change

The new hash must use a **unique salt** and current work factor parameters. Saving the password hash, marking the token consumed, incrementing the auth version, and recording session-revocation events should be coordinated with transactions and proper synchronization.

Avoid holding database transactions/row locks across Argon2id execution when a safer design is feasible; long locks increase lock contention and reduce throughput. A workflow can **short-lease claim the token**, compute the hash outside the transaction, and then commit after re-verifying the claim and account state.

If the KDF fails or the worker crashes, the claim must expire or be safely released so the user can retry. Once committed, the token must become **unusable a second time**, even under request races.

## 8. Reset Tokens Are Not Passwords: Python Example

The following example illustrates the cryptographic operations. It **does not** replace controllers, transactions, request limits, mailers, or identity verification policies in a real application.

```python
import hashlib
import hmac
import secrets
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

# Illustrative values: benchmark on deployment hardware before finalizing.
password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def issue_reset_token() -> tuple[str, bytes]:
    # token_urlsafe(32) draws 32 random bytes before encoding.
    token = secrets.token_urlsafe(32)
    # Only the digest is stored in the DB; plaintext is sent to the account owner.
    digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, digest

def matches_token(candidate: str, stored_digest: bytes) -> bool:
    # This is only a digest comparison; the system must also check expiration,
    # status, purpose, and permissions of the token.
    try:
        digest = hashlib.sha256(candidate.encode("ascii")).digest()
    except (UnicodeEncodeError, AttributeError):
        return False
    return hmac.compare_digest(digest, stored_digest)

def hash_new_password(new_password: str) -> str:
    # Input must pass length, Unicode, and breached-password policy checks
    # at the application layer before calling this function.
    # The library generates a random salt for the new hash creation.
    return password_hasher.hash(new_password)

def verify_account_password(candidate: str, encoded_hash: str) -> bool:
    try:
        return password_hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False
```

The output from `issue_reset_token()` must be handled separately: **store only the digest**, and send the raw token over the recovery channel. If the token is placed in a URL, avoid leaking query strings containing the token into access logs, analytics, third parties, or `Referer` headers; enforce an appropriate referrer policy, keep third-party assets off the reset page, and handle tokens carefully on the client.

If a system uses a **short OTP code**, it needs a verifier and attempt limits suited to a small code space; do not reuse this digest-storage pattern and assume protection equivalent to a 256-bit token.

### Controlled Reset-Completion Pseudocode

```text
finish_reset(token, proposed_password):
    reject_if_body_too_large()
    apply_rate_limit_and_abuse_controls()

    record = find_reset_record_by_digest(SHA256(token))
    require(record exists, not expired, not consumed, correct purpose)
    require(account active and eligible for password reset)
    check_password_policy(proposed_password)

    claim = atomically_claim_token(record, lease_ttl)
    require(claim succeeded)

    try:
        acquire_bounded_kdf_capacity()
        new_hash = password_kdf.hash(proposed_password)
        release_kdf_capacity()

        transaction:
            require(claim is still valid and account eligible)
            update_password_hash_with_new_salt_and_policy(account, new_hash)
            consume_token_atomically(record, claim)
            revoke_sessions_and_refresh_tokens_or_record_outbox(account)
            increment_auth_version(account)
            commit
    finally:
        release_kdf_capacity_if_held()
        release_or_expire_unused_claim_safely()

    enqueue_security_notification_without_secrets()
```

This is an architectural model, **not runnable code**. Clarify exact step ordering and atomicity guarantees for your database engine. Specifically, if sessions/tokens live in a separate store from the DB, use an outbox or acknowledged revocation mechanism; never claim all sessions are revoked while workers in another service have not processed it yet.

## 9. Race Conditions and Token Reuse Scenarios

### Two Tabs Submit the Same Token

A user might click confirm in two tabs; an attacker might also replay an observed token. If both requests pass initial checks and both run the KDF, the system wastes resources and risks overwriting hashes in an unpredictable order.

**Design requirement:** a token may only be claimed/consumed once atomically. The losing request should stop **before the KDF if possible**. The final commit must re-verify a valid claim, token state, and account state.

### KDF Completes but Transaction Commit Fails

The new password has been hashed, yet the DB was not updated. Never report success. Release resources, log a secret-free error, and allow retrying per claim/TTL rules. Never cache the temporary hash in logs or queues to "reuse faster."

### Token Expires While KDF Is Running

If policy mandates the token remain valid at commit time, the final transaction must re-check expiration. Document these semantics clearly because a token could be near expiration when the user clicks submit. Reasonable lifetimes and bounded latency reduce frustrating errors while preserving safety.

### Reset Succeeds While Older Login Sessions Are Active

Define whether a reset revokes **all sessions and refresh tokens**. For forgotten passwords or suspected credential leaks, revoking old sessions is usually the safe choice. With self-contained access JWTs, deleting refresh tokens alone **does not** immediately revoke already-issued access tokens; consider `auth_version`/revocation lists or short-lived access tokens.

## 10. Reset Cost and Denial-of-Service Risk

Not every syntactically valid request deserves an expensive KDF run. A reset endpoint faces two primary abuse patterns:

**Reset-request abuse:** flooding requests across many accounts to cause mail spam, inflate email costs, expose account status, or overload token storage. This hits the **token-issuance stage**, not new-password hashing.

**Reset-completion abuse:** repeatedly guessing wrong tokens, or firing many requests once holding a valid token, to overload verification and the password KDF. This is where fast pre-token checks, KDF throttling, and single-use enforcement belong.

Measures to combine:

- Rate-limit by account, source, session, and risk score; avoid permanent lockouts that create victim DoS.
- Bound token size, new password length, and HTTP body before large allocations.
- Cap active valid reset tokens and enforce rules to invalidate prior tokens when issuing a new one.
- Verify token/claim before dispatching tasks into the KDF pool.
- Bound **aggregate** concurrent KDF hashes/verifications sharing the same resources, covering login, registration, and reset.
- Bounded queues, sensible timeouts, and backpressure; avoid infinite retries when DB/KMS fails.
- Responses must not disclose account existence; monitor timing skew and load without sacrificing operational safety just to make every branch equally expensive.
- MFA/passkeys or step-up verification per policy on high-risk signals.

Never **deliberately crank the work factor extremely high** as a rate-limiting mechanism for reset. Resource exhaustion can succeed faster than password guessing itself.

## 11. Reset Is an Opportunity to Upgrade Legacy Hashes

For accounts still storing bcrypt, scrypt, or PBKDF2 with older parameters, a valid password reset is an opportunity to adopt the new hashing policy.

Suppose the DB contains a record:

```text
old_verifier: bcrypt(cost = legacy_setting, salt = old_salt)
new_policy:  Argon2id(m, t, p per current benchmarks)
```

Once the user proves reset authorization via a token or system-accepted recovery mechanism:

1. Accept the **new password** and validate input policy.
2. Compute an **Argon2id hash from the new password** with a fresh salt and current parameters.
3. Replace the old verifier with the new verifier in a consistent operation.
4. Consume the token, handle hash history, and revoke access privileges as appropriate.
5. Record the new hash type/policy to track migration progress.

**You neither need nor can decrypt an old hash** to perform a reset. Password hashing differs from two-way encryption; the original password is never stored or recovered from a hash. Nor should you "wrap Argon2id around an old bcrypt hash string" as though that were an equivalent migration.

If an **authenticated password change** requires verifying the current password, there may be the additional cost of verifying the old hash before creating the new hash. If a **forgot-password** flow has already proven authorization with a strong valid token, verifying the old password is not needed. Both flows have distinct KDF budgets; operational docs should distinguish them.

## 12. Work Factor, Pepper, and Secret Boundaries in Reset

If the system uses an external **pepper** outside the database, reset must apply the exact pre/post-processing rules and current key when generating a new verifier. The pepper may live in a secret manager, KMS, or HSM; if unreachable, creating a password verifier must **fail safely**, never silently falling back to an unpeppered scheme.

Beyond KDF CPU/RAM, account for:

- Latency and quotas for calling the secret manager/KMS/HSM.
- In-memory secret caching if any, along with leak risks and revocation policies.
- Attaching `pepper_id`/scheme version to the new hash.
- Conditions for rotating to a new pepper on reset; never assume editing a key ID alone suffices.
- Recovery procedures when the secret store fails to avoid locking out users or bypassing protections.

**Salt and pepper differ:** salt is generated uniquely per hash and stored with the verifier; pepper is a system secret kept separate from the DB, typically shared across account cohorts and requiring its own key-lifecycle management. The work factor must remain strong even with a pepper, because a pepper could be exposed in a separate incident.

## 13. Consistency of the New Password Policy

Computational cost is only meaningful if the hash genuinely covers **the entire new password**. Many traditional bcrypt implementations process at most **72 bytes** of input; some libraries reject oversized inputs, while older implementations may truncate silently.

Accordingly, the reset form, registration API, password change, and login must align on:

- Length limit units: Unicode code points, UTF-8 bytes, or other units.
- Whether Unicode normalization is applied; if so, use the exact same version and form across every auth path.
- No silent `trim`, case-folding, or truncation.
- Checking KDF and hash format limits; prefer algorithms supporting long passphrases such as Argon2id for new systems where appropriate.
- Never logging the new password, confirmation password, or preprocessed input in logs and events.

If migrating to a new algorithm during reset, accept and verify new passwords under the new policy without needlessly retaining legacy input restrictions.

## 14. Testing Cost and Security of Reset

| Scenario | Expected outcome |
| --- | --- |
| Forgot-password request for existing / nonexistent account | Response does not reveal account status; rate limits and email volume controlled |
| Valid random token | Stored digest, TTL, and single-use status enforced |
| Forged, expired, or consumed token | Fails **before** running an expensive password KDF |
| Two completion requests with the same token sent concurrently | At most one commit succeeds; claiming avoids redundant KDF runs |
| Valid token but overly long new password | Rejected per policy before KDF; no string truncation |
| Successful reset | New hash with fresh salt, current KDF/work factor, token consumed |
| Legacy bcrypt/PBKDF2 hash, new Argon2id policy | After reset, verifier switches to properly formatted Argon2id |
| KDF fails or worker killed mid-flight | No success reported; claim can be safely released/expired |
| DB commit failure | Old password not half-overwritten; token and state stay consistent |
| Sessions/refresh tokens active before reset | Revoked appropriately; self-contained access tokens handled per policy |
| Reset with pepper when KMS fails | Fail closed with recovery path; no weak-scheme hash stored |
| 30 concurrent Argon2id calls, m=64 MiB | RAM, CPU, queues, and concurrency caps monitored; no OOM |
| Spike in reset requests | Quotas, backpressure, and alerts take effect |
| Inspect logs, traces, and emails | No new passwords, raw tokens, peppers, or raw hashes in unauthorized places |
| Restore from old backup | Resets after the backup timestamp are not silently "reverted" without reconciliation; old sessions/tokens do not revive |

Beyond functional testing, **benchmarking** is required to obtain dedicated figures for production configs: hash p50/p95/p99 latency, concurrent peak memory, performance at normal load, and during a controlled mass-reset event. Never fill in numbers based on guesswork.

## 15. Scenario Exercises

An application has 100,000 accounts. Engineering migrates from bcrypt to Argon2id. The system plans to budget **64 MiB per hash**, with up to 20 concurrent KDF operations per instance. During an incident, support asks thousands of users to change their passwords.

**Question 1.** If 20 hashes run concurrently, roughly how much memory is needed for the KDF region alone?

**Suggested answer:** `20 × 64 MiB = 1,280 MiB ≈ 1.25 GiB`, excluding application memory, DB, queues, and overhead. Inspect instance RAM limits.

**Question 2.** Should Argon2id be lowered to a cheaper config solely for users resetting during the incident?

**Suggested answer:** Do not intentionally create a weaker subset of password hashes. The right design preserves current KDF policy while controlling processing rates, queues, and resource scaling.

**Question 3.** Does `/forgot-password` need to run Argon2id every time it sends a reset email?

**Suggested answer:** No. Issuing a high-entropy random token does not require password hashing. Argon2id is for the new password after the token is verified.

**Question 4.** If the reset token is 32 random bytes, why can a SHA-256 digest be suitable for DB storage?

**Suggested answer:** The token has 256 bits of CSPRNG entropy and does not follow human password dictionaries. A fast digest remains infeasible to invert to find the token; however, expiration, single-use, and access control are still mandatory. This does **not** apply directly to short OTPs.

**Question 5.** If someone submits the same token in two tabs, how do you avoid running two KDFs and committing two different hashes?

**Suggested answer:** Use an atomic claim or in-progress state with a TTL, then re-verify the claim on commit. A token can complete only once; duplicate requests must terminate early.

**Question 6.** Can password reset automatically upgrade a legacy bcrypt hash to Argon2id without knowing the old password?

**Suggested answer:** It can create an **Argon2id hash of the new password** since the user proved reset authorization. You cannot "convert" an old bcrypt hash into a hash of the original password without knowing that original password.

## 16. Self-Check Questions

**1. Which attack type does raising the work factor primarily defend against?**  
It raises the cost of each guessing attempt, especially when an attacker holds a copy of password hashes and salts to test **offline**. It does not replace rate limiting/MFA on the online authentication path.

**2. Do reset tokens and new passwords need the same hashing algorithm?**  
No. High-entropy random reset tokens can be stored as SHA-256 digests and verified fast; user-chosen passwords require a dedicated password KDF with salt and work factor.

**3. When should Argon2id hashing of the new password start in the reset flow?**  
Only after the reset token/authorization is verified valid, the request passes abuse limits, inputs pass policy checks, and the system has throttled concurrent KDF execution.

**4. Why not measure one hash on a laptop and pick production parameters from that?**  
Because latency and capacity depend on hardware, concurrency, container limits, memory bandwidth, and traffic on other endpoints. Benchmark under representative load.

**5. If an old hash was created with a low work factor, does editing the default config upgrade that hash?**  
No. A new verifier must be computed from a valid password when available: during a valid reset, that is the **new password**; during a valid login, it is the just-verified password.

**6. What problem can arise if a reset succeeds yet old refresh tokens remain unrevoked?**  
A device or actor holding an old token can continue minting new sessions. Session-revocation policies and controls over already-issued access tokens are needed.

**7. Does HMAC with an off-database pepper replace Argon2id's work?**  
No. Pepper is an added secret reducing risk when only the DB is exposed; the password KDF must still carry adequate cost in case the pepper is exposed as well.

## Key Takeaways

**Put reset costs in the right place.** Do not run resource-heavy password KDFs to handle long, random, unverified reset tokens. Once a user has proven reset authorization, compute the new password hash with a **unique salt and the current work factor**, without lowering parameters just to make the endpoint fast. Measure CPU/RAM, bound concurrent KDF executions, enforce single-use tokens atomically, revoke sessions appropriately, and leverage resets to upgrade legacy hashes. Security lies in combining password hashing, token management, resource control, and end-to-end protection of the authentication flow.

## References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — protecting reset requests, tokens, expiration, messaging, and account handling.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper, and work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA, brute-force defense, and authentication endpoint design.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — managing password verifiers and authentication factors.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — CPU/memory parameters and Argon2id properties.
