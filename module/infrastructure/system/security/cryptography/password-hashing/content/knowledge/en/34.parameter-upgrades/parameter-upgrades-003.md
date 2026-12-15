# Changing Iteration Count: Upgrading Password Hashing Parameters Safely

## 1. What Is Changing the Iteration Count?

**Iteration count** is the number of iterations of a password-based key derivation algorithm, especially common in **PBKDF2-HMAC**. Increasing the iteration count forces each creation or verification of a password verifier to perform more computational work. The goal is to **raise the cost of offline password guessing** for an attacker who holds a copy of password hashes and salts.

Conceptual example: a system created PBKDF2-HMAC-SHA-256 verifiers with `iterations = 150000` and wants to move to `iterations = 300000`. All else being equal, the PBKDF2 computation for **one candidate** can roughly double. However:

- Old verifiers were still created with the **old count** and old salt.
- **Merely editing the iterations field** in the database will not turn an old derived key into a new derived key.
- During verification, you must use **each record's stored PRF, count, salt, and format**.
- Only after verifying a valid password can you **create a new verifier** from the user-entered password using a **fresh salt and the new count**.
- Changing the count also raises **server** cost, requiring benchmarks, rate limits, migration planning, and rollback planning.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this is part of **Parameter upgrade**: tuning the cost of password storage without breaking login capability. The topic connects to Argon2id, bcrypt, scrypt, and PBKDF2, salt usage, upgrading verifiers, and protecting the entire authentication flow. However, different KDFs **do not represent work factors the same way**.

> **Principle:** Verifier metadata describes how **it was created**, not the "currently desired" configuration. Separate the **new writer policy** from the **reader policy for historical records**, then rehash in a controlled manner.

## 2. Why Must Password Computation Cost Increase?

When a database containing password verifiers is leaked, attackers can usually attempt password guessing **offline**, rather than submitting each candidate through the login API. Consequently, CAPTCHAs, request limits, or HTTP 429 responses on the service do not directly slow attempts against a stolen database copy.

A fast hash such as direct `SHA256(password)` can be computed very quickly; it is not a suitable way to store passwords. Dedicated password KDFs force each candidate to consume extra work. Over time, hardware capabilities evolve, so work parameters must be reviewed and adjusted.

~~~mermaid
flowchart TD
    A["Attacker has leaked hash/salt"] --> B["Try a candidate password"]
    B --> C["Compute record's exact KDF, salt, and cost"]
    C --> D{"Result matches?"}
    D -->|"Yes"| E["Candidate may be the password"]
    D -->|"No"| F["Next candidate"]
    F --> C
    G["Increase work factor on new hashes"] -. "Raises cost per attempt" .-> C
~~~

| Risk | How does raising iterations help? | What additional controls are needed? |
| --- | --- | --- |
| Offline hash guessing | Raises cost per candidate for **upgraded records** | Unique salts, hard-to-guess passwords, and suitable KDF |
| Common or previously leaked passwords | Attackers may still try them very early | Password denylist, password managers |
| Credential stuffing | A reused password pair can succeed on the first try | MFA/passkeys, multi-dimensional rate limits |
| Plaintext password leaked in logs/RAM | Does not invalidate an exposed secret | Prevent leaks and change/reset passwords |
| Stolen session/refresh tokens | Does not directly help | Protect, rotate, and revoke tokens |
| Login API flood | **Can increase CPU load** during verification | Pre-KDF rate limits and concurrency caps |

**Iteration count is a guessing cost factor**, not additional bits of entropy in the password. A password can still be weak even with a very high iteration count.

## 3. PBKDF2 Iterations Are Not Equivalent to bcrypt, scrypt, or Argon2id Costs

| Algorithm | Key cost parameter | General characteristics |
| --- | --- | --- |
| **PBKDF2-HMAC** | `iterations` or `c` | PRF/HMAC work scales roughly linearly with round count |
| **bcrypt** | Logarithmic `cost` | Work scales roughly as `2^cost`; note byte limits in many implementations |
| **scrypt** | `N, r, p` | CPU and memory costs depend on parameter tuple; `N` typically must satisfy implementation constraints |
| **Argon2id** | `m` (memory), `t` (passes), `p` (parallelism) | Memory-hard KDF; all three parameters must be considered together |

There is no general conversion like "300,000 PBKDF2 rounds equals bcrypt cost 12" or "500,000 PBKDF2 rounds equals Argon2id t=3". Each algorithm uses resources differently; security levels also depend on configuration, implementation, hardware, and attack model.

For new systems, **Argon2id** is usually the preferred candidate to evaluate when environment and compliance allow; **scrypt** is another memory-hard KDF. **bcrypt** and **PBKDF2** serve roles in many legacy systems or compatibility scenarios. Switching from PBKDF2 to Argon2id is an **algorithm migration**, not merely raising iterations.

## 4. PBKDF2 Mechanism: Parameters Determining the Derived Key

PBKDF2 combines a password, salt, PRF, and iteration count to derive a value of specified length.

\[
DK=\operatorname{PBKDF2}_{\mathrm{PRF}}(P,S,c,dkLen)
\]

Where:

- \(P\): password data after defined Unicode/encoding rules.
- \(S\): salt of **that specific verifier**.
- \(c\): iteration count.
- \(dkLen\): derived key length.
- \(\mathrm{PRF}\): pseudorandom function, e.g., HMAC-SHA-256.

Changing any parameter can produce a different derived key. Computing the same password twice with different salts yielding different outputs is **correct behavior**, not data corruption.

~~~text
PBKDF2(P, salt_A, c=150000, PRF=HMAC-SHA-256) -> old_key
PBKDF2(P, salt_A, c=300000, PRF=HMAC-SHA-256) -> other_key

Normally: old_key != other_key.
~~~

Therefore, to verify an old record, you must compute with the **old count**. After successful verification, the application has grounds to use the just-supplied plaintext to generate a verifier with the new count.

### Does Time Scale Proportionally With Iterations?

Given the same PRF, implementation, CPU, data, and output length, the PBKDF2 work portion usually scales roughly linearly:

\[
T_{\mathrm{KDF,new}}\approx
T_{\mathrm{KDF,old}}\frac{c_{\mathrm{new}}}{c_{\mathrm{old}}}.
\]

Hypothetical example: a verification at `200000` rounds takes **70 ms** on a test host; `400000` rounds may require about **140 ms for the KDF portion**. This is only a mathematical example, **not a recommended security threshold**. Overall HTTP latency also includes DB, network, queuing, and MFA, so total time does not necessarily scale strictly by this ratio.

Additionally, attacker hardware and tooling may differ from the server. Never conclude an attacker is slowed down by **exactly** the same ratio solely from benchmarks on a production host.

## 5. Verifier Must Store Algorithm, Salt, and Iterations

A PBKDF2 record may contain these fields:

| Component | Illustrative example | Why needed? |
| --- | --- | --- |
| Scheme/PRF | `pbkdf2_hmac_sha256` | Identifies the formula used to verify |
| Iterations | `150000` | Exact round count used to create the record |
| Salt | Base64-encoded random bytes | Reused when verifying this record; need not be secret |
| Derived key | Encoded result bytes | Compared against the KDF of the entered password |
| Unicode policy | `raw-utf8-v1` or versioned rule | Ensures password input produces identical bytes on create/verify |
| Verifier revision | Integer or record version | Prevents races during hash upgrades |
| Auth generation | Authentication state version | Revokes sessions/tokens on secret change/reset |

Example format carrying scheme and count information:

~~~text
pbkdf2_sha256$150000$SALT_BASE64$DERIVED_KEY_BASE64
~~~

This is only an **illustrative format**, not a universal standard across frameworks. In production, prefer password encoders/formats supported by your library or organization; read back byte-for-byte, without truncating or lowercasing the verifier.

A password hash **does not need the same count** as every other record. Mixed counts coexisting during an upgrade are normal as long as the reader honors stored metadata accurately.

## 6. Separating Reader Policy and Writer Policy

A common design bug is having a single `PASSWORD_ITERATIONS` variable used both to **create new hashes** and to **verify all old hashes**. Once the variable is updated, the application begins computing the wrong formula for historical records.

Instead:

- **Writer policy**: scheme, PRF, and target iterations for all **newly created** verifiers.
- **Reader policy**: schemes, versions, iteration ranges, and formats **permitted for verification** in the current database.
- **Upgrade policy**: conditions under which a correctly verified record is migrated to the current writer policy.
- **Retirement policy**: deadline for phasing out legacy records/readers, along with reset paths for un-upgraded accounts.

~~~yaml
# ILLUSTRATIVE STRUCTURE ONLY, NOT recommended iteration counts.
password_hash_policy:
  writer:
    algorithm: pbkdf2_hmac_sha256
    target_iterations: 300000
    salt_bytes: 16
    derived_key_bytes: 32
  reader:
    allowed_algorithms: [pbkdf2_hmac_sha256]
    min_iterations: 10000
    max_iterations: 1000000
    max_encoded_verifier_bytes: 512
  upgrade:
    on_successful_password_verify: true
    fresh_salt_required: true
    compare_and_swap_required: true
~~~

These numbers are **synthetic placeholders illustrating configuration structure**. An organization must choose values via approved security guidance, real record inventory, and benchmarks. The reader needs an **upper count bound** because metadata can be corrupted or tampered with, causing uncontrolled server CPU consumption.

## 7. Why Editing DB Metadata Is Not an Upgrade

~~~sql
-- ANTI-PATTERN: never upgrade passwords with an UPDATE like this.
UPDATE password_credentials
SET iterations = 300000
WHERE iterations = 150000;
~~~

If the derived key was still computed with 150,000 rounds while metadata claims 300,000 rounds, users entering the **right password** will normally fail verification. The server cannot reverse the old hash back into the password to recompute it.

Similarly flawed ideas:

- Raising the count in config and assuming all stored hashes automatically became safer.
- Running `PBKDF2(old_encoded_hash, new_salt, new_iterations)` and treating it as a verifier for the old password.
- Keeping the derived key while swapping the salt.
- Changing the PRF from HMAC-SHA-1 to HMAC-SHA-256 while keeping the derived key.
- When verification at a high count fails, arbitrarily trying different counts or falling back to direct SHA-256.

Records must be created using the **formula described by their metadata**. Truly raising the count requires the valid password just provided by the user, or an authorized new-password creation flow.

## 8. Three Common Upgrade Strategies

| Strategy | How it works | Advantages | Limitations |
| --- | --- | --- | --- |
| **Opportunistic rehash on login** | Verify old count, then rehash just-entered plaintext with new count | Gradually upgrades active accounts with minimal disruption | Inactive accounts are not upgraded |
| **Hash with new policy on change/reset** | New password passes policy/denylist, create verifier with target count | Deterministic flow, fresh salt and credential | Does not affect accounts that never change passwords |
| **Controlled forced reset** | For records too weak or lacking reader support, require creating a new secret | Safely retires legacy records | Impacts users and increases support demand |

You cannot **batch rehash the whole database from old hashes alone** without plaintext. A batch job can inventory records, flag accounts needing resets, track progress, or send notifications—it cannot derive valid new verifiers for individual passwords on its own.

### Rehash Does Not Mean Changing the Secret

If the user keeps the same password, opportunistic rehashing only changes **how it is stored**. If the password was already leaked elsewhere, raising iterations or switching to Argon2id **does not make that secret private again**. Evidence of credential compromise requires changing/resetting the password and reviewing MFA/sessions.

## 9. Flow: Verify Then Upgrade Count

~~~mermaid
flowchart TD
    A["Login over HTTPS"] --> B["Validate input + rate limit before KDF"]
    B --> C["Read verifier, scheme, salt, count, and versions"]
    C --> D["Bound format/cost per reader policy"]
    D --> E["Verify using record's OLD count"]
    E --> F{"Password matches?"}
    F -->|"No"| G["Reject; do not upgrade hash"]
    F -->|"Yes"| H{"Count below target?"}
    H -->|"No"| I["Check auth state/MFA"]
    H -->|"Yes"| J["Create new verifier: target count + fresh salt"]
    J --> K["CAS if credential unchanged since read"]
    K --> L{"Credential still valid?"}
    L -->|"Changed/reset"| M["Do not use stale verify result to issue session"]
    L -->|"Valid"| I
    I --> N["Issue session only after all conditions pass"]
~~~

Steps:

1. Obtain scheme/count from the verifier, never from a client-supplied request field.
2. Reject out-of-allowlist formats and costs **before running KDF**.
3. Verify using the old count and salt; wrong passwords never generate new hashes.
4. Once matched, if eligible for upgrade, generate a new verifier with a **fresh CSPRNG salt** and target count.
5. Update atomically via **compare-and-swap (CAS)** to avoid overwriting credentials modified by another request.
6. Re-check account state/auth version, complete MFA, and only then issue a session.

Never push plaintext passwords into **message queues, logs, or background jobs** to "upgrade later". If rehashing cannot run in-request, wait for the next valid verification or follow policy-driven reset procedures.

## 10. Rehash and Password Change/Reset Have Different Session Impacts

| Event | Password known to user | Verifier | Session/token impact |
| --- | --- | --- | --- |
| Rehash due to higher iterations | Unchanged | Salt/key/count change | Normally **no need** to revoke solely due to rehash |
| Password change | Secret changed | New verifier | Revoke/rotate tokens per policy |
| Password reset | Secret changed via recovery | New verifier | Revoke old sessions per policy |
| Compromised credential | No longer safe | Must create new secret | Incident response and revoke as appropriate |

Two version types should be separated:

- **`verifier_revision`:** increments whenever the verifier row changes, including pure rehashes. Used for CAS checks.
- **`auth_version`:** increments when **prior credential authorization must be invalidated**, such as password change/reset. Can be used to validate tokens/sessions.

Incrementing `auth_version` just for a rehash can unnecessarily log users out. Conversely, changing/resetting without updating session revocation lets old tokens remain active.

## 11. Illustrative Python: Creating and Verifying PBKDF2 With Individual Counts

The example uses `hashlib.pbkdf2_hmac()` and `hmac.compare_digest()`. Counts of **20,000 and 40,000** are chosen to test logic, **not as production recommendations**. In real products, prefer library/framework-supported password encoder APIs and choose work factors via policy + benchmarks.

~~~python
import base64
import binascii
import hashlib
import hmac
import secrets
from dataclasses import dataclass


SCHEME = "pbkdf2_sha256"
DEMO_OLD_ITERATIONS = 20_000
DEMO_TARGET_ITERATIONS = 40_000

# Demo parser limits, NOT production policy recommendations.
MIN_ALLOWED = 1_000
MAX_ALLOWED = 1_000_000
MAX_VERIFIER_CHARS = 256
MAX_PASSWORD_BYTES = 4096
SALT_BYTES = 16
DK_BYTES = 32


class InvalidVerifier(Exception):
    """Stored hash malformed or outside supported parameters."""


@dataclass(frozen=True)
class Pbkdf2Record:
    iterations: int
    salt: bytes
    derived_key: bytes


def to_base64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def from_base64(text: str) -> bytes:
    if not text or any(ord(ch) > 127 for ch in text):
        raise InvalidVerifier("non-ascii-base64")
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidVerifier("invalid-base64") from exc


def parse_verifier(encoded: str) -> Pbkdf2Record:
    if not isinstance(encoded, str) or len(encoded) > MAX_VERIFIER_CHARS:
        raise InvalidVerifier("invalid-record-length")
    fields = encoded.split("$")
    if len(fields) != 4 or fields[0] != SCHEME:
        raise InvalidVerifier("unsupported-scheme")

    count_text = fields[1]
    if (
        not count_text
        or len(count_text) > 7
        or any(ch not in "0123456789" for ch in count_text)
    ):
        raise InvalidVerifier("invalid-count")

    count = int(count_text)
    if not MIN_ALLOWED <= count <= MAX_ALLOWED:
        raise InvalidVerifier("count-outside-allowlist")
    salt = from_base64(fields[2])
    derived_key = from_base64(fields[3])
    if len(salt) != SALT_BYTES or len(derived_key) != DK_BYTES:
        raise InvalidVerifier("invalid-salt-or-key-length")
    return Pbkdf2Record(count, salt, derived_key)


def password_bytes(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Password must be text")
    # Raw UTF-8 demo. Production must use the Unicode policy
    # that was used to create the actual stored record.
    encoded = value.encode("utf-8", errors="strict")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input too large")
    return encoded


def create_verifier(password: str, iterations: int) -> str:
    if not MIN_ALLOWED <= iterations <= MAX_ALLOWED:
        raise ValueError("Unsupported iterations")
    salt = secrets.token_bytes(SALT_BYTES)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        salt,
        iterations,
        dklen=DK_BYTES,
    )
    return "$".join((
        SCHEME, str(iterations),
        to_base64(salt), to_base64(derived_key),
    ))


def verify_password(password: str, stored: str) -> bool:
    record = parse_verifier(stored)  # Bound cost BEFORE KDF.
    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes(password),
        record.salt,
        record.iterations,
        dklen=DK_BYTES,
    )
    return hmac.compare_digest(candidate, record.derived_key)


def needs_upgrade(stored: str, target: int) -> bool:
    if not MIN_ALLOWED <= target <= MAX_ALLOWED:
        raise ValueError("Invalid target policy")
    return parse_verifier(stored).iterations < target


demo_password = "cum-tu-bi-mat-chi-dung-kiem-thu"
legacy = create_verifier(demo_password, DEMO_OLD_ITERATIONS)
assert verify_password(demo_password, legacy)
assert not verify_password("sai-password", legacy)
assert needs_upgrade(legacy, DEMO_TARGET_ITERATIONS)

upgraded = create_verifier(
    demo_password, DEMO_TARGET_ITERATIONS
)
assert verify_password(demo_password, upgraded)
assert not needs_upgrade(upgraded, DEMO_TARGET_ITERATIONS)
assert parse_verifier(legacy).salt != parse_verifier(upgraded).salt
~~~

**Strengths of the example:** each hash carries its own count and salt, verification uses the record's count, upper bounds are checked, fresh salts are generated via CSPRNG, and `compare_digest()` compares derived keys of uniform format and length.

**Limitations:** the custom format is for learning only; the parser intentionally supports only PBKDF2-HMAC-SHA-256 with 16-byte salts and 32-byte derived keys. It lacks database handling, MFA, rate limiting, account state, sessions, or full denylist/Unicode policy enforcement. `InvalidVerifier` is an internal error that must **fail closed** and be monitored; never fall back to direct SHA-256. The demo numbers are **insufficient for production policy**.

## 12. Rehash Only After Password Matches

In a clean design, the verify function only returns the outcome and **proposes an upgrade**, while DB writes and session issuance belong to separate components.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class VerifyPlan:
    matched: bool
    previous_hash: str | None = None
    proposed_hash: str | None = None


def verify_and_plan_upgrade(
    password: str, stored: str, target_iterations: int
) -> VerifyPlan:
    # If verifier fails, outer auth layer fails closed.
    if not verify_password(password, stored):
        return VerifyPlan(matched=False)
    if not needs_upgrade(stored, target_iterations):
        return VerifyPlan(matched=True)

    # Password was just proven valid against old record.
    new_hash = create_verifier(password, target_iterations)
    return VerifyPlan(
        matched=True, previous_hash=stored,
        proposed_hash=new_hash,
    )


plan = verify_and_plan_upgrade(
    demo_password, legacy, DEMO_TARGET_ITERATIONS
)
assert plan.matched and plan.proposed_hash is not None
assert verify_password(demo_password, plan.proposed_hash)
~~~

When a record uses a newer scheme or a higher count than the target, **do not automatically lower the count** just because the writer policy was lowered. For multi-algorithm migrations, `needs_rehash` must also check scheme/PRF/format/Unicode policy; the function above only illustrates **raising the count within a single PBKDF2 scheme**.

## 13. CAS: Preventing Rehash From Overwriting a Just-Reset Password

Imagine two concurrent requests:

~~~text
T0: Login reads old record, verifier_revision = 10.
T1: User resets password, writes new record revision = 11;
    auth_version also increments.
T2: Login from T0 finishes verifying old password, creates new hash with higher count.
T3: If UPDATE does not check version, the OLD password comes back to life.
~~~

A conditional UPDATE:

~~~sql
UPDATE password_credentials
SET encoded_verifier = :new_verifier,
    verifier_revision = verifier_revision + 1
WHERE user_id = :user_id
  AND verifier_revision = :observed_verifier_revision
  AND auth_version = :observed_auth_version
  AND credential_state = 'ACTIVE';
~~~

If **one row** is updated and committed, CAS succeeded. If **zero rows** matched, the application must re-read the authoritative state: another login may have rehashed the same password, the user may have reset, the account may be locked, or details changed.

**Do not issue a session from a verification completed against an old credential if the password was just changed in another request.** On a CAS conflict, you may need to re-verify against the current verifier or ask the user to log in again. On DB errors/timeouts where commit outcome is unknown, reconcile state rather than retrying blind writes.

A pure rehash can increment only `verifier_revision`; password change/reset increments `auth_version` per session revocation policy. Separating the two versions enables **upgrading hashes without needlessly logging users out**.

## 14. Inactive Accounts: How to Handle Old Hashes?

Upgrading on login has the advantage that the system receives a valid password right when the KDF needs recomputing. However, some accounts may **not log in for months or years** and keep the old iteration count indefinitely.

A governance plan is needed:

1. **Inventory by scheme/count**, without accessing plaintext.
2. Define a **support window** for low-count records per risk policy.
3. Retain vetted legacy readers during the transition period, with upper cost bounds and monitoring.
4. When policy no longer allows verifying old records, use a **secure password reset flow** instead of "default" secrets.
5. For high-privilege accounts, require additional verification or earlier password changes per threat model.
6. Remove legacy readers only once corresponding data is gone or an approved recovery path exists.

**You cannot batch rehash real passwords solely from encoded hashes.** A background job can inventory, send notices, flag accounts needing recovery, or track legacy persistence, but cannot legitimately derive new verifiers without the password.

### Should All Users Be Forced to Change Passwords Immediately?

Depends on risk level, status of the legacy KDF, breach exposure, and operational capacity. A sweeping forced change can spike support load and reset tokens; protect reset endpoints against account enumeration, token replay, and abuse. **Increasing cost** does not itself imply an individual's credential was leaked.

## 15. Choose Target Iteration Count From Data, Not Arbitrarily

| Factor | Questions to answer |
| --- | --- |
| **Current security guidance** | Which minimum/PRF aligns with standards adopted by the organization? |
| **Threat model** | What is the DB compromise risk and account value? |
| **Production CPU/runtime** | CPU quota, architecture, crypto provider, and throughput? |
| **Login load** | Logins/second, bursts, NATs, bots, and peak hours? |
| **Rehash ratio** | How many requests need **old verify plus new hash**? |
| **Latency/SLO** | Acceptable p95/p99 for login, change, reset, and timeouts? |
| **KDF concurrency** | Are there worker pools/semaphores and bounded queues? |
| **Reader compatibility** | Can all nodes read the new count and format? |
| **Legacy data** | Are there much lower counts or different PRFs/Unicode policies? |
| **MFA/passkeys** | Are other layers present, and are there weak fallback paths? |

**Too few rounds** makes offline attempts cheap. **Too many rounds** can overload the server or allow online attackers to trigger denial of service. A good policy balances security with serving capacity, backed by measurement and periodic re-evaluation.

### Do Not Set Only a Lower Bound

If an encoded verifier claims `iterations = 999999999`, the server must not blindly run the KDF for it. Even though metadata comes from the DB, records can be corrupted by migrations or operational mistakes, and under certain threat models may be tampered with.

Therefore, the reader must bound **scheme, PRF, iteration count, record length, salt, and derived key** before running the KDF. Out-of-allowlist records must **fail closed and alert**, never lowering iterations to "try verifying anyway".

## 16. Benchmarking: Measure Single KDF and Full Login Flow

Benchmarks determine whether a target count fits **real** hardware and expected load.

### Single-Operation Tests

- Measure hash creation and matching/mismatching verification times at the old count and multiple candidate target counts.
- Use synthetic test passwords, never real user passwords.
- Run on container images and runtime/crypto backends close to production.
- Record PRF, library/provider version, CPU/architecture, resource settings, and iteration count.
- Measure **distributions**, not a single run as a guarantee.

### Load Tests

- Mix valid/invalid logins, nonexistent accounts, legacy logins needing rehash, MFA, and change/reset.
- Measure **end-to-end p50/p95/p99**, KDF duration, queue wait, throughput, and timeouts.
- Monitor CPU saturation, active KDFs, blocked workers, DB errors, and 429/503 responses.
- Run authorized load tests; never test leaked credentials against someone else's service.
- Check fairness for legitimate users behind shared NATs/IPs and resilience against distributed bots.

### Why Measure Logins With Rehash?

A single request may have to execute:

~~~text
Verify old:
  PBKDF2(password, old_salt, old_iterations)

If match:
  PBKDF2(password, fresh_salt, target_iterations)
  -> conditional UPDATE
~~~

The KDF portion's time can approximate the sum of both computations:

\[
T_{\mathrm{migration}}
\approx T_{\mathrm{verify,old}}+T_{\mathrm{new,hash}}.
\]

A legacy user's **first login after rollout** can be much slower than subsequent logins. Benchmarking only the new count's verification misses the peak transition load.

## 17. Rate Limiting and Concurrency Limits

Changing the count is a tradeoff: it raises work per offline guess while also costing the server more CPU per password-verification request.

Defensive layers:

1. **Pre-KDF rate limits**: client IP verified from trusted proxies, canonical identifier, IP–identifier pairs, and global/tenant limits.
2. **Bounded KDF concurrency** via semaphore/worker pool; never let arbitrary numbers of requests run PBKDF2 at once.
3. **Bounded queue** with backpressure and timeouts; never hold plaintext passwords for minutes in queues.
4. **Bound input size** and cost metadata before computation.
5. **Risk-based MFA/passkeys** to reduce reliance on passwords, especially when credential stuffing can succeed on the first guess.
6. **Monitor false positives** to avoid locking out masses of legitimate users.

### IP-Based Limiting Alone Is Not Enough

Botnets can rotate across many IPs, while thousands of legitimate users may share one NAT. Multi-dimensional policies and service-wide visibility are needed. Do not return 429 only for existing identifiers, as that difference lets attackers **enumerate accounts**.

When quota is exhausted before verification, **do not count that request as a wrong password attempt**; no verification actually occurred.

## 18. Impact on Timing Side-Channels and Account Enumeration

During migration, accounts with **different iteration counts** can have different verification times. The nonexistent-account branch can also return quickly if KDF is skipped.

An application can use a dummy verifier for nonexistent identifiers to reduce some timing gaps, but:

- Dummy hashing still consumes CPU and is easy to abuse without rate limits.
- A dummy count does not automatically match the timing of all legacy records.
- DB/cache hits, account status, MFA, redirects, cookies, and HTTP status codes can still differ.
- Adding random delays **does not eliminate** systematic differences when an attacker measures repeatedly.

Evaluate **whole-endpoint** behavior using authorized test accounts; do not promise every request takes an exact millisecond figure. For failed logins, keep messages generic and avoid returning specifics like "this account needs an iteration upgrade".

## 19. Simultaneously Changing PRF, Algorithm, or Unicode Policy

Raising the iteration count within the **same PBKDF2-HMAC-SHA-256 scheme** differs from larger migrations:

| Change | Why is it more complex? |
| --- | --- |
| Legacy PBKDF2-HMAC-SHA-1 → PBKDF2-HMAC-SHA-256 | Changes PRF and derivation formula, not just count |
| PBKDF2 → Argon2id | Changes algorithm, cost structure, format, and resources |
| bcrypt → PBKDF2/Argon2id | Must understand bcrypt prefixes, cost, and legacy long-password behavior |
| raw UTF-8 → NFC | Can alter the **effective secret**; requires versioned input policy |
| Adding or rotating pepper | Changes cryptographic preprocessing/secret handling pipeline |
| Changing DB/schema format | Readers/ORMs may misparse new verifiers or truncate data |

If an overall migration is approved, you can move directly from old-count PBKDF2 to the new preferred scheme **after valid verification**, rather than bumping PBKDF2 count and then switching algorithms later. However, **compatible readers must exist first**, along with legacy format tests, cost bounds, and clear rollback plans.

**Never infer the algorithm from field length** and never try every KDF sequentially to "rescue" an unfamiliar hash. Use managed metadata and an allowlist of formats that genuinely exist.

## 20. Multi-Node Deployment and Rollback

A system running multiple code versions can break if a new writer emits hashes with the new count while an old reader **hardcodes the count** or enforces a lower maximum bound.

~~~mermaid
sequenceDiagram
    participant R as Node readers
    participant W as New writer
    participant D as Credential DB
    Note over R,W: 1. Enable readers supporting old and new counts
    R->>D: Verify using metadata in record
    Note over R,W: 2. Canary writer with new target count
    W->>D: Create verifier with fresh salt/new count
    Note over R,W: 3. Verify rollback and expand
    R->>D: Verify both old and new hashes
~~~

Deployment process:

1. Inventory registration, login, password change, and reset services; identify packages/runtimes and DB schemas.
2. Enable readers supporting **both old and new counts** within resource policy.
3. Verify all nodes and **rollback artifacts** can verify records the writer is about to produce.
4. Canary the target-count writer, monitoring verification errors and resources.
5. Gradually upgrade accounts upon valid login via CAS.
6. Track legacy percentages and schedule legacy reader retirement.

A **safe rollback** may mean stopping new-hash creation while **keeping readers aware of the new format**. Never "roll back" by editing `iterations` in the DB, bulk-lowering costs, or restoring prior passwords.

### When Old Readers Already Understand the New Count

If readers genuinely pull the count from the record and do not enforce a lower cap, increasing the count might **not require parser code changes**. That must be **tested**, however—never assumed from the algorithm name or visually similar hashes.

## 21. Metrics: Knowing Which Accounts Upgraded Without Logging Passwords

| Metric/evidence | Purpose |
| --- | --- |
| Verifier counts by scheme/iteration bucket | Upgrade progress |
| Writer policy revision by node/region | Detect nodes still generating old counts |
| Reader allowlist/cost validation errors | Detect corrupt records or policy drift |
| Needs-rehash rate | Volume of logins requiring extra KDF work |
| CAS success/conflict/unknown commit | Quality of concurrent write handling |
| KDF p50/p95/p99, throughput | Latency and serving capacity |
| CPU/queue wait/KDF concurrency | Saturation status |
| Login 401/429/503 | UX impact and abuse signals |
| Password reset/reauth rates | Accounts needing recovery |
| Session revoke tests on change/reset | Ensure auth generation handling works |

Log only **necessary metadata** such as scheme/count/revision, event category, and request ID. Never log plaintext, password bytes, derived keys, full encoded verifiers, peppers, reset/session tokens, or request bodies in APM/logs.

**A successful deployment does not mean 100% of old hashes are upgraded.** Distinguish **writer policy updated** from the **fraction of records actually at the target count**.

## 22. Common Error Handling Table

| Situation | Safe action |
| --- | --- |
| Record has valid count below target | Verify old, then rehash when password matches |
| User enters wrong password | Do not upgrade hash and do not issue session |
| Cost metadata corrupted | Fail closed, alert; do not guess count |
| Record has huge cost | Reject before KDF and trigger appropriate recovery |
| Hash library unavailable/OOM | Do not authorize; handle infrastructure error |
| New hash creation fails | Never store empty hash or plaintext; do not lower cost |
| CAS fails due to concurrent rehash | Re-read state, re-verify if needed |
| CAS fails due to change/reset | Do not overwrite; do not issue session from old generation |
| DB commit unknown after timeout | Do not retry blindly; determine authoritative state |
| Old node cannot read new count | Pause writer rollout, retain compatible readers |
| Latency exceeds SLO | Lower rehash concurrency, scale capacity, or throttle rollout |
| Previously exposed password | Force secret change/revocation and session handling per policy |

KDF/infrastructure errors **are not password mismatches**. The application layer may return a safe public response (generic 401 or 503 for general outage per policy) while preserving internal classification and avoiding **account enumeration** channels.

## 23. Testing Before Changing Count

| Test case | Expected result |
| --- | --- |
| Old-count verifier | Right password verifies, wrong password fails |
| New-count verifier | Created and verified accurately under new policy |
| Fresh salt | Two hashes of same password have different salts |
| Editing only iterations field | Does not yield a valid derived key |
| Needs-upgrade | Below target → needs upgrade; at target → false |
| Count higher than target | Does not auto-downgrade |
| Malformed record | Fails closed with secret-free alert |
| Iterations outside allowlist | Rejected before KDF consumes resources |
| Unicode/long passwords | Encoded consistently; never silently truncated |
| Legacy scheme/PRF | Only approved readers allowed |
| Rehash after wrong login | No new hash generated |
| Rehash after valid login | New hash created with fresh salt/target count |
| Concurrent logins rehashing | CAS handles conflict; no blind overwrite |
| Login concurrent with reset | Does not issue session from old password |
| Rollback reader | Still verifies newly issued records |
| Concurrent load | p95/p99/CPU/queue within budget |
| Nonexistent account | Does not leak existence via HTTP/timing/429 |
| Logging and telemetry | No leaked plaintext/derived key |

### Python Test Example for Count Upgrade Mechanism

~~~python
# Uses functions from sections 11 and 12; unit test example only.
def test_rehash_preserves_password():
    password = "cum-tu-test-khong-dung-that"
    old = create_verifier(password, DEMO_OLD_ITERATIONS)
    decision = verify_and_plan_upgrade(
        password, old, DEMO_TARGET_ITERATIONS
    )
    assert decision.matched
    assert decision.proposed_hash is not None
    assert verify_password(password, decision.proposed_hash)
    assert not needs_upgrade(
        decision.proposed_hash, DEMO_TARGET_ITERATIONS
    )


def test_wrong_password_does_not_trigger_upgrade():
    old = create_verifier(
        "password-chinh-xac-test", DEMO_OLD_ITERATIONS
    )
    result = verify_and_plan_upgrade(
        "sai-password", old, DEMO_TARGET_ITERATIONS
    )
    assert not result.matched
    assert result.proposed_hash is None


def test_metadata_change_is_not_rehash():
    password = "password-test-metadata"
    old = create_verifier(password, DEMO_OLD_ITERATIONS)
    fields = old.split("$")
    fields[1] = str(DEMO_TARGET_ITERATIONS)
    changed_only_metadata = "$".join(fields)
    assert not verify_password(password, changed_only_metadata)


def test_maliciously_large_count_is_blocked():
    old = create_verifier(
        "password-test-cost", DEMO_OLD_ITERATIONS
    )
    fields = old.split("$")
    fields[1] = "9999999"
    modified = "$".join(fields)
    try:
        verify_password("password-test-cost", modified)
    except InvalidVerifier:
        pass
    else:
        raise AssertionError("Unsafe iteration count was allowed")
~~~

The tests above **were not executed while authoring this document**. In a real project, add integration tests covering DB/transactions, multi-node, sessions, MFA, KDF/Redis failures, anonymized realistic legacy data, and older library builds.

## 24. Practical Scenario: Raising Iteration Count for a Multi-Account App

**Hypothetical context:** An application has hundreds of thousands of PBKDF2-HMAC-SHA-256 accounts with unique salts and mixed historical counts. The security team selects a higher target count after benchmarking. Some users log in daily, while others remain inactive for long periods.

### Approaches Likely to Cause Incidents

1. Changing only `PASSWORD_ITERATIONS` in the environment and using it to verify every record.
2. Old verifiers fail to match, locking users out.
3. Support tries editing `iterations` in the DB table, further corrupting metadata.
4. Team rolls back to old code unaware the new writer already emitted high-count records.
5. Rehash-on-login overwrites a concurrent reset because SQL lacks CAS.

### Verifiable Rollout Approach

1. **Survey** schema, PRF, counts, salts, encoding/Unicode, and stored algorithms.
2. **Select target** from threat model, requirements, and benchmarks on production images.
3. **Separate reader/writer**; readers verify using the record's count and enforce allowlists.
4. **Deploy compatible readers before** writers, testing rollback already in staging.
5. **Canary new hashes** for registration/change/reset, monitoring errors and load.
6. **Upgrade on valid login**: verify old count → hash with fresh salt/new count → CAS.
7. **Never resurrect old passwords** on concurrent resets; re-check state before session.
8. **Bound concurrency and rate limit**; monitor p95/p99, CAS conflicts, and legacy hash ratio.
9. **Dormant accounts** follow reader policy deadlines and secure resets if needed.
10. **Conclude migration** when coverage criteria are met and legacy readers are no longer needed or recovery is ready.

**Expected result:** new hashes use the target count; users with old hashes continue logging in validly during transition; no password changes are overwritten; and load growth stays within approved budgets.

## 25. Common Misconceptions

**"Raising the iterations config upgraded all old hashes."** False. Old records retain the cost they were created with.

**"Just UPDATE the iterations field in the database and you're done."** False. The old derived key will no longer match the verify formula.

**"Doubling iterations doubles password entropy."** False. It is a cost factor; it does not change the user's password.

**"PBKDF2 iterations are the same as bcrypt cost or Argon2id t."** False. The parameters carry different resource semantics.

**"You can upgrade a verifier by rehashing the stored hash."** Does not produce a standard verifier corresponding to the original password.

**"Verifiers don't need to store count because the server has a current policy."** False. Historical data holds varying parameters.

**"Higher count is always safer, no need to benchmark."** False. There are SLOs, CPU, availability, and DoS risks.

**"When a record's cost is too high, try verifying with a smaller count to avoid OOM."** False. That uses the wrong formula and an uncontrolled fallback.

**"An opportunistic rehash means the user changed their password."** No. Only storage representation changed, not the secret.

**"If CAS fails, just retry writing until it succeeds."** Dangerous. The password may have just been reset in another request.

**"MFA and rate limits are unrelated to iterations."** False. They defend against stuffing/online guessing and protect resources when KDFs are heavier.

**"Accounts that don't log in still get rehashed automatically."** False. A valid password or new-secret creation flow is required.

**"Rollback only means reverting to old code."** Not always true. Old code may fail to support counts/formats already emitted by new writers.

**"Raising count fixes previously leaked plaintext passwords."** False. Secrets must be changed, with appropriate session and MFA actions.

## 26. Iteration Count Upgrade Deployment Checklist

- [ ] Identify exact algorithm: PBKDF2 iterations, bcrypt log-cost, scrypt N/r/p, Argon2id m/t/p.
- [ ] Inventory records by scheme, PRF, count, salt, input/Unicode policy, and format.
- [ ] Choose target count per current guidance, threat model, and benchmarks—never copy demo numbers.
- [ ] Separate legacy reader policy from new-hash writer policy.
- [ ] Accurately store scheme/PRF/iterations/salt/derived key for every verifier.
- [ ] Reject malformed formats, oversized counts, or out-of-allowlist values before running KDF.
- [ ] Never edit the iterations field on old hashes or rehash encoded verifiers.
- [ ] When verifying, always use the old record's count/salt.
- [ ] Rehash only upon password match, with new count and fresh CSPRNG salt.
- [ ] Never put plaintext passwords into queues/jobs or logs to rehash later.
- [ ] Use CAS on verifier revision and check auth version/state before issuing sessions.
- [ ] Never resurrect old passwords during concurrent reset/change requests.
- [ ] Pure rehash does not revoke sessions by default; change/reset must control tokens.
- [ ] Deploy readers supporting the new count before writers emit new records.
- [ ] Test binary rollback and ability to read newly created records.
- [ ] Benchmark single verify and old-verify + new-hash under concurrent load.
- [ ] Rate limit before KDF, bound concurrency and queues, measure p95/p99/CPU.
- [ ] Never return distinct errors revealing account state, count/PRF, or migration status.
- [ ] Maintain a strategy for dormant accounts and legacy cost support deadlines.
- [ ] Test mismatches, tampered metadata, malformed verifiers, races, Unicode, and infra faults.
- [ ] Monitor progress, needs-rehash, CAS conflicts, drift, and resource saturation.
- [ ] If a password was exposed, require **changing the secret**, not just rehashing.

## 27. Self-Check Questions

1. **Which algorithm is iteration count a prominent parameter of?** PBKDF2-HMAC; other algorithms have their own work factors.
2. **Why can't you simply change the round count in the DB?** The derived key was computed using the formula with the old count, so the new count will not match.
3. **To verify an old PBKDF2 hash after raising the writer policy, which count do you use?** The count stored with the old hash.
4. **When is rehashing with the new count allowed?** After valid password verification or in authorized password creation/change/reset flows.
5. **Should a fresh salt be generated when rehashing?** Yes, use a CSPRNG for the new verifier; the old salt belongs to the old record.
6. **Does doubling iterations double a password's entropy?** No. It increases computation per guess under comparable conditions.
7. **Why is an upper bound on iterations needed?** To prevent anomalous records from monopolizing CPU for too long.
8. **Why benchmark the legacy login path?** Because a single request may run both old-verification KDF and new-hash creation KDF.
9. **Does opportunistic rehashing log users out by default?** No; the secret normally does not change. Changes/resets must apply session policies.
10. **What does CAS prevent during rehashing?** Overwriting a newer password with the rehash result of an old password.
11. **If CAS fails due to a reset, may a session be issued from the pre-reset verify result?** No; credential/auth state must be re-checked or re-authentication required.
12. **Why are multi-dimensional rate limits still needed when iterations are high?** To protect the server from online abuse and credential stuffing where a pair can match on the first try.
13. **Why can't all dormant records be batch rehashed from the database alone?** Password KDFs cannot be inverted to recover plaintext.
14. **Is switching from PBKDF2 to Argon2id an iteration upgrade or an algorithm change?** An algorithm change, requiring dedicated format and cost migration.
15. **If a plaintext password was previously leaked, is raising the count sufficient?** No. The secret must be changed/revoked, with appropriate token and incident handling.

**Key Takeaway:** **Changing the iteration count** increases offline guessing cost for **newly created or upgraded verifiers**. Never edit a number in an old record: **verify using stored iterations/salt/PRF**, then create a new hash from the valid password with the **target count and fresh salt**, update atomically via **CAS**, and check state before issuing sessions. **Deploy readers before writers**, benchmark login/rehash, bound KDF load, and plan a path for legacy accounts. Iterations are a **cost parameter**—they do not replace hard-to-guess passwords, proper KDFs, denylists, MFA, rate limits, or session management.
