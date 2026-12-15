# Why Do We Need to Migrate Password Hashing Algorithms?

## 1. The Core Problem: A Password Hash That Is Secure Today May Not Be Secure Enough Tomorrow

In the **Algorithm Migration** chapter, the topic **"Why Migrate"** explains why a system must **move from an old password storage algorithm, configuration, or format to a more suitable mechanism**. Not only because newer algorithms appear, but because **threat models, hardware power, account volume, compliance requirements, and deployment architectures all change**.

The **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module helps learners understand how to store and verify passwords securely against offline guessing threats; distinguish password hashing from general encryption; compare **Argon2id, bcrypt, scrypt, and PBKDF2**; use salts, tune computational costs, upgrade hashes, and protect the login flow. Migration is the bridge between that cryptographic knowledge and **real-world system lifecycles**, where a database may hold verifiers created across many years and many application versions.

For example, a company started storing `MD5(password)` years ago. Later, the development team switched to bcrypt, and then wanted to adopt Argon2id. If they only change one line of code to "hash new passwords with Argon2id," accounts registered earlier may still carry MD5 or low-cost bcrypt hashes for years. In a future DB dump, an attacker will target **the weakest records**.

**Key takeaway:** a system cannot be evaluated by whether *the latest algorithm is enabled on the registration screen*; you must evaluate **every active password verifier in the data store** and how the system verifies them.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between algorithm migration, increasing the work factor, changing the credential format, and rotating a server-side secret.
2. Explain why hardware power and dictionary-cracking techniques alter the protection level of a KDF.
3. Identify the risks of MD5, SHA-1, plain SHA-256, unsalted hashes, and overly cheap KDF profiles.
4. Compare the pros and cons of Argon2id, bcrypt, scrypt, and PBKDF2 when making migration decisions.
5. Recognize signals indicating an urgent, planned, or organizationally mandated migration.
6. Understand why **you cannot rehash every account's password using only the old password hash**.
7. Explain the **verify-then-rehash** strategy, controlled password resets, and handling inactive accounts.
8. Design a credential store with **version, scheme, salt, and cost** sufficient for multiple configurations to coexist during the transition period.
9. Assess risks regarding downgrades, race conditions, KDF DoS, rollbacks, and data breach incidents.
10. Build a roadmap, KPIs, and migration completion criteria rather than merely swapping libraries.

## 2. What Specifically Is "Migration" Moving?

In password hashing, *algorithm migration* usually refers to changing **how password verifiers are created and verified**. In practice, there are several related changes that are not synonymous.

| Type of Change | Example | Why Is It Needed? |
|---|---|---|
| **Change algorithm** | Plain MD5/SHA-1 → Argon2id; bcrypt → Argon2id | The old algorithm does not fit the threat model or policy |
| **Increase cost parameters** | Old bcrypt cost → new cost; Argon2id increased memory/time | Adversary hardware and server capacity change |
| **Upgrade salt usage** | Unsalted hash or shared salt → unique random salt | Prevents hash sharing, lookup tables, and mass guessing optimizations |
| **Change verifier format** | Hex digest column without metadata → encoded hash with scheme/version/cost/salt | Correctly verifies each record and upgrades incrementally |
| **Change KDF version/variant** | Argon2id profile / PBKDF2 PRF per new policy | Fixes outdated profiles or meets compatibility requirements |
| **Rotate server-side pepper/key** | Old pepper key ID → new key ID | Key rotation, changing trust boundaries, or incident response |
| **Retire password path** | Password+MFA → passkey-only for eligible accounts | Reduces reliance on shared secrets, though recovery/fallback must be handled |

**Migration does not necessarily mean changing the algorithm.** A system running standard Argon2id with too low a work factor or improper concurrency limits still needs a **profile upgrade**. Conversely, an application forced to switch libraries due to runtime end-of-life may have to migrate for operational reasons, even if the old algorithm has no direct vulnerability.

### 2.1. The Ultimate Goal Is a Consistent Verification Policy

Once the process is complete, credentials still permitted for login must meet the **current security profile**, for example: an approved KDF, unique salt, benchmarked cost, readable metadata, consistent input handling, and a path for future upgrades.

Removing the `md5` import from source code should not be taken as proof of completion. Legacy accounts, old mobile APIs, separate SSO services, verifiers in secondary databases, or un-upgraded workers may still remain.

### 2.2. Hashing, Encryption, and Conversion Are Not the Same

**Password hashing** is a costly one-way derivation. The system verifies by computing/checking the corresponding verifier on the candidate password; it does not decrypt the stored hash to recover the original password.

**Encryption** has a decryption key. If a system previously stored passwords using reversible symmetric encryption, that must be treated as a separate architectural risk, evaluating the decryption key, exposed data, and the ability to purge plaintext/decrypted copies. Never propose "switching from MD5 to AES" as a standard way to store passwords.

**Proper migration** creates a new password verifier from **the original password validly provided by the user at authentication or new setup time**. It cannot recover the original password by applying another hash function on top of the old digest.

## 3. The Primary Driver: Offline Password Guessing Attacks

### 3.1. When the Credential Database Is Copied

Suppose an adversary obtains a dump containing `user_id`, stored hash, salt, and cost. Without needing to connect to the login endpoint, they can:

1. Select a dictionary of common passwords or high-probability patterns.
2. Run the same hash/KDF using a record's salt and cost.
3. Compare the computed result against the stored verifier.
4. Repeat until a guess matches or the budget runs out.

```mermaid
flowchart TD
    A["Adversary obtains credential dump"]
    B["Read scheme/salt/cost for each record"]
    C["Generate password candidates from dictionary/patterns"]
    D["Run hash or password KDF"]
    E{"Result matches stored verifier?"}
    F["Recover original password for the record"]
    G["Continue guessing or give up"]
    A --> B --> C --> D --> E
    E -- "Yes" --> F
    E -- "No" --> G --> C
```

Login API rate limiting does not apply in this guessing loop. Therefore, **a password KDF must make every attempt resource-intensive**, even when the adversary already knows the salt and parameters.

### 3.2. Why Hardware Changes Render Old Costs Obsolete

A configuration that once consumed significant server resources at deployment time can become cheaper when:

- GPUs/ASICs or specialized hardware improve throughput.
- Adversaries have access to cheaper cloud compute or self-built infrastructure.
- Cracking software and dictionaries use better prioritization.
- Many records share the same scheme, allowing batch optimization.
- Another leak reveals patterns/common passwords specific to that exact user group.

**Work factors are not permanent constants.** You must track algorithm recommendations, benchmark on deployment hardware, and monitor the threat model. In particular, pure fast KDFs/hashes like MD5/SHA-1/SHA-256 do not become secure password KDFs merely because the server runs on older hardware.

### 3.3. Weak Passwords Remain Dangerous Even with Strong KDFs

Argon2id or scrypt raises the cost per attempt, but if a user picks `123456` or a string from a breached list, an adversary may need very few candidates to guess correctly.

Hence, migration often needs to be paired with **breached-password screening on new password creation**, passphrase/password manager support, MFA, or passkeys. Do not claim that merely switching from bcrypt to Argon2id eliminates credential stuffing or phishing.

### 3.4. Salt and Cost Play Different Roles

- **Unique random salt** ensures two accounts using the same password usually have different stored hashes, reducing the ability to share precomputed results across all accounts.
- **KDF cost** forces each guess to consume proportional CPU/RAM.
- **Password entropy** determines guessing difficulty based on the password selection distribution.
- **Pepper, if present,** adds a server-side secret with its own key management model.
- **MFA/passkeys** limit the ability to gain access using only a guessed password.

Do not equate a "long salt" with a "slow KDF." A system storing only `SHA256(salt || password)` with a unique salt remains vulnerable to fast offline guessing if the password is weak.

## 4. Legacy Algorithms: Why Can't They Be Kept Forever?

### 4.1. Plain MD5, SHA-1, and SHA-256 Are Not Password KDFs

MD5 and SHA-1 are older-generation hash functions with known security issues for certain cryptographic purposes. However, the direct reason they are **unsuitable for password storage** is that they **compute too quickly and lack a corresponding memory-hard work factor mechanism**. Similarly, **plain unsalted SHA-256** or salted SHA-256 run only once is not an appropriate password hashing method.

```text
# WEAK DESIGN PATTERNS — DO NOT USE FOR NEW PASSWORDS
stored_password = MD5(password)
stored_password = SHA1(password)
stored_password = SHA256(password)
stored_password = SHA256(salt || password)  # salt helps, but still too fast
```

**An adversary does not need an MD5/SHA-1 collision to guess passwords.** Adversaries typically run dictionaries and check candidate hashes directly. Even if SHA-1 is replaced with SHA-256, if it remains a single fast hash pass, the problem of guessing low-entropy passwords **is not solved**.

### 4.2. Unsalted Hashes or Shared Salts

If the same password yields the same digest across multiple records:

- An adversary immediately sees which accounts share the same password.
- A single guessed result can unlock multiple accounts.
- Precomputed lookup tables and batch cracking strategies gain a major advantage.
- A database breach may impact more accounts than anticipated.

If a system stores a single `global_salt` for all users, it does not provide the full benefit of **a unique salt per verifier**. When migrating to a new KDF, generate a fresh independent salt via a CSPRNG, rather than reusing digests or user-identifier-derived salts.

### 4.3. Even Valid KDFs Can Be Weakly Configured

A `bcrypt` record with too low a cost or `PBKDF2` with outdated iterations does not offer the same protection as currently approved profiles. Likewise, Argon2id with overly small memory/time or scrypt with unbalanced N/r/p can yield low guessing costs.

Evaluation must be based on **algorithm + parameters + input semantics + operational context**, not just the `algorithm_name` field.

### 4.4. The bcrypt Case: Input Byte Limit

Many bcrypt implementations process up to roughly **72 bytes of input**. Some older libraries silently truncated, while others reject or exhibit version-specific behavior. If an old system only verified a prefix of the password, swapping libraries does not erase that history.

When migrating, you must know **how the legacy verifier handled bytes, Unicode, null bytes, and length**. Do not arbitrarily truncate new passwords for compatibility, nor apply new normalization rules without explicit versioning. You may need to **verify once under the old semantics**, then create a new hash from the actual password the user just entered under the new policy, with risk controls if the legacy verifier ignored the suffix.

## 5. Choosing a Migration Target: Argon2id, scrypt, bcrypt, or PBKDF2?

No single number or algorithm fits every environment. The decision should rely on the threat model, approved policy, runtime, memory/CPU cost, compatibility, and long-term plans.

| Algorithm | Key Characteristics | When to Consider Migrating To / Staying On |
|---|---|---|
| **Argon2id** | Memory-hard password KDF with memory/time/parallelism | Usually the preferred choice for new password hashing if organization and runtime allow; must benchmark concurrent RAM |
| **scrypt** | Memory-hard with N/r/p, supported across many platforms | Suitable when libraries/runtime and policy already support it; must control maxmem and concurrency |
| **bcrypt** | Long-deployed password hashing, exponential cost growth | Can continue for legacy or compatibility needs, but watch input limits and cost profiles |
| **PBKDF2-HMAC** | Uses multiple PRF/HMAC rounds, primarily CPU-bound | Suitable in environments with specific compliance or compatibility mandates; requires updated iterations/PRF |
| **Single-pass MD5/SHA-1/SHA-256** | Fast hash, not a password KDF | Do not use for storing new passwords; need a plan for existing records |

### 5.1. "Migrating to Argon2id" Is More Than Changing a Function Name

You must define at least:

- The Argon2id version/variant supported by the library.
- Memory cost, time cost, parallelism, and input limits.
- Encoding and fresh random salt generation.
- PHC/encoded hash storage format or equivalent metadata.
- p50/p95/p99 benchmarks on actual instances.
- Concurrent KDF count, RAM/CPU budget, queue, and backpressure.
- Handling modes for accounts with legacy verifiers or library version upgrades.

A profile with cost so high that servers routinely OOM or time out can open a **denial-of-service** vector across login, recovery, and password creation. Select a benchmarked profile and limit concurrency rather than simply cranking parameters as high as possible.

### 5.2. Compliance Does Not Replace Threat Modeling

Some organizations must use PBKDF2 due to specific operational or cryptographic approval mandates. One should not claim "PBKDF2 is always insecure," though you must recognize it lacks the memory-hardness of Argon2id/scrypt in typical designs, so guessing cost evaluation differs.

Conversely, do not deploy Argon2id "at all costs" if the runtime lacks a maintained library, lacks resource monitoring, or conflicts with mandatory policy. Migration decisions must document both **technical rationale and constraints**.

## 6. Signals That It Is Time to Migrate

Migration can be an emergency response, scheduled maintenance, or part of an authentication overhaul.

| Signal | Risk or Driver | Initial Action |
|---|---|---|
| MD5/SHA-1/fast hashes found in credential store | Cheap offline guessing | Prioritize stopping new weak records and inventorying legacy |
| Unsalted hashes or fixed salts | Duplicate digests / batch lookups | Change schema/algorithm for new passwords; upgrade old records when password is available |
| KDF cost low compared to current benchmarks | Adversary hardware advantage | Recalibrate profile and plan rehash |
| Evidence of credential DB leak | Adversary has hash/salt/cost for offline guessing | Trigger incident response, evaluate forced reset/rotation, don't just wait for login |
| KDF library deprecated or confirmed buggy | Technical bug / compatibility risk | Upgrade library, assess versions and previously generated data |
| Hardware/capacity changes | Can increase cost or switch profile | Re-benchmark under load and across nodes |
| New policy/compliance requirements | Old scheme no longer permitted | Finalize target profile, deadline, and completion evidence |
| Transitioning to passkeys/passwordless | Reduce active shared-secret verifiers | Design fallback/recovery, manage legacy hash lifecycle |
| Multiple services verifying credentials differently | Drift and downgrade risks | Consolidate verifiers, versioned schema, and ownership |
| Difficulty identifying scheme/salt/cost for a record | Lack of algorithm agility | Migrate metadata format, verify compatibility |

### 6.1. Prioritizing by Exposure

Not every record carries the same risk. A plan might prioritize:

1. **Privileged and sensitive accounts** with weak verifiers.
2. **Unsuitable schemes** such as unsalted fast hashes.
3. **Frequently active accounts**, as they are easy to upgrade upon legitimate login.
4. **Dormant accounts still allowed to log in**, requiring a dedicated policy.
5. Legacy apps/endpoints that still issue weak credentials even though the new UI was upgraded.

However, prioritizing active accounts does not mean **ignoring dormant accounts**; many accounts that haven't logged in for a long time still hold email/recovery links or valuable access if reactivated.

## 7. Why Can't You Just Boost Security by Re-Hashing Old Hashes?

A common mistake:

```text
# WRONG TARGET REPLACEMENT
old_verifier = SHA1(password)
new_verifier = Argon2id(old_verifier)
```

If the server only has `SHA1(password)` without the original password, re-hashing the **old hash** does not produce a verifier equivalent to `Argon2id(password)`. To log in with a password, the server would have to compute `SHA1(candidate)` and feed it into Argon2id. That preserves **the legacy layer's semantics** and can introduce specific risks, such as attacks against exposed old digests, encoding mismatches, or inconsistent two-layer implementations.

Layering a new KDF over an old digest may be considered as a **temporary defensive layer** in certain carefully evaluated designs, but it is **not a clean migration**: an adversary who already knows the old digest might still treat it as an intermediate credential; lifecycle transitions, salt/cost handling, and verification semantics differ from the original password.

**The right target:** `Argon2id(password)` from a valid password entered by the user in an authorized flow, or from a new password set by the user after secure recovery.

### 7.1. Why Can't the System Upgrade All Accounts Immediately on Its Own?

Standard password hashing does not store the original password and cannot be decrypted. If the user has not logged in and the backend only has the old verifier, **there is no information to compute a new verifier directly from the plaintext password**.

Practical options are:

- **Verify-then-rehash on successful login** using the actual candidate password.
- **Reset/set a new password** after checking sufficiently strong recovery proof.
- **Disable login with the old verifier** and transition the account to a reset-required state, especially when risk is high.
- **Migrate to passkeys/SSO** via a verified enrollment flow, retiring the old password.

Never export stored hashes to a third-party "password recovery" service to migrate. Attempting to crack real user passwords from hashes contradicts credential protection goals and creates additional privacy incidents.

## 8. Migration Is Not Just About Algorithms: Transition-Period Risks

A system supporting multiple hash schemes simultaneously can be secure when properly designed, but it can also expand the attack surface.

### 8.1. Algorithm Downgrade

If the server lets the client send `algorithm=md5` and selects verification accordingly, an attacker can try to **force the verifier onto a weak scheme**. The rule must be: **the trusted scheme is determined from the server-side credential record**, never from an unauthenticated client parameter.

```text
# WRONG: client chooses the scheme
POST /login
{"username":"alice","password":"candidate","algorithm":"md5"}

# RIGHT IN PRINCIPLE:
account = load_account(username)
record = load_credential(account)
scheme = validate_stored_scheme(record)  # trusted server-side metadata
verify(record, candidate)                 # ignore client parameter
```

**Do not automatically try every algorithm** until one returns true. If a legacy hash string has an unknown format, resolve it through metadata, migration policy, or a reset requirement; blindly probing multiple formats causes confusion, parser bugs, and bypass surfaces.

### 8.2. Indefinite Legacy Support

A "keep supporting MD5 so we don't lose users" approach without deadlines or measurement leaves weak records around forever. A plan needs **legacy inventory reduction targets**, risk-based deadlines, and forced-reset states when necessary.

Conversely, disabling all legacy verifiers immediately without prepared recovery can lock out legitimate users. That is why migration requires coordination across **security, product, and operations**, not just editing a KDF call.

### 8.3. Library Behavior Differences

An algorithm implemented across different libraries/runtimes can differ in encoding, Unicode normalization, byte limits, variant support, salt formatting, or error messages.

- bcrypt has legacy input-limit semantics.
- PBKDF2 may use HMAC-SHA1 or HMAC-SHA256 with varying iteration counts.
- scrypt has multiple ways to serialize N/r/p and enforce maxmem limits.
- Argon2 has different variants/versions/profiles.

Migration must verify against **test vectors and authorized sample records**, not just match algorithm names. Any change in preprocessing can prevent valid user passwords from verifying.

### 8.4. Untrusted KDF Costs from the Database

Credential data can be corrupted or altered by an adversary during an incident. If stored metadata allows requesting **hundreds of GiB of memory cost or unbounded iterations**, the verifier can suffer DoS.

Therefore, the parser must strictly bound scheme/version/cost/salt/digest per policy and fail safely on anomalous records, reporting technical errors **without leaking passwords**. However, it must never silently truncate cost or alter parameters and continue verifying against a different value than the hash was created with.

### 8.5. Migration and Compromised Accounts

If a user logs in successfully with an old password that was already compromised, **rehashing that exact password** into Argon2id only protects against future offline guessing; an attacker who already knows the password still knows it. Migration does not replace **account takeover detection, forced password changes, MFA, or session revocation**.

## 9. Inventorying Records and Building Migration State

Before choosing how to transition, you need to know **which verifier types exist**.

### 9.1. Inventory Matrix

| Information Needed | Why It Matters | Classification Examples |
|---|---|---|
| Scheme and variant | Points to the exact verifier needed | legacy SHA-256, bcrypt, PBKDF2, Argon2id |
| Cost and version | Assesses actual protection level | old bcrypt cost; Argon2id m/t/p; PBKDF2 iterations |
| Salt presence/length | Spots unsalted/malformed formats | unique salt, shared salt, none |
| Input encoding semantics | Prevents account lockouts on verify | UTF-8, legacy truncation, normalization |
| Account activity | Forecasts upgrade rate via login | active, infrequent, dormant |
| Account risk | Prioritizes high-privilege and sensitive accounts | standard, privileged, high-value |
| Identity flows | Identifies which endpoints still permit passwords | web/mobile/admin/API/recovery/SSO |
| Library/runtime versions | Finds clients/servers with divergent logic | auth-v1, auth-v2, stale worker |
| Credential status | Distinguishes valid, reset-required, disabled | active, legacy-allowed, reset-required |
| Owner/plan | Who is accountable for decisions | app team, platform security, SRE |

**You do not need to read or export plaintext passwords to build an inventory.** You can aggregate scheme/version/cost metadata and account states with proper access control and retention.

### 9.2. Do Not Arbitrarily Guess Metadata from Digests

A 32-character hex string might suggest MD5, but does not prove it is MD5: an old app might have stored truncated digests, custom hashes, or another representation. Similarly, a prefix that looks like bcrypt is insufficient to trust its contents.

For old records lacking metadata, rely on **confirmed schema contracts and deployment history**; if it cannot be reliably determined, prefer a reset-required state. Do not guess via regex and accept logins.

### 9.3. Designing Explicit States

```text
credential_state =
    CURRENT             # current scheme/cost/format
    LEGACY_REHASHABLE   # still temporarily verified, upgraded after verify
    RESET_REQUIRED      # no longer permitted to verify using old scheme
    DISABLED            # account cannot authenticate with password
```

All policies should be **server-enforced**. Hiding the password field on the frontend does not disable old API paths. A passkey-only account may no longer have a password hash, but appropriate recovery/fallback must be ensured.

## 10. Versioned Schemas: The Foundation for Multiple Future Migrations

If a table only stores `password_hash CHAR(32)`, it lacks space for an Argon2id encoded string, version, salt, and work factor. A flexible schema lets **multiple profiles coexist safely** during transition.

### 10.1. Conceptual Schema Example

```sql
-- Illustrative SQL structure, not an automated migration script.
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    scheme VARCHAR(40) NOT NULL,
    encoded_hash TEXT NOT NULL,
    profile_version INTEGER NOT NULL,
    credential_version BIGINT NOT NULL,
    credential_state VARCHAR(24) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

For Argon2id, a PHC string can store scheme/version/memory/time/parallelism/salt/digest in a single encoded value. For bcrypt, the modular-crypt-style string typically contains variant/cost/salt/digest. For custom-schema PBKDF2/scrypt, store complete PRF, iterations or N/r/p, salt, and digest.

**You do not always need to split every parameter into separate columns.** What matters is that the verifier can identify the exact approved scheme/cost/encoding, while the database/telemetry can aggregate migration stats without exposing full hashes.

### 10.2. Schema Invariants

- Each credential belongs to **one account** and has a defined state.
- Includes a **version** to perform conditional updates against races.
- Current data cannot be overwritten by an old profile during rollout/rollback.
- Never store plaintext passwords or decryptable encrypted passwords solely for migration.
- Every new record has a unique salt from a CSPRNG per the approved KDF library.
- Hash strings and metadata are parsed with a **scheme/cost/version allowlist**, with length limits.
- `scheme/profile_version/state` can be aggregated rather than extracting full credentials.

### 10.3. Why Algorithm Agility Matters

A system with **algorithm agility** can:

1. Verify a record accurately using the profile that created it.
2. Recognize which records no longer meet policy.
3. Create a new hash using the current profile when a valid password is available.
4. Maintain compatibility while rolling out across regions/versions.
5. Disable legacy schemes after reaching migration milestones.

Agility does not mean **letting clients or users pick weak algorithms**. It is the ability to handle change **within server-side policy**, with a controlled upgrade path.

## 11. Primary Strategy: Verify-Then-Rehash on Valid Login

This is usually the least disruptive transition path for active accounts. Basic sequence:

1. User submits candidate password over **TLS to the trusted Auth service**.
2. Server looks up stored credential and reads **verified** scheme/format/cost.
3. Uses legacy verifier **only when the account is eligible** to check the password.
4. On mismatch, return login failure per policy; never generate a new hash from a wrong password.
5. On match, check account/risk/MFA per the authentication flow.
6. Check whether the record needs rehashing under the current profile.
7. Generate a **new policy-compliant Argon2id/scrypt/bcrypt/PBKDF2 hash** from the verified candidate password with a fresh salt.
8. Update the DB via compare-and-swap (CAS) or a credential-version-checked transaction.
9. Continue session management per policy; emit an audit event containing no passwords/hashes.
10. Subsequent logins use only the new verifier if the update committed successfully.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant DB as Credential store
    participant V as Legacy verifier
    participant K as Current password KDF
    U->>A: Login + candidate password over TLS
    A->>DB: Fetch scheme, hash, version
    DB-->>A: Legacy credential record
    A->>V: Verify under legacy semantics
    V-->>A: MATCH or MISMATCH
    alt Mismatch
        A-->>U: Login failed per policy
    else Match and account eligible
        A->>A: Check account policy, MFA/step-up
        A->>A: Check if rehash needed?
        A->>K: Hash password with current profile + fresh salt
        K-->>A: Encoded new hash
        A->>DB: CAS UPDATE WHERE old credential_version
        DB-->>A: Updated or Conflict
        A->>A: Issue session if all conditions met
        A-->>U: Login result
    end
```

### 11.1. Why Is Rehashing at Login Beneficial?

At that moment, the application **already has the real candidate password** and has verified it matches the old credential. Users do not need to remember a new technical step or submit passwords over another channel.

Critical requirement: generate the new hash **only after successful verification**, and never write passwords to logs, queues, telemetry, error reports, or durable async jobs. The candidate password should exist only within the request's trust boundary, with the shortest reasonable lifetime.

### 11.2. Do Not Run Two Unbounded KDFs on Every Login

A migration login may have to run:

- **Legacy verify**: bcrypt/PBKDF2/legacy algorithm.
- **Current hash**: Argon2id or another profile.

This increases CPU/RAM usage and can be abused for DoS if the server computes a new hash on invalid requests. **Rehash only after successful verification**, cap concurrent KDFs, and use bounded queues/backpressure.

If login must finish within a specific SLA, plan budgets/timeouts and handle cases where rehashing cannot run. Never push raw passwords to a message broker to "rehash a few hours later." Keep the old credential temporarily and retry the upgrade on the next successful login, within approved deadlines and policies.

### 11.3. Rehashing Is Not Necessarily a Password Change

**Transparent rehash** keeps the user's password unchanged while changing verifier storage. It does not automatically mean the password changed or that the user proved a new factor.

Therefore, it is not mandatory by default to revoke all sessions simply because the **KDF profile was upgraded**; that is a risk-model decision. Conversely, if the password actually **changed/reset** or an account takeover is detected, session/refresh-token revocation policies may need to be stricter.

## 12. Pseudocode for Multi-Scheme Migration

The following snippet is **Python pseudocode**, assuming no specific library API or production schema. It focuses on establishing **trust boundaries, outcome classification, rehashing from the original password, and CAS updates**.

```python
from enum import Enum, auto

class VerifyResult(Enum):
    MATCH = auto()
    MISMATCH = auto()
    RESET_REQUIRED = auto()
    INTERNAL_ERROR = auto()

def authenticate_with_migration(
    username, password_candidate, credential_store,
    legacy_verifier, current_hasher, policy, kdf_budget
):
    # Outer boundary must handle TLS, input size, rate limit,
    # anti-enumeration, request lifecycle, and logging redaction.
    account = credential_store.find_account(username)
    if account is None:
        return policy.public_login_failure()

    record = credential_store.read_credential(account.user_id)
    if record is None or record.state == "DISABLED":
        return policy.public_login_failure()

    # Trusted data comes from the DB, not from the client.
    if not policy.allowed_record_scheme_and_parameters(record):
        policy.audit_code("BAD_CREDENTIAL_PROFILE", account.user_id)
        return policy.credential_recovery_required()

    if record.state == "RESET_REQUIRED":
        return policy.credential_recovery_required()

    with kdf_budget.reservation():
        outcome = legacy_verifier.verify_by_record(
            record, password_candidate
        )

    if outcome == VerifyResult.MISMATCH:
        return policy.public_login_failure()
    if outcome == VerifyResult.RESET_REQUIRED:
        return policy.credential_recovery_required()
    if outcome != VerifyResult.MATCH:
        return policy.internal_auth_error()

    # After MATCH, account status and MFA steps remain mandatory.
    policy.require_account_eligible(account)
    policy.require_mfa_or_step_up_when_needed(account)

    if policy.needs_rehash(record):
        try:
            with kdf_budget.reservation():
                # KDF library generates fresh salt using current profile.
                new_hash = current_hasher.hash(password_candidate)

            credential_store.cas_update(
                user_id=account.user_id,
                expected_version=record.credential_version,
                new_scheme=policy.current_scheme,
                new_encoded_hash=new_hash,
                new_profile_version=policy.current_profile_version,
            )
            # On CAS conflict, reload and evaluate current record.
            # Do not overwrite a concurrent password change.
        except RecoverableMigrationError:
            policy.audit_code("MIGRATION_DEFERRED", account.user_id)
            # Proceed only if legacy login is still permitted by policy.
            if not policy.may_defer_rehash(record):
                return policy.credential_recovery_required()

    return policy.issue_session_if_all_auth_factors_satisfied(account)
```

### 12.1. What the Pseudocode Leaves Unresolved

- `legacy_verifier.verify_by_record` must be implemented and tested per format; `Legacy` is not a single generic algorithm.
- `policy.require_mfa_or_step_up_when_needed` must have an explicit challenge/failure flow, not a symbolic call followed by login.
- Transactions/CAS must handle races and update states accurately. Never assume every conflict means success.
- Distinguish **KDF/DB errors** from **wrong passwords**; never issue a session when verification status is unknown.
- A real implementation requires memory/CPU bounds, request cancellation, and retry policies.
- Hash creation during migration must never persist passwords into durable background jobs or logs.
- Pseudocode must not be copy-pasted into production since it lacks imports, classes, and concrete APIs.

**Core message:** the legacy verifier is used solely to **validate the submitted candidate**; the new password hash is derived using the **target profile from that candidate**, not from the old encoded hash.

## 13. Concurrency: Login, Password Change, and Migration Can Run Simultaneously

### 13.1. A Dangerous Race Condition

Suppose a user has credential version `v10`:

1. Request A logs in with the old password, verifies successfully, and starts Argon2id rehashing.
2. Request B changes the password to a new one, updating the credential to `v11`.
3. Request A finishes the slow KDF and overwrites the hash with **the old password's** hash if the update is unconditional.
4. Result: the changed password is reverted, causing both a security flaw and a broken UX.

**Never use** an unversioned `UPDATE account_credentials SET encoded_hash = ... WHERE user_id = ...` for background/login rehashing.

### 13.2. Compare-and-Swap on Credential Version

SQL example:

```sql
-- Illustrative SQL: rehash from password verified at version 10.
UPDATE account_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_encoded_hash,
    profile_version = :new_profile_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_credential_version
  AND credential_state = 'LEGACY_REHASHABLE';
```

The application must **check the affected row count**. If 0, a change occurred or the record is no longer eligible: reload current state rather than overwriting. Distinguish between a record rehashed by another request versus a **changed password** or disabled account.

Some systems use row-level locks or appropriate transactions instead of CAS. Either way, **a password-change event must never be overwritten by a rehash of the old password**.

### 13.3. Credential Version Differs from Auth Epoch

Two separate versions can exist:

- `credential_version`: prevents races when writing hashes, supporting migrations and metadata updates.
- `auth_epoch`/`session_version`: binds session/token validity upon password changes, recovery, or incidents.

**Do not conflate** the two if session revocation policies differ. If every rehash inadvertently increments the auth epoch, users could be mass-logged out during migration even though their password never changed. If a password change fails to increment the session epoch when policy requires it, old tokens might remain valid.

## 14. Inactive Accounts: Limits of Rehash-on-Login

Verify-then-rehash has an inherent design limitation: **accounts that do not log in are not upgraded**.

### 14.1. Dormant Accounts Still Pose Risk

An account that hasn't logged in for years may still retain access to personal data, billing, linked email, or API access. If its stored hash remains weak, an attacker who obtains the DB can guess the password and attempt access once the account becomes active—or immediately if nothing stops them.

You cannot use "90% of logins were served with Argon2id" to conclude **90% of credential records have migrated**: active users generate most logins but do not represent all accounts.

### 14.2. Practical Strategies

| Scenario | Approach | Trade-offs |
|---|---|---|
| Infrequently used account, legacy still permitted for a limited window | Rehash on successful login | Maintains weak-hash surface until login |
| Dormant account with very weak verifier | Mark `RESET_REQUIRED`, require secure recovery before login | Higher friction and support cost |
| Evidence that credential DB was leaked | Consider forced reset, session revocation, and incident response | Do not simply wait for users to return |
| Privileged account or sensitive system | Require step-up/migration within a shorter window | Requires tight recovery and support workflows |
| Passkey/SSO-only account, password login closed | Remove old verifier after evaluating retention/rollback | Recovery/password fallback must genuinely have no bypass path |
| Account whose legacy format cannot be verified | Disable legacy login, route to new setup | Requires sufficiently strong proof of account ownership |

### 14.3. Resets Must Also Be Secure

A password reset used for migration must have:

- A high-entropy CSPRNG token, specific scope, finite TTL, **single-use**.
- A verified recovery channel evaluated against risk level.
- User enumeration protection, rate limiting, and appropriate CSRF/Origin policies.
- New password checking against policy and breached password lists.
- A new KDF hash with fresh salt, transactional update, and session/refresh token revocation when needed.
- Change notification and audit logs containing neither passwords nor raw tokens.

Never email a "new password," never decrypt old passwords, and never create an MFA bypass to rescue migration.

## 15. Migrating Peppers and Server-Side Secrets Differs from KDF Migration

Some systems use a **pepper**: a server-side secret kept outside the password database, combined into deriving or protecting the password verifier. A pepper is an **additional defense layer**, not a replacement for unique salts or the work factor of Argon2id/bcrypt/scrypt/PBKDF2.

### 15.1. Why Consider Peppers When Changing Algorithms?

If the new profile uses a different KDF or the pepper design changes, the server may need to distinguish **key IDs** between old and new records. If a pepper is compromised, merely raising the KDF cost will not necessarily negate the impact of the key exposure.

However, **not all systems use a pepper**, and there is no single universal pepper protocol across password hashing libraries. Analyze the active design before deciding how to rotate.

### 15.2. Questions to Address

- Does the pepper live in KMS/HSM, a secret manager, or application memory?
- Does the verifier store `pepper_key_id` or an equivalent profile?
- Can old records be verified with the old key without putting raw keys into logs?
- When can the old key be retired from verification scope?
- Do any sessions, backups, or apps still require the old key?
- If both the pepper and the password hash database were exposed, how does the incident affect users?
- Does the rotation workflow force users to authenticate or reset to generate a new verifier?

**Never store the pepper directly in the same database as the password hashes** and call it an independent secret layer. A key sitting in the same dump loses separation benefits.

### 15.3. Do Not Slap On an HMAC Layer and Call It Migrated

A system might be designed to apply HMAC with a server-side secret after the password KDF. Correctness requires examining **ordering, encoding, key management, and legacy-version verification**. An ad-hoc hash/HMAC wrapped around a stored hash does not directly fix legacy password entropy, salt/cost quality, or compromised accounts.

During migration, prefer vetted libraries and an **explicit verifier/version contract** over inventing hard-to-audit "hash wrapping" schemes.

## 16. Operational Costs: Strong Profiles Without Taking the Server Down

### 16.1. Why Can Upgrading KDFs Cause DoS?

KDFs are designed to make password trials resource-intensive. If login traffic spikes or comes under attack, the server bears that cost too. Migration can also force a valid login to run **two operations**: legacy verify and new hash.

Consider a hypothetical Argon2id profile with a **64 MiB** memory cost per operation and a pod allowing **12 concurrent operations**:

```text
Estimated memory cost portion:
64 MiB/verify × 12 verifies = 768 MiB

If a node runs 5 such pods:
768 MiB/pod × 5 pods = 3840 MiB (m cost alone)
```

This figure **excludes** runtime memory, stacks, native allocators, caches, DB connections, request buffers, or the OS. On containers with RAM limits below real demand, pods can OOM; with saturated CPU, login p95/p99 latency spikes.

That is why "just set Argon2id memory/time as high as possible" **is not a safe strategy**. Profiles must be benchmarked against **real hardware and concurrency**, with admission control and overload protection.

### 16.2. Metrics to Measure Before Enabling Rollout

| Metric | What Decision It Informs |
|---|---|
| p50/p95/p99 verify latency by scheme/profile | Actual latency of each verifier type |
| Rehash latency and rehashes/second | Capacity to process migration volume |
| Active KDF tasks and queue depth | Whether pools are saturating or bottlenecking |
| Peak RSS, memory bandwidth, OOM count | Whether RAM suffices under concurrent load |
| CPU saturation and throughput | Whether work factor fits current instances |
| Login success/errors post-rollout | Whether migration is locking out users or causing timeouts |
| Errors by library/runtime version | Whether encoding/format discrepancies exist |
| Retry/cancellation behavior | Whether canceled requests still consume KDF resources |
| Remaining legacy credentials | True account-level migration progress, not just requests |

### 16.3. Admission Control Must Have No Bypass Paths

- Cap concurrent KDFs according to memory/CPU budgets.
- Use bounded queues; avoid queuing unbounded work until OOM.
- Rate-limit and detect brute-force/credential stuffing across multiple dimensions.
- Never let clients pick cost/scheme or force verification of absurd parameters.
- Never run rehash on a wrong password.
- Never fall back to MD5/SHA-1 or issue sessions if KDF times out.
- Define an explicit policy when rehash fails after **legacy verify succeeded**: deferring rehash may be acceptable during the allowed window, or require reset if deadlines/risk forbid deferral.

### 16.4. Separate Queue Wait from KDF Runtime

A "slow login" chart can combine queue wait, DB lookup, MFA, KDF verify, and KDF rehash. Measuring only total request latency can mislead teams into thinking the algorithm is too slow when **concurrency** is the real bottleneck.

Monitor granularly **without logging passwords**, full hashes, or tokens in metrics. Algorithm names or profile versions can usually be recorded as normalized identifiers; never use encoded hashes as metric tags.

## 17. Planned Migration vs. Database Leak Response

### 17.1. Planned Migration

When there is no evidence of DB compromise, an organization can use a phased roadmap:

- Block new credential creation with weak algorithms.
- Enable legacy verifier support with deadlines and guardrails.
- Verify-then-rehash on valid logins.
- Track remaining legacy volume and error rates.
- Handle dormant accounts per policy.
- Progressively retire old algorithms after deadlines and compatibility tests.

**Goal:** raise verifier quality with the lowest reasonable disruption.

### 17.2. If a Hash Dump May Have Leaked

When adversaries may have taken a dump **before migration**, rehashing in the current database **does not make the old dump vanish**. Adversaries can still crack passwords from the old snapshot and try discovered passwords.

Therefore, a **separate incident response** is required, potentially including:

1. Determining scope, timeframe, and scheme/cost of exposed records.
2. Assessing cracking likelihood and exposure window.
3. Requiring password changes/resets for affected accounts based on risk.
4. Detecting password reuse/credential stuffing and enabling MFA/passkeys appropriately.
5. Revoking sessions, refresh tokens, reset tokens, or API credentials if the threat model dictates.
6. Rotating peppers/keys on evidence of compromise, with a compatibility plan.
7. Upgrading algorithms for new credentials and auditing all remaining legacy verifiers.
8. Issuing notifications and fulfilling legal/privacy obligations based on incident scope.

**Never declare safety solely because "the DB is now Argon2id."** If original passwords were in an old dump and got cracked, accounts remain at risk until those passwords are changed or those auth paths are disabled.

### 17.3. Distinguishing Hash Migration from Session Revocation

Password hashes and sessions/tokens have different lifecycles:

- Rehashing the same password usually does not automatically invalidate old tokens.
- Password changes/resets may require incrementing the auth epoch and revoking refresh tokens/sessions.
- Closing password login in favor of passkeys requires reviewing legacy APIs and recovery.
- An issued JWT may remain valid until `exp` if resource servers only check signatures, even after the Auth service changed the password hash.

When evaluating post-incident migration, always check **revocation capability at the resource servers consuming tokens**, not just the credential table state.

## 18. An Implementable and Controlled Migration Roadmap

```mermaid
flowchart TD
    A["Inventory scheme/cost/format and endpoints"]
    B["Threat model + target KDF policy"]
    C["Benchmark, versioned schema, legacy tests"]
    D["Stop creating new legacy hashes"]
    E["Pilot verify-then-rehash + CAS"]
    F["Monitor errors, RAM/CPU, progress"]
    G{"Guardrails met?"}
    H["Fix bugs or safe rollback"]
    I["Expand rollout by cohort"]
    J["Dormant/high-risk accounts: reset/enroll"]
    K["Retire legacy verifiers and clean credentials"]
    L["Verify remaining rate + audit"]
    A --> B --> C --> D --> E --> F --> G
    G -- "No" --> H --> C
    G -- "Yes" --> I --> J --> K --> L
```

### Phase 0 — Inventory and Target Lock

Identify all stored verifiers, profiles, accounts, and endpoints. Classify risks: unsalted fast hashes, low bcrypt cost, unversioned formats, old libraries, or compliance mandates.

Select a target scheme and profile with a **benchmarked resource budget**. State clear completion criteria: e.g., no credentials can use MD5 for login and all new password creation flows use the current profile.

### Phase 1 — System Preparation

- Deploy versioned schema and allowlisted parsers.
- Write test vectors for legacy schemes reflecting real behavior.
- Support both old and new verifiers simultaneously, while **creating** only new target verifiers.
- Ensure all nodes/clients/servers understand the new format before broad rollout.
- Add CAS/transactions preventing overlapping updates.
- Add metrics and redaction so passwords never leak into telemetry.
- Test login, password change, reset, SSO/password fallback, and mobile/admin APIs.

### Phase 2 — Canary and Load Testing

Select a small yet representative slice of accounts/traffic, measuring login success and KDF pool capacity. Use synthetic credentials for stress/race testing. Do not let testing weaken minimum security standards.

Proceed only when error rates, p95/p99 latency, memory usage, OOMs, and auth behavior stay within guardrails. The goal is not merely "new hash created successfully," but **"new hashes verify across all instances and after restarts/deployments."**

### Phase 3 — Expansion and Dormant Account Handling

Enable verify-then-rehash by cohort/risk, tracking remaining legacy at **account-level**. Design reset flows with strong recovery for accounts that never log in or use disallowed profiles.

For sensitive or potentially exposed accounts, consider shorter deadlines and forced resets. Never silently email plaintext passwords or ask support to "read the old password."

### Phase 4 — Retiring Legacy and Proving Results

Disable a legacy verifier only when:

- No records permitted to log in rely on that scheme, or remaining records are in `RESET_REQUIRED`/disabled states.
- All endpoints enforce the same policy.
- No old regions/workers regenerate weak hashes.
- Rollbacks can handle new hashes without silently downgrading.
- User impact and recovery channels are ready.
- Technical and policy reports prove the system state.

**Migration is not finished simply by releasing a software version.** It is finished when the **set of still-usable credentials** meets the agreed criteria.

## 19. Observing Progress Without Collecting Passwords or Hashes

### 19.1. Minimum KPI Set

| Metric | Definition | Key Considerations |
|---|---|---|
| **Eligible credential coverage** | Current credentials / total credentials permitted for password login | Account-level denominator, not request count |
| **Remaining legacy count** | Accounts still holding usable legacy verifiers | Break down dormant/high-risk accounts |
| **Rehash success rate** | Successful CAS updates / eligible rehash opportunities | Separate conflicts, timeouts, KDF errors |
| **Forced-reset completion** | Accounts completing reset / accounts flagged for reset | Affected by recovery channel reliability |
| **Login success** | Valid logins succeeded / valid login attempts | Bot traffic skews denominators |
| **p95/p99 verify + rehash latency** | Processing time distribution by scheme/profile | Separate queue wait from KDF runtime |
| **Peak RAM/OOM** | Resource usage during migration | Measure host/pod-wide, not just worker |
| **Credential upgrade regression** | Wrong-format rehash, legacy fallback bugs, password change races | Requires synthetic end-to-end tests |
| **Legacy hash creation rate** | New credentials created with old profiles | Post-cutover target: zero |
| **Security incident signal** | Confirmed ATO/credential stuffing events | Rare; do not attribute every shift to migration |

### 19.2. Hypothetical Coverage Calculation Example

Suppose 100,000 accounts are permitted to log in with a password:

```text
CURRENT Argon2id:         71,000 accounts
LEGACY low-cost bcrypt:   24,000 accounts
RESET_REQUIRED:            5,000 accounts
-----------------------------------------
Total accounts evaluated: 100,000 accounts

CURRENT coverage across all these accounts: 71%
Remaining LEGACY_REHASHABLE: 24%
RESET_REQUIRED: 5%
```

**71%** does not mean "only 29% remain" in the same sense: the reset-required group **can no longer log in with legacy verifiers**, yet still has not set new credentials. To assess risk, report separately:

- Accounts allowed to log in immediately with an old profile.
- Accounts blocked from password login until reset.
- Accounts holding current credentials.
- Accounts moved completely off passwords (passkey/SSO), noting whether fallbacks remain.

**Do not divide Argon2id-verified logins by total logins** as a proxy for migrated accounts. Frequent users generate far more logins than dormant users.

### 19.3. Do Not Log Full Verifiers for Dashboards

To track progress, you only need `scheme`, `profile_version`, `credential_state`, and authorized counts. Never send `encoded_hash`, salts/digests, candidate passwords, OTPs, or reset tokens into analytics systems.

Even usernames/emails in dashboards require minimization and access-control review. For investigating specific accounts, use a separately permissioned audit store without raw credential material.

## 20. Case Study: "Switched to Argon2id" Yet Still Vulnerable

A hypothetical platform has 2 million accounts:

- 25% old accounts store unsalted `SHA1(password)`.
- 60% use low-cost bcrypt, with some affected by 72-byte legacy truncation.
- 15% use the current Argon2id profile.
- Developers updated signup to Argon2id and declared "all passwords have been upgraded."
- An old mobile API still invokes a SHA-1 verifier, and some reset endpoints generate bcrypt.
- There is no schema/version metadata; the server selects formats by hash string length.
- The login service runs 12 concurrent KDFs on pods with low RAM limits.
- Dormant accounts untouched for nearly a year make up a significant share.

### 20.1. Why Is the Claim of Completed Migration False?

1. **Most stored verifiers are still legacy**, because new signups do not alter existing records.
2. **Mobile/reset APIs still emit weak hashes**, meaning legacy inventory may keep growing.
3. **Guessing schemes by digest length** misidentifies formats and creates downgrade surfaces.
4. **Dormant accounts do not auto-migrate** when only login rehash is enabled.
5. **Legacy truncation** can alter verification behavior upon library switches.
6. **Unbenchmarked KDF concurrency** risks OOMs or timeouts as cost rises.
7. **Missing CAS** lets old-password rehashes overwrite new passwords during races.

### 20.2. Risk-Based Remediation Plan

**Step 1:** Inventory records and endpoints, recording `legacy_sha1`, `bcrypt`, `argon2id`, profiles/costs, and trusted data sources. Avoid arbitrary regex guessing.

**Step 2:** Halt all **legacy hash creation** paths, configure the target KDF and versioned schema. If a scheme is too weak and risk is high, prepare forced resets instead of indefinite legacy logins.

**Step 3:** Implement metadata-driven per-record verification, check encoding/legacy semantics, and rehash only successfully verified passwords with fresh salts. Use CAS to prevent overwriting password changes.

**Step 4:** Establish KDF worker budgets, rate limits, bounded queues, and OOM/latency monitoring. Test on synthetic workloads under attack conditions.

**Step 5:** Design reset/recovery for dormant accounts or accounts barred from SHA-1, prioritizing privileged and sensitive-data accounts.

**Step 6:** Track account-level coverage and usable legacy counts, retiring legacy verifiers once criteria are met. Verify rollbacks and ensure old APIs do not reintroduce weak hashes.

### 20.3. What If the SHA-1 Dump Already Leaked?

Rehashing today does not erase a prior SHA-1 dump. Adversaries may have already cracked some passwords. You need **incident response**: triage affected accounts, force resets where appropriate, detect credential stuffing, enforce MFA/passkeys, revoke sessions, and fulfill notification obligations. Migration is part of recovery, not a substitute for incident handling.

**Lesson:** changing code to generate new hashes is only the **beginning**. Security outcomes depend on the state of all living verifiers, alternate auth paths, and rollout quality.

## 21. Common Misconceptions and Anti-Patterns to Avoid

| Misconception | Reality |
|---|---|
| "Swapped signup function, so migration is done" | Old credentials don't change on their own; measure stored-record coverage |
| "Can decrypt hashes to rehash them" | Password KDFs are one-way; need valid password or reset |
| "`Argon2id(old SHA-1 hash)` is always equivalent to `Argon2id(password)`" | That is a different verifier keeping legacy semantics, not a clean migration |
| "Longer salt fixes fast SHA-1" | Salt stops sharing/precomputation, does not add slow work factor |
| "SHA-256 is always stronger than bcrypt" | Plain SHA-256 is too fast for passwords, unlike bcrypt's purpose |
| "Valid bcrypt never needs migration" | Cost, runtime support, and input limits can become outdated |
| "PBKDF2 is always weak/forbidden" | Must consider PRF, iterations, constraints, and approved policy |
| "Highest Argon2id cost is always best" | Excessive cost causes OOM/DoS; requires benchmarking/admission control |
| "Client picks verifier algorithm for server" | Scheme comes from trusted server metadata |
| "Trying every verifier sequentially improves compatibility" | Causes ambiguity/downgrades and parser errors |
| "Migrate all accounts via background job without users" | No plaintext password exists to directly build new hashes |
| "Waiting for users to log in is enough" | Dormant/high-risk accounts may retain legacy forever |
| "Login rehash and password change are the same" | Rehash keeps password; change alters password with different session policy |
| "Must log out all sessions after rehash" | Not by default; policy-dependent, don't confuse credential version with auth epoch |
| "Strong current DB renders old dump worthless" | Adversaries can keep cracking the old snapshot |
| "No CAS needed since only hash column updates" | Rehash can overwrite a newly changed password |
| "Rollback means writing weak hashes again" | Rollback must stay compatible with verifying new hashes without downgrading |
| "Online rate limits stop offline cracking" | Adversaries with a DB dump never call the login API |
| "No MD5 in source code means no MD5 credentials" | DB records, old workers, and secondary APIs may still hold them |
| "MFA makes legacy hashes irrelevant" | MFA helps, but recovery/legacy endpoints/DB leaks still carry risk |

## 22. Pre-Migration and In-Flight Checklists

### 22.1. Before Deployment

- [ ] Clear threat model documented: offline guessing, credential stuffing, database leak, recovery, and sessions.
- [ ] Inventoried scheme/version/cost/salt of all still-used password verifiers.
- [ ] Identified all endpoints creating or verifying passwords: web, mobile, admin, reset, SSO fallback.
- [ ] Categorized active/dormant/privileged accounts and credential states.
- [ ] Selected policy-approved target KDF/profile: Argon2id, scrypt, bcrypt, or appropriate PBKDF2.
- [ ] Benchmarked KDF profile for CPU/RAM/latency under realistic concurrency.
- [ ] Schema/encoded hash captures scheme/cost/salt/version with parameter-bounding parsers.
- [ ] Legacy verifiers have test vectors covering encoding, bcrypt 72-byte behavior, PBKDF2 PRF, and formats.
- [ ] No passwords, full hashes, peppers, or tokens written to telemetry/queues/logs.
- [ ] Safe reset and account recovery path prepared for dormant or reset-required accounts.
- [ ] Dedicated incident response plan if hash DB was exposed, beyond merely rehashing.

### 22.2. During Execution

- [ ] All new credential creation paths use the approved profile and fresh salts.
- [ ] Verification scheme/parameters come from server-side trusted metadata, never the client.
- [ ] Rehash runs only after candidate password validly verifies.
- [ ] New hash computed from actual password, not from old stored digest.
- [ ] CAS or transaction prevents rehashes from overwriting password changes.
- [ ] Enforced KDF concurrency caps, RAM budgets, bounded queues, rate limits, and backpressure.
- [ ] No sessions issued on technical verification errors or unclear account states.
- [ ] Migration failures and login mismatches distinguished in internal telemetry.
- [ ] Token/session revocation tied to password change/recovery/incidents, not confused with transparent rehash.
- [ ] Monitoring p95/p99 KDF, OOMs, login success, and account-level legacy remaining.
- [ ] Rollback can verify new hashes without recreating weak ones.
- [ ] No legacy endpoints continue generating non-compliant hashes.

### 22.3. Before Declaring Completion

- [ ] No legacy verifiers **permitted for login** remain outside time-bound approved exceptions.
- [ ] Dormant legacy accounts are marked reset-required/disabled or handled per policy.
- [ ] Account-level coverage stats and exceptions audited.
- [ ] Legacy regions/mobile/admin/APIs enforce policy with no downgrade paths.
- [ ] Recovery, passkey/SSO fallbacks, MFA, and session revocation cannot be bypassed.
- [ ] Current KDF profile meets capacity and reliability guardrails.
- [ ] Executed end-to-end, concurrency, malformed hash, and rollout/rollback tests.
- [ ] Assigned owner, periodic cost review schedule, and next migration plan.

## 23. Self-Check Questions

1. Why is storing passwords with plain MD5/SHA-1 more dangerous than a dedicated password KDF against offline attacks?
2. Why does adding a unique salt not make `SHA256(salt || password)` a sufficiently slow KDF?
3. What changes can trigger a migration even if the current algorithm hasn't been broken?
4. How does algorithm migration differ from work-factor migration, pepper rotation, and session management?
5. Why isn't `Argon2id(SHA1(password))` an equivalent conversion to `Argon2id(password)`?
6. Why can't all dormant accounts be migrated solely by a job scanning stored hashes?
7. In verify-then-rehash, should generating the new hash happen before or after verifying the old password?
8. Why is a fresh salt created during rehash while verification must reuse the stored salt/cost?
9. Why must clients never pick the verifier scheme for their own login request?
10. If a record has an excessively large cost or is malformed, how should the verifier respond?
11. For legacy bcrypt, what discrepancies can the 72-byte limit cause when changing runtimes?
12. Must an account using PBKDF2 due to compliance policy always migrate to Argon2id?
13. Which Argon2id/scrypt parameters need benchmarking alongside concurrency and RAM?
14. Why can a rehash login consume more RAM/CPU on the server than a normal login?
15. What bug can concurrent login rehash and password change requests cause, and how does CAS solve it?
16. What distinct goals do credential version and auth epoch serve?
17. What viable migration paths exist for an account that hasn't logged in for three years?
18. If an old database dump was leaked, does rehashing current records protect old passwords from being cracked on that dump?
19. Why does login API rate limiting fail to stop offline cracking of a DB dump?
20. Can the share of logins using Argon2id replace the share of migrated credential accounts? Why or why not?
21. During a rollback, why must the server never be instructed to write MD5 again for compatibility?
22. When should you force a password reset instead of keeping legacy verifiers active?
23. How do you prove no old mobile/admin APIs or stale workers are still issuing weak credentials?
24. Which security, usability, and operational metrics must a successful migration measure?

**Remember:** **Password hashing migration is necessary because verifier security is a property that shifts over time, risk, and implementation—not an immutable algorithm label.** Fast or unsalted hashes, outdated work factors, unsupported libraries, database leaks, and passwordless initiatives can all render old policies inadequate. Proper migration inventories every credential, stops creating weak hashes, performs verify-then-rehash from real passwords with fresh salts/costs, handles dormant accounts via secure recovery, prevents races and downgrades, controls CPU/RAM, plans compatible rollbacks, and measures legacy records **still permitted to log in**. Argon2id, scrypt, bcrypt, and PBKDF2 deliver their intended protection only when configured, operated, and upgraded responsibly.
