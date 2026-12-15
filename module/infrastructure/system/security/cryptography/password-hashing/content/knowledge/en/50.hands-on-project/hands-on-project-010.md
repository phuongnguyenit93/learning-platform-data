# Finalizing the Password Security Dossier

## Project Objective

You are the engineer responsible for account security of a web service supporting registration, login, and password reset. The development team needs a technical dossier clear enough to implement, operate, and audit password storage.

In this project, you will make decisions on the hashing algorithm, cost parameters, data structures, verification flow, legacy hash upgrades, and login protection controls. The deliverable is a **password security dossier** ready to hand over to developers and operators.

Upon completion, you must be able to:

- Explain why passwords must be hashed with a dedicated function rather than encryption or plain SHA-256.
- Select and justify Argon2id, bcrypt, scrypt, or PBKDF2 according to system requirements.
- Store salts and parameters alongside hashes in an identifiable, upgradeable format.
- Build controlled registration, login, and password-change flows.
- Migrate legacy hashes when users log in successfully without needing to know the original password.
- Test correctness, resource limits, and incident-response readiness.

## 1. Context and Threat Model

Assume the service offers these features:

1. Users register with email and password.
2. Users log in with a password, optionally combined with MFA.
3. Users change their password while logged in.
4. Users reset their password via a link sent to a verified channel.
5. The system currently holds some legacy accounts using bcrypt or PBKDF2; new accounts must use the current algorithm.

### Assets to Protect

| Asset | Primary risk | Requirement |
|---|---|---|
| User passwords | Exposure via databases, logs, traces, or backups | Never store or log plaintext passwords |
| Password hashes and salts | Stolen and guessed offline | Use a high-cost password hashing function with unique salt per account |
| Reset tokens | Stolen for account takeover | Strong random tokens, single-use, time-limited, stored only hashed |
| Login sessions | Reused after password change | Provide revocation mechanism or increment credential version |
| Server resources | Exhausted by mass login requests | Rate-limit and cap concurrent hash operations |

### Scenarios to Handle

- An attacker obtains a read-only database copy and attempts offline password guessing.
- An attacker sends high volumes of login requests to guess passwords online or exhaust CPU/RAM.
- Legacy hashes using weak algorithms or parameters still exist in the database.
- A hash is corrupted, unrecognized, or carries abnormal parameters.
- A user changes their password while another login request is verifying the old hash.
- Reset tokens are replayed or requested for non-existent addresses.

Assume TLS is enabled, database access is restricted, secrets are managed separately, and the system has session-protection mechanisms. Password hashing mitigates damage when database hashes leak; it does not replace those controls and cannot protect plaintext passwords if the application, user device, or logs are compromised.

## 2. Selecting Algorithm and Parameters

### System Decision

Prefer **Argon2id** for new hashes. Argon2id combines GPU/ASIC guessing resistance via memory cost with properties that reduce side-channel attack risks. The library must automatically generate random salts from a secure source and store hash strings in PHC format.

The table below provides a starting point for the lab and benchmarking. These are not universal parameters for every server. Measure on real deployment configurations, then pick cost levels fitting your latency, RAM, and login traffic budgets.

| Algorithm | Starting test configuration | When to consider | Points to verify |
|---|---|---|---|
| Argon2id | memory 64 MiB, time cost 3, parallelism 4, salt 16 bytes, output 32 bytes | Default choice for new systems when supported by libraries | RAM consumption across concurrent hashes; p95 latency |
| scrypt | `N = 2^17`, `r = 8`, `p = 1` | When a memory-hard hash is needed and Argon2id is unsupported | Memory grows with N and r; concurrency limits |
| bcrypt | Cost 12 as benchmark baseline | Compatibility with legacy systems or bcrypt-only libraries | bcrypt's 72-byte input limit; higher cost increases duration |
| PBKDF2-HMAC-SHA-256 | 600,000 rounds as benchmark baseline | Environments requiring compatibility or chosen compliance standards | PBKDF2 mainly raises CPU cost; store rounds and salt with hash |

Mandatory rules:

- Never use MD5, SHA-1, or SHA-256 directly to store passwords. Those are fast hash functions designed for other purposes and allow attackers to test massive numbers of guesses per second.
- Never encrypt passwords with a reversible decryption key. Verification must match via password hashes.
- Every password must have a unique random salt. Never derive salts from email, user ID, time, or a shared static value.
- Let the library generate salts and produce standard hash strings. Never manually construct custom hash formats if the library already supplies a self-describing format.
- Cost parameters must be stored in the hash string or corresponding versioned metadata for future verification and upgrades.
- Pepper can add a protection layer when managed in a secret manager/HSM separate from the database. Pepper does not replace salt; prepare a versioning and key-rotation plan before enabling it.

Example Argon2id string in PHC format:

~~~text
$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<hash-base64>
~~~

This string specifies algorithm, version, parameters, salt, and hash output. Bracketed values are placeholders, not valid hashes for system use.

### Benchmarking Before Finalizing

Run benchmarks on hardware closely matching production and record:

- Runtime version, library version, CPU model, and RAM capacity.
- Median and p95 times for one hash generation and one verification.
- RAM consumption running 1, 5, 10, and expected concurrent requests.
- Error or timeout rates under increasing load.
- Overall login latency combining rate limits, database queries, and MFA.

Pick parameters so each verification is costly enough to slow offline guessing while the server still handles legitimate traffic. Cap concurrent hashing operations; increasing parameters without accounting for RAM and concurrency can cause self-inflicted denial of service.

## 3. Storage Data Design

An account record may contain the following fields:

| Field | Suggested type | Purpose |
|---|---|---|
| `user_id` | UUID or existing primary key | Account identifier |
| `password_hash` | Text | Self-describing hash string containing algorithm, salt, and parameters |
| `password_changed_at` | Timestamp | Timestamp when the user last set a password |
| `hash_updated_at` | Timestamp | Timestamp when the hash was last created or upgraded |
| `auth_version` | Integer | Credential version for revoking sessions when needed |
| `password_reset_required` | Boolean | Marks accounts requiring a password reset |

No separate `salt` column is required if the library's hash format already embeds salt. Avoid storing plaintext passwords, reversibly encrypted passwords, plaintext security questions, or password copies in logs.

Example illustrative record:

~~~json
{
  "user_id": "9d9b1d3c-7e2c-4d3e-9f4c-2f8a4f1a1001",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$<salt>$<digest>",
  "password_changed_at": "2026-11-01T10:00:00Z",
  "hash_updated_at": "2026-11-01T10:00:00Z",
  "auth_version": 4,
  "password_reset_required": false
}
~~~

This is synthetic data illustrating structure. In deployment, use library-generated hashes and store timestamps in a uniform standard.

## 4. Implementing Hashing and Verification

The examples below use Python with two libraries:

- **argon2-cffi** to generate and verify Argon2id hashes.
- **bcrypt** to illustrate verifying legacy bcrypt hashes during migration.

Install libraries in the project environment via your dependency manager. Pin tested versions in a lockfile.

### 4.1. Creating New Hashes

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB, equivalent to 64 MiB
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("password must be a string")

    # Input length limit is the example's resource-protection policy.
    # Do not truncate passwords because doing so alters credentials.
    if len(password.encode("utf-8")) > 1024:
        raise ValueError("password is too long")

    # The library generates a fresh random salt on each call.
    return password_hasher.hash(password)
~~~

Two calls with the same password must produce two distinct hash strings due to differing salts. Both strings must still verify the original password.

Never automatically trim or change password case. If the product decides to normalize Unicode, that decision must be designed consistently from creation through verification and applied compatibly with legacy data.

### 4.2. Verifying and Upgrading Argon2id Parameters

~~~python
from argon2.exceptions import InvalidHashError, VerificationError

def verify_argon2id(password: str, stored_hash: str):
    try:
        password_hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    replacement_hash = None
    if password_hasher.check_needs_rehash(stored_hash):
        replacement_hash = password_hasher.hash(password)

    return True, replacement_hash
~~~

The library handles reading salts and parameters from the stored hash string. Upon successful verification, **`check_needs_rehash`** indicates whether the current hash needs upgrading to the new configuration. Generate a replacement hash only after the password is verified.

Never compare a newly hashed string against the stored hash to verify: random salts make them differ. Use the library's verify function.

### 4.3. Verifying Legacy bcrypt During Migration

The following example shows how to retain a temporary bcrypt verifier. Every password successfully verified with bcrypt is rehashed with Argon2id.

~~~python
import bcrypt

def verify_legacy_bcrypt(password: str, stored_hash: str):
    password_bytes = password.encode("utf-8")

    # bcrypt processes at most 72 bytes of input.
    # For longer inputs, require a password reset to avoid upgrading
    # a credential with ambiguous semantics.
    if len(password_bytes) > 72:
        return False, None, "RESET_REQUIRED"

    try:
        valid = bcrypt.checkpw(
            password_bytes,
            stored_hash.encode("ascii"),
        )
    except (ValueError, TypeError):
        return False, None, "INVALID_HASH"

    if not valid:
        return False, None, "INVALID_PASSWORD"

    return True, password_hasher.hash(password), "UPGRADED"
~~~

In real systems, the verification router must identify hash formats via controlled prefixes or metadata. Never allow clients to send algorithm names or parameters to dictate verification behavior.

For legacy bcrypt hashes, verify with the exact behavior of the library version and system that created them. If the legacy system previously truncated input at 72 bytes, separately evaluate compatibility and forced-reset policies. Never automatically rehash an old hash string as if it were the original password.

### 4.4. Rules for Handling Verification Outcomes

| Outcome | Handling |
|---|---|
| Current hash valid, correct password | Proceed to next login step; upgrade hash if needed |
| Current hash valid, wrong password | Reject login and increment rate-limit counters |
| Legacy hash valid, correct password | Generate new Argon2id hash and update conditionally |
| Malformed hash or unsupported algorithm | Record safe technical event, block login; route account to recovery flow |
| Account flagged reset-required | Require completing the password reset flow |
| Database hash update failed | Do not pretend upgrade succeeded; handle error per policy without overwriting newer hashes |

When updating a hash post-login, use a transaction or conditional update matching the old hash, for example:

~~~sql
UPDATE users
SET password_hash = :new_hash,
    hash_updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_hash = :old_hash;
~~~

If 0 rows are updated, data was modified by another request. Re-read the record and verify current state before proceeding; never overwrite a newer password just set by the user.

## 5. Completing Account Flows

### Registration

1. Validate input against length policy and request limits.
2. Allow long passphrases and Unicode characters; do not truncate passwords.
3. Reject passwords on common or breached password lists using an approved verification source.
4. Generate an Argon2id hash with the library's random salt.
5. Save hash and timestamps within a transaction.
6. Never write passwords, reset tokens, or full hashes to logs.

### Login

1. Normalize account identifiers per published rules; do not automatically normalize passwords.
2. Apply rate limiting by account and request source. Add global limits to curb distributed attacks.
3. Retrieve the password hash from the database and verify using the algorithm identified from the record.
4. Return a generic message for both non-existent accounts and wrong passwords to reduce account enumeration.
5. If legacy hash verification succeeds, generate an Argon2id hash and update conditionally.
6. Complete MFA if required for the account, then create a new session and rotate the session identifier.
7. Log success/failure events with correlation IDs and necessary details; log no secret data.

Never run unbounded hashes for every request. A dummy hash of equivalent cost may be used when an account does not exist to reduce timing gaps, yet it must be benchmarked and concurrency-capped to avoid turning that measure into a resource exhaustion vector.

### Changing Password While Logged In

- Require verifying the current password or an equivalent strong authentication step.
- Validate the new password against policy and blocklists.
- Generate a new hash using the current configuration.
- Update the hash, **`password_changed_at`**, and increment **`auth_version`** within one transaction.
- Revoke other sessions per product policy; the current session must be rotated or re-authenticated.

### Password Reset

- Generate tokens with a cryptographic random generator, sufficiently long and unpredictable (e.g., 32 random bytes).
- Store only the token's hash in the database; raw tokens appear only in links sent via verified channels.
- Tokens must expire, be single-use, and be consumed atomically upon successful reset.
- Reset request responses should avoid disclosing whether an email exists.
- After setting the new password, create an Argon2id hash, increment **`auth_version`**, invalidate active reset tokens, and revoke old sessions per policy.
- Never send new passwords via email or support channels.

High-entropy reset tokens are random bearer tokens; storing a fast hash of the token can be suitable because the search space is vast. That rule does not apply to human-chosen passwords, which require a dedicated password hashing function.

## 6. Legacy Hash Migration Plan

Migrating account by account avoids forcing all users to change passwords simultaneously.

| Stage | Tasks | Evidence to retain |
|---|---|---|
| 1. Inventory | Classify existing prefixes, algorithms, library versions, and hash parameters | Record counts by algorithm/version, without passwords |
| 2. Preparation | Deploy compatible verifiers for each confirmed legacy format | Tests with valid and invalid legacy hash fixtures |
| 3. Conversion | Only upon successful login, hash the verified password with Argon2id | Counts of upgraded hashes and update failures |
| 4. Recovery | Route corrupted, unsupported, or safely unverifiable hashes to reset flow | Counts of accounts needing reset and processing status |
| 5. Monitoring | Track accounts remaining on each legacy algorithm | Dashboard of counts by algorithm, with no secret data |
| 6. Closure | Remove legacy verifiers once no records require support or past announced deadline | Closure sign-off and zero-remainder verification |

Migration principles:

- An old hash cannot be converted to Argon2id without the plaintext password. Wait for a successful login or require a reset.
- Never feed an old hash as input to create a new hash; doing so creates nested hashing and preserves the original password's weaknesses.
- Hashes are updated only after successful verification.
- Conditional updates match on the old hash value to prevent overwriting concurrent changes.
- If using pepper, record pepper version and plan key rotation. Never store pepper in the same database as hashes.
- Do not delete legacy verifiers before inventorying, processing, and checking dependent accounts.

## 7. Operational Controls and Monitoring

### Resource Limits

Argon2id and scrypt consume RAM intentionally. If a single hash uses 64 MiB, 100 concurrent hashes can require roughly 6.4 GiB just for algorithm memory, excluding the application and OS. Therefore:

- Cap concurrent hashing tasks based on actual RAM budgets.
- Rate-limit logins by account, IP, and system-wide.
- Apply timeouts, bounded queues, and controlled load shedding.
- Never allow users to control memory cost, time cost, or iteration counts.
- Re-benchmark whenever runtime, libraries, CPUs, or server configurations change.

### Logging and Alerting

Permitted logs: login outcomes, internal error codes, hash algorithms used, hash upgrade counts, p50/p95 latencies, rate-limited request counts, and expired reset token counts.

Prohibited logs: passwords, raw tokens, cookie/session secrets, peppers, or full password hashes. When investigating a specific record, use internal user IDs under access-controlled logging.

Alert when:

- Login failure rates surge sharply.
- Rate-limited requests or temporary blocks spike.
- Verification p95 latency breaches operational thresholds.
- RAM or hash queue depth approaches limits.
- Legacy hash counts fail to decline as planned.
- Many malformed hashes or abnormal verification errors appear.

## 8. Test Plan

Execute tests in environments containing no real passwords. Use synthetic hash fixtures and test accounts.

| ID | Scenario | Expected result |
|---|---|---|
| T01 | Hash the same password twice | Two distinct hashes due to unique salts |
| T02 | Verify correct Argon2id password | Succeeds |
| T03 | Verify wrong password | Fails, no session created |
| T04 | Hash with old parameters and correct password | Succeeds and generates new hash if needed |
| T05 | Malformed Argon2id hash | Fails safely without crashing process |
| T06 | Valid legacy bcrypt hash and correct password | Succeeds, creates new Argon2id hash |
| T07 | bcrypt hash with password exceeding 72 bytes | Routes to reset requirement per migration policy |
| T08 | Hash using unsupported algorithm | Does not verify via arbitrary fallback; requires recovery |
| T09 | Two concurrent requests upgrading the same hash | Does not overwrite a newer password change |
| T10 | Login to non-existent account vs. wrong password | External message does not disclose account existence |
| T11 | Repeated wrong login attempts | Rate limit triggers |
| T12 | Expired or already-used reset token | Rejected |
| T13 | Inspect logs after registration, login, and reset | No passwords, raw tokens, or full hashes |
| T14 | Concurrent load at expected level | Latency and RAM remain within budget |

### Performance Testing

Set thresholds prior to running tests—for instance, verify p95 must not exceed the product's login latency budget and RAM must stay within the service group's quota. Run at normal load, expected peak load, and overload to verify controlled rejection. Record configurations and results for future comparisons.

## 9. Execution Steps and Deliverables

Execute the project in order:

1. **Write security decision:** document assets, attack scenarios, chosen algorithm, and rationale.
2. **Finalize parameters:** run benchmarks, record latency/RAM, and set concurrency limits.
3. **Design storage:** define schema, hash formats, timestamps, and session revocation mechanisms.
4. **Implement:** complete hashing, verification, registration, login, password change, and reset.
5. **Migrate:** support verifying inventoried legacy formats, upgrade on successful login, and handle accounts needing resets.
6. **Test:** run cases T01–T14, load tests, and log reviews.
7. **Hand over:** fill in the dossier below, attaching benchmark results and test evidence.

### Password Security Dossier Template

Copy this template into the project's handover documentation and fill it in with actual results:

~~~markdown
# Password Security Dossier

## Scope
- Service:
- Environment:
- Owner:
- Assessment date:

## Threat Model
- Assets:
- Attack scenarios:
- Assumptions and limits:

## Algorithm Decision
- Algorithm for new hashes:
- Library and version:
- Memory cost:
- Time cost:
- Parallelism:
- Salt length:
- Hash length:
- Rationale:

## Benchmark Results
- Machine configuration:
- Verify p50:
- Verify p95:
- RAM at expected load:
- Concurrent hash limit:
- Alert thresholds:

## Storage and Authentication Flows
- `password_hash` format:
- Metadata fields:
- Rate limits:
- MFA:
- Session revocation rules:
- Reset workflow:

## Migration
- Legacy formats:
- Account counts by format:
- Upgrade rules:
- Accounts requiring reset:
- Legacy verifier retirement criteria:

## Testing and Operations
- Results for T01–T14:
- Load test results:
- Reviewed logs:
- Configured alerts:
- Open issues:
- Approver:
~~~

## 10. Acceptance Criteria

The dossier is complete when all criteria below are satisfied:

- [ ] Threat model exists and assets needing protection are clearly defined.
- [ ] Appropriate algorithm is selected with documented rationale and benchmarked parameters.
- [ ] New hashes use a unique random salt per password.
- [ ] Hash strings or metadata store sufficient information to identify algorithms and parameters.
- [ ] No plaintext passwords stored, no fast general-purpose hashes used, and no password decryption paths exist.
- [ ] Login flow safely handles malformed hashes, wrong passwords, and non-existent accounts.
- [ ] Legacy hashes upgrade only after successful verification; updates never overwrite newer passwords.
- [ ] Password change/reset flows use single-use, time-limited tokens and session revocation mechanisms.
- [ ] Rate limits and concurrency caps protect hashing operations.
- [ ] Tests T01–T14 have recorded results and evidence.
- [ ] Password Security Dossier template is filled with actual metrics and assigned owners.

If any criterion is unmet, record the cause, impact, remediation plan, accountable owner, and due date. Never sign off solely because code runs successfully; require matching test and benchmark evidence.
