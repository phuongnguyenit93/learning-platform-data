# Checking Whether a Hash Needs Upgrading

A password storage system can run for years while hardware, libraries, and **password hashing** recommendations continually evolve. A previously created record may still **verify the right password** yet use parameters far below current policy. The application must then recognize that the record **needs upgrading** and replace it with a new hash when sufficient authentication evidence exists—typically after the user enters the correct password.

The lesson **"Checking whether a hash needs upgrading"** belongs to the **Parameter upgrade** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The focus is evaluating Argon2id, bcrypt, scrypt, and PBKDF2 records by **algorithm, cost parameters, salt, format, input profile, and policy version**; practicing `check_needs_rehash`; distinguishing upgrade detection from **password verification**; and designing safe updates during login, password change, or password reset.

> **Principle:** An old hash that works for `verify` does not mean it still meets today's policy. However, **parameters differing from the current configuration do not prove the old parameters are weaker**. Never edit metadata to "upgrade", never re-hash the stored hash string itself, never replace a credential prior to verification, and never let a rehash overwrite a recently changed password.

## 1. The Problem to Solve

Suppose an application launched with a password KDF configuration considered appropriate at deployment time. Over time, the organization reassesses offline guessing risks and increases cost for new records. The database now holds both **old** and **new** hashes.

```text
Time A:
  user_1 -> Argon2id (m_A, t_A, p_A, salt_1, digest_1)
  user_2 -> Argon2id (m_A, t_A, p_A, salt_2, digest_2)

Time B, new policy:
  user_3 -> Argon2id (m_B, t_B, p_B, salt_3, digest_3)

User_1 logs in:
  verify using exact (m_A, t_A, p_A) of old record
  if MATCH -> check whether record needs upgrading
  if needed -> hash entered password with new policy and FRESH SALT
  -> conditional DB update, never overwriting concurrent changes
```

**Do not** convert all old records to the new parameters with a text-editing command. Each hash's digest was computed with its original parameter tuple; changing `m/t/p` in a PHC string causes the metadata **to no longer match** the hash output.

### 1.1. Why Must Upgrade Checks Persist Long-Term?

- Adversaries' budgets for offline guessing grow with hardware capabilities.
- Libraries release new versions with changed defaults, APIs, or formats.
- Some accounts remain on bcrypt, scrypt, PBKDF2, or outdated hashes and require gradual migration.
- Organizational policies can shift due to compliance requirements, risk assessments, or incidents.
- Many applications run multiple server versions concurrently; not all records were created under the same policy.

**Checking for hash upgrades** is a lifecycle step for credentials, not just a one-off script.

## 2. Distinguishing Three Operations: Verify, Assess, and Rehash

Three operations must be kept distinct because their **inputs, evidence, and side effects differ**.

| Operation | Input | Output | Allowed to change DB hash? |
| --- | --- | --- | --- |
| **Verify** | User-entered password + stored hash record | `MATCH`, `MISMATCH`, or error | **Not automatically** |
| **Assess / needs rehash** | Scheme, version, cost, policy, record metadata | Keep / upgrade / needs review / unprocessable | **No** |
| **Rehash** | **Just-verified matching password** + new-hash creation policy | New encoded hash, fresh salt | Only when permitted and updated conditionally |

A `check_needs_rehash(stored_hash)` function can inspect old parameters **without knowing the password**. That allows reporting how many records likely need upgrading; it **does not provide the original password** to compute a stronger hash.

```mermaid
flowchart TD
    A[Read password hash record] --> B[Check scheme, format, and cost]
    B --> C{Safe to verify?}
    C -->|No| D[Recovery / investigation / legacy support per policy]
    C -->|Yes| E[Verify entered password]
    E --> F{Result?}
    F -->|MISMATCH| G[Reject; do not alter hash]
    F -->|ERROR| H[Fail closed; do not alter hash]
    F -->|MATCH| I[Assess needs rehash per policy]
    I --> J{Decision}
    J -->|Keep| K[Proceed with account/MFA/session policy]
    J -->|Upgrade| L[New hash from entered password + fresh salt]
    J -->|Review| M[Do not auto-replace; handle separate migration]
    L --> N[CAS update against old version/hash]
    N -->|Succeeded| K
    N -->|Conflict| O[Evaluate new credential; do not overwrite]
```

**Specifically:** a `MATCH` result from a password verifier is not yet full login authorization. Account status, MFA/passkey step-up, session risk, and forced password-change policies still must be enforced.

## 3. Information to Inspect in a Record

A proper upgrade decision requires distinguishing **parameters embedded in the encoded hash** from **external application-managed metadata**.

### 3.1. Argon2id Record in PHC Format

Illustrative structural example, not a real hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

| Field | Meaning | When assessing upgrade |
| --- | --- | --- |
| `argon2id` | Algorithm variant | Check whether it belongs to permitted schemes |
| `v=19` | Argon2 version in format | Check whether vetted library/verifier supports it |
| `m` | Memory parameter, typically in KiB | Compare against profile and RAM budget |
| `t` | Number of iterations/passes | Compare against profile, latency benchmarks |
| `p` | Parallelism parameter | Do not assume larger `p` is always stronger; evaluate profile |
| `salt` | Record-specific random value | Verify presence/format/length per policy |
| `digest` | Derived result | Verify format/length; never edit manually |

Salt is not a secret key and is stored in the hash for verification. When **rehashing**, the library must generate a **fresh salt**, never reusing the old salt to "save work".

### 3.2. Bcrypt, scrypt, and PBKDF2

| Algorithm | Parameters/metadata to evaluate | Things to note |
| --- | --- | --- |
| **bcrypt** | Prefix/version, cost, salt, and digest | Cost scales work exponentially; many historical implementations limit effective input to ~72 **bytes** |
| **scrypt** | `N`, `r`, `p`, salt, output length, format | Larger `N` can increase RAM/CPU; changing `r/p` also alters cost, don't compare just one number |
| **PBKDF2-HMAC** | PRF, iterations, salt, digest length, encoding | Iteration count, PRF, and environmental/compliance policies all matter |
| **Argon2id** | `m`, `t`, `p`, version, hash/salt lengths | Do not evaluate strength by comparing individual numbers in isolation |

A legacy record may lack scheme/metadata because an older system stored only a raw digest or an unstandardized `algorithm` column. **Never guess schemes permanently by string length** and let APIs try every algorithm. First inventory and assign trustworthy metadata to historical data.

### 3.3. Metadata Outside the Hash

PHC or bcrypt strings typically **do not carry**:

- Whether the password was converted to bytes via `utf8-raw-v1`, `utf8-nfc-v1`, or another profile.
- Credential creation policy version and retirement schedule.
- Forced password-change flags or account status.
- **Pepper** key version/identifier if the organization uses a secret key layer separate from the database.
- `credential_version` for CAS and session invalidation.

This metadata must be managed via reliable schema/migrations. **You cannot infer** original password normalization rules by looking at the `$argon2id$` prefix.

## 4. "Needs Upgrade" Is Not Merely "Differs From Current Config"

Three separate questions exist:

1. **Is the record valid and allowed to verify?**
2. **Does the record meet the minimum security level of current policy?**
3. **Is there an approved stronger configuration to migrate this record to?**

Example:

```text
New policy uses Argon2id:
  memory_cost = 64 MiB
  time_cost   = 3

Record A:
  memory_cost = 32 MiB
  time_cost   = 2
  -> if profile A is assessed as weak: upgrade candidate

Record B:
  memory_cost = 128 MiB
  time_cost   = 3
  -> DO NOT automatically treat as weak simply because it differs from current profile

Record C:
  memory_cost = 64 MiB
  time_cost   = 4
  -> requires target/cost evaluation; do not automatically lower to t=3
```

**Warning:** these numbers illustrate comparisons only, not standard production recommendations. Two Argon2id profiles with different `m/t/p` parameters do not always have a simple "stronger" ordering. Raising `p` cannot simply be interpreted as raising the work factor; profiles must be chosen via attack-cost analysis, benchmarks, and server budgets.

### 4.1. Decision Classification

| Internal decision | Meaning | Next step |
| --- | --- | --- |
| `KEEP` | Meets approved policy, no migration needed yet | Keep hash, continue normal verification |
| `UPGRADE_ON_MATCH` | Record is safe to verify but should be recreated under new policy | Wait for MATCH then rehash from entered password |
| `REVIEW_POLICY` | Differs from config yet not clearly weaker; unfamiliar format or unclassified profile | Do not auto-downgrade; manual policy review/migration |
| `UNSAFE_TO_VERIFY` | Dangerous cost, corrupt metadata, or disallowed scheme | Do not run KDF; recovery/investigation |
| `RESET_REQUIRED` | Cannot upgrade from current record with reliable authentication evidence | Reset/recovery flow with independent verification |

A library function returning a Boolean `needs_rehash` is a useful signal, but the **policy layer** should maintain states like the above, especially when migrating across multiple schemes/profiles.

### 4.2. Avoiding Turning Auto-Upgrade Into a Downgrade

For example, `argon2-cffi` commonly considers any encoded hash **not matching the `PasswordHasher`'s configuration** as needing rehash. That is a convenient "differs from target" check, not proof that every profile's strength was analyzed.

If a record uses an approved configuration with higher cost or a specialized profile, rehashing to the default target **can reduce offline guessing resistance**. Therefore:

- Use **policy IDs**, allowlists of valid profiles, and clear upgrade criteria.
- Distinguish "parameters differ" from "below minimum standard".
- Evaluate **combined `m/t/p` profiles**, rather than putting `if any param differs: upgrade` on every record.
- Never let a package update silently change the target without review and benchmarking.

## 5. Python Practice: `check_needs_rehash` With Argon2id

The `argon2-cffi` library provides `PasswordHasher.hash`, `PasswordHasher.verify`, and `PasswordHasher.check_needs_rehash`.

```bash
python -m pip install argon2-cffi
```

This example illustrates only an application's **hash-creation profile**. Parameters must be evaluated in your actual environment; do not treat them as fixed standards for every product.

### 5.1. Initializing an Explicitly Configured Hasher

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB (~64 MiB), for learning the API only
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def create_new_hash(password: str) -> str:
    # Prior to this, the service layer must enforce password policy,
    # input profile/byte length, and KDF admission.
    return CURRENT_HASHER.hash(password)
```

When `hash` is called, the library generates a fresh salt; the encoded PHC stores the parameters and salt needed for verification. Plaintext passwords exist only transiently in the execution flow and **must never be logged**, sent in URLs, or stored in the DB.

### 5.2. Checking Format/Config Mismatch Without the Password

```python
def differs_from_current_hasher(encoded_hash: str) -> bool:
    # Accept only server-stored encoded hashes after validating
    # scheme, format, parameter bounds, and length.
    if not isinstance(encoded_hash, str):
        raise ValueError("Expected encoded hash")
    if not encoded_hash.startswith("$argon2id$"):
        raise ValueError("Unsupported scheme for this adapter")
    return CURRENT_HASHER.check_needs_rehash(encoded_hash)
```

This is a **configuration comparison**, not password verification. If it returns `False`, the record matches `CURRENT_HASHER`'s configuration; if `True`, it **differs**. Neither outcome **proves the password is valid** nor **permits** creating a new hash from an arbitrary string.

**Security note:** checking the `$argon2id$` prefix is insufficient PHC validation. Production needs a parser/allowlist bounding `m/t/p`, version, and field lengths **before invoking KDF**. Never let a tampered record demand gigabytes of RAM inside `verify`.

### 5.3. Verify First, Then Decide on Rehash

```python
from dataclasses import dataclass
from enum import Enum, auto

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerificationStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    differs_from_target: bool = False


def verify_and_check_upgrade(
    password: str,
    encoded_hash: str,
) -> VerificationResult:
    if not isinstance(password, str):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerificationResult(VerificationStatus.INVALID_HASH)
    if not encoded_hash.startswith("$argon2id$"):
        return VerificationResult(VerificationStatus.UNSUPPORTED_SCHEME)

    # Production: validate PHC cost/format/allowlist with a vetted
    # validator BEFORE calling verify.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return VerificationResult(VerificationStatus.MISMATCH)
    except InvalidHashError:
        return VerificationResult(VerificationStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)

    # Only after MATCH, read differs-from-target signal.
    try:
        differs = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return VerificationResult(VerificationStatus.VERIFY_ERROR)

    return VerificationResult(
        VerificationStatus.MATCH,
        differs_from_target=differs,
    )
```

Exception ordering matters: in common versions, `VerifyMismatchError` is a subclass of `VerificationError`, so **catch mismatch before general verification errors**. A mismatch proves the password failed against a verifiable hash; a KDF failure or invalid hash **does not prove the password is wrong**.

This example returns `differs_from_target` rather than automatically claiming `must_upgrade`: **application policy must still assess** whether the target is a genuine strengthening step. `check_needs_rehash` does not inspect compliance history, Unicode profiles, peppers, or the relative strength of arbitrary cost tuples.

### 5.4. Testing With Two Argon2id Profiles

```python
OLDER_EXAMPLE_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # 32 MiB, historical example
    time_cost=2,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

DEMO_PASSWORD = "demo-independent-long-passphrase"
old_record = OLDER_EXAMPLE_HASHER.hash(DEMO_PASSWORD)
current_record = CURRENT_HASHER.hash(DEMO_PASSWORD)

old_result = verify_and_check_upgrade(DEMO_PASSWORD, old_record)
current_result = verify_and_check_upgrade(DEMO_PASSWORD, current_record)

assert old_result.status is VerificationStatus.MATCH
assert old_result.differs_from_target is True

assert current_result.status is VerificationStatus.MATCH
assert current_result.differs_from_target is False

assert verify_and_check_upgrade(
    "incorrect-password", old_record
).status is VerificationStatus.MISMATCH
```

When an old profile is determined by the organization to be weaker than the new profile, the application can translate `differs_from_target=True` into `UPGRADE_ON_MATCH`. If it is stronger or differs along hard-to-compare cost axes, assign **`REVIEW_POLICY`** instead of blindly rehashing.

### 5.5. Limitations of the Example

This code demonstrates library mechanics, **not a copy-paste production authentication layer**:

- Lacks bounded PHC/cost parsing and full Unicode policy.
- Lacks password and request-body length limits at gateway/service level.
- Lacks rate limiting, KDF admission/semaphores, and MFA.
- Lacks database transactions, CAS, and session policy integration.
- Lacks legacy verifier adapters for other schemes.
- Lacks safe alerting or backend timeout handling.

When upgrading the library, re-verify the API contract, default costs, and exception hierarchy rather than assuming identical behavior across versions.

## 6. Designing an Application-Layer Policy Evaluator

A solid upgrade evaluator does more than call `check_needs_rehash`. It needs a **versioned policy**:

```yaml
password_hash_policy:
  policy_id: example-argon2id-v2
  new_hash_scheme: argon2id
  new_hash_profile: server-benchmarked-profile
  accepted_verify_schemes:
    - argon2id
    - bcrypt-legacy
    - scrypt-legacy
    - pbkdf2-legacy
  rejected_new_hash_schemes:
    - md5
    - sha1
    - raw-sha256
  input_profile: utf8-policy-v1
  upgrade_mode: after-successful-verify
```

**This YAML is only for conceptual illustration**, not a file to create or edit in exercises. Policy names here carry no standard technical meaning. Actual parameters, legacy scheme lists, and verify caps must be defined for your deployment.

### 6.1. Layered Evaluation Algorithm

```text
function assess_stored_credential(record, policy):
    if record is missing:
        return NO_CREDENTIAL

    if record.scheme not in policy.verify_allowlist:
        return UNSAFE_TO_VERIFY / RESET_REQUIRED

    if not format_is_valid(record):
        return UNSAFE_TO_VERIFY

    if not resource_parameters_within_safe_verify_limits(record):
        return UNSAFE_TO_VERIFY

    if record.scheme is supported legacy:
        return UPGRADE_ON_MATCH

    if record.input_profile is unknown or incompatible:
        return REVIEW_POLICY

    if record matches an approved current profile:
        return KEEP

    if record matches an approved weaker-but-verifiable profile:
        return UPGRADE_ON_MATCH

    return REVIEW_POLICY
```

Here "supported legacy" does not mean every old hash is safe to run or eligible for transition. An MD5 record, custom bcrypt wrapper, or suspect corrupt format may require a **reset** rather than trying an unvetted verifier.

### 6.2. Why Use a Profile Allowlist?

Suppose new policy uses `m=64 MiB, t=3`, while one group of accounts previously used `m=128 MiB, t=3` and another used `m=32 MiB, t=2`. Checking "differs from target" returns `True` for both; blindly rehashing both would unintentionally **lower the cost** of the first group.

A **profile allowlist** makes statuses explicit:

| Profile | Illustrative status | Outcome |
| --- | --- | --- |
| Argon2id A: vetted weaker legacy profile | Verifiable legacy | `UPGRADE_ON_MATCH` |
| Argon2id B: current profile | Accepted | `KEEP` |
| Argon2id C: approved stronger profile | Accepted stronger | `KEEP` or separate migration plan |
| Argon2id D: parameters outside vetted range | Unknown/untrusted | `REVIEW_POLICY` or `UNSAFE_TO_VERIFY` |
| Plain MD5/SHA-1 | Deprecated password storage | Strict legacy path or reset only |

Never evaluate a parameter tuple with a naive check like `m_old < m_new || t_old < t_new`: memory and time trade off; raising one while lowering another has no universal ordering.

## 7. Bcrypt, scrypt, and PBKDF2: How Upgrade Checks Differ

### 7.1. Bcrypt

A standard bcrypt string encodes prefix/version, cost, salt, and digest. Bcrypt cost is expressed logarithmically for computational work. As a baseline check, a **cost below the approved level** is an upgrade candidate.

However, also check:

- Prefix/version and the historical library that originally created the record.
- Byte-encoding rules and the ~**72-byte** effective limit in many implementations.
- Whether a pre-hash/HMAC wrapper or transform ran before bcrypt.
- Whether the newer library **rejects** or **truncates** passwords over 72 bytes.
- Whether migrating to Argon2id aligns with infrastructure and compliance.

**Do not "raise cost" by editing the two digits in a bcrypt string.** The digest remains the old result. After verification succeeds, compute a **new hash** from the entered password under the new policy.

### 7.2. Scrypt

Scrypt uses `N`, `r`, `p`. A record with low `N` and matching other fields can be an upgrade candidate. However, scrypt's cost depends on the **parameter combination**; changing `p` or `r` alone does not prove a stronger policy in every dimension.

Additionally, `salt`, `dklen`, and encoding must be preserved, because many low-level APIs return only a raw derived key rather than packaging a full encoded hash.

```text
Legacy scrypt record:
  scheme, N, r, p, salt, dklen, digest

Verify:
  scrypt(input_password_bytes, salt, N, r, p, dklen)
  compare_digest(derived, stored_digest)

Upgrade after MATCH:
  Argon2id or new scrypt policy
  FRESH SALT, new metadata
```

Never accept unbounded `N/r/p` from an unchecked record: anomalous values can exhaust RAM/CPU or be rejected by the library. This applies even to DB-stored hashes since DBs can suffer corruption or unauthorized edits.

### 7.3. PBKDF2-HMAC

When evaluating PBKDF2, inspect the **PRF** (e.g., HMAC-SHA-256), **iterations**, salt length, digest, and compliance requirements. `PBKDF2-HMAC-SHA256` is not plain SHA-256: iteration count supplies the work factor, yet counts used years ago may no longer meet policy.

```text
Legacy PBKDF2:
  prf = sha256
  iterations = c_old
  salt = S_old
  digest = D_old

After MATCH:
  generate fresh salt S_new
  create password hash with current KDF and policy
  conditional update
```

You cannot change `iterations=c_old` to `c_new` in metadata while keeping `D_old`. Obtaining a new digest requires **re-deriving from the verified plaintext password**.

### 7.4. Summary Decision Table

| Record type | Upgrade signal | Mandatory conditions before writing new |
| --- | --- | --- |
| Weak legacy Argon2id profile | `m/t/p` or format below vetted policy | `MATCH`, new KDF, fresh salt, CAS |
| Low-cost bcrypt | Cost below policy, or org moving to Argon2id | Legacy verify matching exact bytes/scheme, then CAS |
| Old scrypt profile | `N/r/p/dklen` no longer in accepted profiles | Verify with old metadata; create new format with full metadata |
| Old PBKDF2 profile | Iterations/PRF/cost below policy | Verify with old PRF/salt/iterations; rehash under new policy |
| Plain MD5/SHA-1/SHA-256 | Unsuitable for password storage | Vetted legacy workflow or reset; never create new weak records |
| No hash (SSO/passkey only) | Outside password rehash scope | Use respective auth mechanism; never create fake hashes |

## 8. Rehash-on-Login: Safe End-to-End Operation

**The most natural time to upgrade a hash is right after the user proves they know the current password**, because the database does not store plaintext and a one-way hash cannot "change parameters" without the original password.

### 8.1. Sequence of Steps

1. Receive login request over TLS; bound request body and password size.
2. Apply rate limits, backoff, and KDF concurrency limits.
3. Read account along with encoded hash, scheme, input profile, and `credential_version` from the DB.
4. Validate format/scheme/cost against allowlist so dangerous KDF calls are blocked.
5. **Verify** the entered password using the old hash's algorithm, salt, and cost.
6. Only when result is **`MATCH`**, proceed with account policy, MFA, and upgrade assessment.
7. If policy decides `UPGRADE_ON_MATCH`, create a new hash from the **entered password**, fresh salt, and current parameters.
8. Persist via **compare-and-swap** if the record/version has not changed.
9. On conflict or commit error, handle according to auth and session state; never overwrite with stale results.
10. Issue sessions only per policy; never treat "hash updated" as sufficient authorization for login.

### 8.2. Why Must Rehash Run After MATCH?

```python
# WRONG: cannot upgrade by hashing the old hash string.
replacement = CURRENT_HASHER.hash(old_encoded_hash)

# WRONG: writing new credential before verifying password.
replacement = CURRENT_HASHER.hash(unverified_login_password)

# RIGHT in principle: create only from a just-verified matching password.
if verification.status is VerificationStatus.MATCH:
    replacement = CURRENT_HASHER.hash(verified_login_password)
    # Still requires CAS, rate limiting, and session policy.
```

**Rehashing** preserves the user's password secret semantically while changing **salt, algorithm/cost, and encoded representation**. **Changing a password** means the user chooses a new secret. If the old password was leaked, rehashing alone does not restore secrecy; require a password change when policy risk dictates.

### 8.3. Rehashing and the MFA Step

A login with a valid password before MFA passes may enter a **restricted authentication state**. Some systems rehash immediately after password MATCH, while others wait until all auth factors complete; both require clear policy on **credential write authority** and KDF resources.

In all cases, **never** issue a full session merely because the password verifier returned MATCH or rehashing succeeded. The user could still be locked, unactivated, or pending another authentication step.

## 9. Compare-and-Swap: Preventing Overwriting a Newly Changed Password

Classic race condition:

```text
Login A                               Change/Reset B
-------                               --------------
Reads version=8, hash=H_old
Verifies old password -> MATCH
Computing new hash H_upgraded
                                      Sets new password H_changed
                                      DB version becomes 9
Login A writes H_upgraded blindly
                                      -> new password is overwritten!
```

When Login A verified `H_old`, that **does not entitle it** to replace whatever the DB currently stores. **CAS** is the protective boundary.

### 9.1. Illustrative SQL

```sql
-- PostgreSQL-style pseudocode; parameters must be bound.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

If **one row** returns, the record was replaced within the transaction. If **zero rows** return, the password may have been changed/reset or another request rehashed it. **Never drop the version check and retry just to force success**.

Comparing `password_hash = :expected_old_hash` must use **exact byte/character matching**, avoiding case-insensitive text collations that miscompare Base64 strings. `credential_version` provides a clean conflict boundary.

### 9.2. On CAS Conflict

The application must re-read state and evaluate:

- If another **rehash** completed for the same credential, repeating the rehash is usually unnecessary.
- If the credential was **changed or reset**, Request A's old password evidence may be invalidated; never default to issuing a session from stale state.
- If the account was disabled, MFA/session policy changed, or the credential was revoked, enforce current policy.
- If the DB times out around `COMMIT`, the outcome may be **unknown**; do not claim success or blindly retry.

To resolve unknown commit outcomes, use an `operation_id` or controlled version/update-event reconciliation. Response idempotency **does not justify re-running password-mutation side effects**.

### 9.3. Repository/Service Pattern

```text
credential = repository.load(account_id)
if credential is unavailable:
    return AUTHENTICATION_UNAVAILABLE

verify_result = verifier.for_scheme(credential.scheme).verify(
    user_password,
    credential.encoded_hash,
    credential.input_profile
)

if verify_result == MISMATCH:
    return INVALID_CREDENTIALS
if verify_result != MATCH:
    return AUTHENTICATION_UNAVAILABLE

perform_required_account_and_mfa_checks()
upgrade = policy.assess(credential)

if upgrade == UPGRADE_ON_MATCH:
    new_hash = current_hasher.hash_new(user_password)
    result = repository.compare_and_swap(
        account_id,
        expected_version=credential.version,
        expected_hash=credential.encoded_hash,
        new_hash=new_hash,
        new_scheme="argon2id"
    )
    if result == CONFLICT:
        return RECHECK_CREDENTIAL_AND_SESSION_POLICY
    if result == UNKNOWN_COMMIT:
        return RESOLVE_OUTCOME_BEFORE_CLAIMING_SUCCESS

return SESSION_DECISION_UNDER_POLICY
```

This is pseudocode, not a runnable endpoint. In production, when rehashing fails due to resource limits after **password verification succeeded**, the organization needs an explicit policy deciding whether to block login or allow proceeding with the still-valid old credential. Never silently grant access when the **credential just changed** or **initial verification failed**.

## 10. When Should You Not Auto-Rehash?

### 10.1. Record Cannot Be Verified Safely

If the hash is corrupt, the scheme is unsupported, or metadata parameters demand resources exceeding budget, do not run unbounded KDFs to "try anyway". **Classify the corrupt data** and route the user to policy-approved recovery/reset.

### 10.2. Hash Is Already Stronger Than Current Target

An approved Argon2id hash might use higher memory/time costs than a new library version's defaults. `check_needs_rehash` flags "differs", yet replacing it right away could be a **downgrade**. Evaluate via profile/policy allowlists, not a bare Boolean.

### 10.3. Policy Changed How Passwords Are Preprocessed

If the old system hashed raw UTF-8 and the new build enforces NFC, two visually identical strings can have different byte sequences. Auto-rehashing with new rules from the entered password should be considered **only inside a deliberately designed migration**, with versioned input profiles and a rollback plan. Never mutate all records merely because a Unicode helper changed.

### 10.4. Password Was Found Leaked or Too Weak

If the old password appears in a trustworthy breached-password corpus, raising the work factor does not fix that an adversary **already knows the exact string**. Enforce a policy requiring **changing to a new password**, rather than just rehashing the same password.

### 10.5. Original Password Is Unknown

For accounts that have not logged in, the database only holds hashes. You **cannot compute** a new hash from an old hash as though you had plaintext. Flag records needing upgrades for next login or require resets in high-risk cases; passwords cannot be reversed out.

## 11. Parameter Upgrades in Signup, Password Change, and Reset

| Flow | Is trusted plaintext available for a new hash? | Key decision |
| --- | --- | --- |
| **Signup** | Yes, new password after passing policy | Create directly under new policy, no rehash needed |
| **Login** | Yes, after `MATCH` verification | Assess -> rehash-on-login/CAS if eligible |
| **Password change** | Yes, new password; current password verified/re-authed per policy | Hash new password with new policy, CAS |
| **Password reset** | Yes, new password after reset token proven valid | New hash, one-time token, atomic transaction |
| **Initial credential / invitation** | Yes, new password chosen during onboarding | Hash under current policy, consume token/grant access safely |
| **Offline DB scan** | **No plaintext password** | Only inventory schemes/costs and flag; never create new hashes |

### 11.1. Do Not Enforce New Min-Length Before Legacy Verify

A user may have a 10-character password valid under an older policy while current policy requires longer passwords. If login rejects **up front** because the entered password is short, the user never gets a chance to verify and transition. Instead:

- Enforce **technical size bounds** to block oversized requests.
- Verify the existing credential using the approved old scheme/input profile.
- After MATCH, apply upgrade policy or require the user to **set a new password** if length/strength fails current standards.

### 11.2. Reset Tokens Are Not Password Hashes

A random 256-bit reset token can be stored as a digest/HMAC for lookup rather than treated like a human-chosen password. When a user changes their password via reset, **verify token purpose/TTL/one-time use** and update the new hash **in the same transaction** that consumes the token; never treat parameter upgrades as a substitute for token verification.

## 12. Unicode, Bcrypt 72 Bytes, and Input Profile Metadata

KDFs operate on input bytes, whereas login forms accept Unicode strings. A character can have composed or decomposed representations:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

If an older version did not normalize and a new version automatically applies NFC, verification/rehashing can alter password meaning. Maintain an explicitly versioned **input profile** and avoid sequentially trying multiple encodings or truncations.

### 12.1. Bcrypt and Byte Truncation

Many historical bcrypt implementations effectively process only ~**72 bytes** of password input; some drop trailing bytes, while modern versions may reject oversized inputs. Especially with Vietnamese diacritics or emoji, **72 bytes differs from 72 characters**.

A legacy bcrypt record may have checked **only the 72-byte prefix**; there is no way to recover dropped suffix bytes from the old hash. When migrating to Argon2id, consider prompting users to set a **new password verified in full bytes**, especially where password equivalence ambiguity poses risks.

### 12.2. Do Not Trim/Lowercase/Truncate to "Optimize"

```python
# DO NOT apply silent transformations to passwords.
password = password.strip()
password = password.lower()
password = password.encode("utf-8")[:72]
```

These transformations can collapse distinct secrets together. Any product-standard normalization must be explicitly documented, applied consistently at creation and verification, and versioned for legacy records.

## 13. Parameter Upgrades and DoS Risks

Raising Argon2id/scrypt costs burdens **offline guessers**, yet also increases server RAM/CPU per login/signup/reset.

### 13.1. Memory Budget

Suppose a new Argon2id policy uses `memory_cost=65536 KiB`, or about **64 MiB** algorithmic memory per KDF. Running 20 concurrent verifications or hashes:

\[
20\times 64\,\text{MiB}=1280\,\text{MiB}\approx1.25\,\text{GiB}.
\]

This excludes runtime, buffers, DB/HTTP, threads, and other components. This example only illustrates budgeting, **not mandatory parameters**.

### 13.2. Two-Sided Parameter Controls

- **Policy floor for new hashes:** never create new records with costs below approved minimums.
- **Safety ceiling for verification:** never let a hash with enormous `m/t/p` force the server to allocate beyond budget.

This creates a subtle case: a hash may be **stronger than target yet too expensive to verify safely** on newer infrastructure. Do not silently run it at all costs, nor report the password wrong; apply a review/recovery process or controlled infrastructure changes.

### 13.3. Admission Control and Backoff

- Bound request and password sizes before Unicode normalization/KDF.
- Rate limit by account/actor/source; detect password spraying and credential stuffing.
- Use capped backoff without holding HTTP workers with `sleep()`.
- Use semaphores/admission control for concurrent KDFs, separating new hashing from verification if needed.
- Enforce timeouts, appropriate circuit breakers, and OOM/latency metrics.
- Never lower the work factor or fall back to raw SHA-256 solely because of overload.

Slower verification after an upgrade does not itself prove policy effectiveness. Weigh both **offline risk reduction** and **online operability**.

## 14. Rolling Out a Parameter Upgrade Policy

### 14.1. Stage 1: Measure Current State

Inventory record shares by algorithm, policy, cost, format, and input profile; measure p50/p95/p99 latency, peak RAM, CPU, mismatch rates, and KDF errors. Reading plaintext passwords is not needed to gather statistics.

### 14.2. Stage 2: Finalize Target Configuration

Benchmark profiles on real hardware, runtime, and concurrency levels. Define a clear **minimum accepted profile**, **legacy verifiable** list, and **maximum safe verification budget**. Never copy parameters from another environment without measuring.

### 14.3. Stage 3: Expand Verification Capability First

In multi-instance systems, roll out the ability to **read/verify the new hash format and cost** before generating new hashes. If an older instance cannot parse the new format, logins routed through a load balancer can fail.

```text
Phase A: all instances can verify the new format
Phase B: enable new-hash writer for a small cohort
Phase C: expand new writes and bounded rehash-on-login
Phase D: measure errors, latency, CAS conflicts, and legacy share
Phase E: schedule retirement of legacy verifiers
```

This is an **expand-then-migrate** strategy. Plan **rollback**: reverted old code must still be able to read hashes already created, or rollback must stay within an assessed window.

### 14.4. Stage 4: Bounded Rehashing

Do not necessarily let every valid login run **both old verification and new hashing** concurrently during massive traffic waves. You can:

- Use a dedicated admission budget for rehashing so logins are not starved.
- Run rehashing per approved risk policy and processing tier.
- Track CAS success and conflict rates.
- When deferring new writes, **never push plaintext passwords into durable queues** or event buses for later processing.
- For long-inactive accounts, consider resets where necessary; plaintext does not exist for batch rehashing.

### 14.5. Stage 5: Monitor and Retire Legacy Branches

Set targets to shrink old scheme/cost shares, review accounts unable to upgrade, process resets with independent proof, and set expiration plans for legacy verifiers. Never equate "updated library" with "no old hashes left in the database".

## 15. Metrics, Logging, and Risk Assessment

### 15.1. Metrics to Track

| Metric or event | Meaning |
| --- | --- |
| `credential_scheme_distribution` | Ratio of Argon2id/bcrypt/scrypt/PBKDF2 and legacy per policy |
| `credential_profile_distribution` | Ratio of stored cost profiles |
| `rehash_needed_rate` | Share of valid auths still needing upgrades |
| `rehash_success_rate` | Migration progress |
| `rehash_cas_conflict_rate` | Contention from concurrent change/reset/rehash |
| `rehash_resource_error_rate` | RAM/CPU/capacity unable to meet new policy |
| `verify_latency_bucket` | p50/p95/p99 across old and new costs |
| `unsafe_record_count` | Records with schemes/costs/formats unsafe to verify |
| `legacy_reset_required_count` | Accounts routed to recovery because migration is infeasible |

Never use **email, username, password, encoded hash, salt, token, or pepper** as metric labels. That risks secret leaks, privacy violations, or excessive cardinality.

### 15.2. Safe Logging

```json
{
  "event": "password_hash_upgrade",
  "outcome": "CAS_CONFLICT",
  "from_scheme": "bcrypt",
  "target_scheme": "argon2id",
  "policy_id": "example-profile-v2",
  "reason_code": "CREDENTIAL_VERSION_CHANGED",
  "correlation_id": "example-request-123",
  "latency_bucket": "250-500ms"
}
```

This is **synthetic data**. Never log user-entered passwords or encoded hashes to "verify rehash correctness". Observability systems require access controls and appropriate retention policies.

### 15.3. Distinguish Breached Hash DB Incidents From Old Parameter Costs

If an attacker stole a copy of the hash database before the upgrade, old hashes in that snapshot **can still be guessed offline**. Raising costs in the current database does not revoke a stolen snapshot. You may need **forced password changes**, session revocations, and notifications matching incident scope. Rehash-on-login is not a full incident response.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Immediately rehashing every record when `check_needs_rehash=True` | Can downgrade stronger profiles or violate policy | Policy allowlists and `UPGRADE_ON_MATCH` decisions |
| Hashing entered password and writing DB before verifying | Account takeover / credential swap without proof | Upgrade only after `MATCH` |
| Re-hashing the old hash string | No longer matches original password | Rehash from the verified password |
| Editing `m/t/p` in PHC string | Digest mismatches metadata | Compute new hash with fresh salt |
| Changing salt while keeping old digest | Verification fails | Salt and digest are generated together as a new record |
| Comparing only `m_old < m_new` | Ignores time/parallelism and equivalent profiles | Evaluate approved combined profiles |
| Running `verify` on huge `m` from DB | DoS from corrupt/tampered metadata | Bound costs before KDF |
| Rehashing without CAS | Overwrites newly changed/reset passwords | `credential_version`, old hash, and transactions |
| New hash uses a different Unicode profile unversioned | Legacy logins fail or password semantics shift | Explicit input profiles and migrations |
| Old bcrypt truncated while new build changes behavior blindly | Misinterprets long passwords | Understand legacy versions, recovery/change |
| Unbounded KDF concurrency when raising cost | RAM/CPU exhaustion, auth outage | Benchmarks, admission/semaphores, and phased rollout |
| Async rehash by saving plaintext passwords in queues | Creates an exposed secret store | Rehash in safe request scope or never persist plaintext |
| Treating all KDF errors as `MISMATCH` | False lockouts and hidden incidents | Error taxonomy, fail closed |
| Deleting old verifiers right when enabling new hashes | Legacy accounts cannot log in | Expand-then-migrate, reset plans |
| Code rollback cannot read new PHCs/costs | Post-deploy outage | Test rollback and read capability first |
| Assuming changing hashes removes prior breach exposure | Stolen hash copies still exist | Incident response, reset/MFA/session revocation |

## 17. Testing Hash Upgrade Checks

A thorough test suite checks not only a Boolean function, but also **policy decisions, verification paths, DB side effects, and infrastructure errors**.

### 17.1. Scenario Matrix

| Test | Expected outcome |
| --- | --- |
| Argon2id hash matching current profile | Verify MATCH; no rehash needed |
| Argon2id hash with approved weaker legacy profile | Verify MATCH; `UPGRADE_ON_MATCH` |
| Argon2id hash with approved profile stronger than target | No auto-downgrade; `KEEP` or review |
| Hash with parameters differing from target and unclassified | `REVIEW_POLICY`, no automatic write |
| Truncated/malformed hash | `INVALID_HASH`, no blind migration |
| `m/t/p` over limits | `UNSAFE_TO_VERIFY` before KDF |
| Password mismatch | `MISMATCH`, no hash created/rewritten |
| Password matches, rehash produces different hash | Fresh salt, PHC carries new profile, verify still MATCH |
| Old-cost bcrypt | Legacy verifier matches format; after MATCH switches scheme via CAS |
| Old scrypt record | Verifies exact `N/r/p/salt/dklen` before upgrading |
| Old PBKDF2 | Verifies exact PRF/iterations/salt, never alters old digest |
| Legacy MD5/unknown scheme | Approved legacy flow or reset; never creates new MD5 |
| KDF OOM during verify | `VERIFY_ERROR`, not misclassified as wrong password |
| KDF OOM while creating upgraded hash | Never writes weak credential; applies failure policy |
| Two concurrent logins rehashing | At most one CAS updates from same version; no lost update |
| Password change/reset concurrent with rehash | CAS conflict; new password not overwritten |
| Timeout around DB commit | Reconcile rather than claiming unconfirmed success |
| Deployment rollback | Older instances still understand new records or rollback is gated |
| Raw/NFC Unicode input | Verifies under old profile; never switches profile implicitly |
| Login rate limit / KDF concurrency | Limits hold during migration waves |
| Logs/traces/metrics | No passwords, encoded hashes, or tokens |

### 17.2. Unit Test for `check_needs_rehash`

```python
def test_argon2id_upgrade_signal() -> None:
    password = "test-only-independent-passphrase"

    older = OLDER_EXAMPLE_HASHER.hash(password)
    current = CURRENT_HASHER.hash(password)

    assert verify_and_check_upgrade(password, older).status is (
        VerificationStatus.MATCH
    )
    assert verify_and_check_upgrade(password, older).differs_from_target

    assert verify_and_check_upgrade(password, current).status is (
        VerificationStatus.MATCH
    )
    assert not verify_and_check_upgrade(
        password, current
    ).differs_from_target

    assert verify_and_check_upgrade(
        "wrong", older
    ).status is VerificationStatus.MISMATCH
```

Never use production passwords or encoded hashes as fixtures. This test only confirms the **config-difference signal**; separate tests must verify policy yields `KEEP` for stronger-than-target profiles.

### 17.3. Integration Tests for CAS

```text
GIVEN account A version = 5, hash = H_old
AND login request L verified password P -> MATCH
AND L decides to create H_new under new policy

WHEN concurrent password change C commits first, advancing version = 6
THEN L's CAS expecting version = 5 returns zero rows
AND C's H_changed is not overwritten by H_new
AND L must re-evaluate credential/session per policy

GIVEN two logins both verifying H_old
WHEN both attempt CAS H_old -> new hash
THEN only one request updates from the same version
AND final version increments by the exact count of successful updates
```

Use fake clocks and test doubles for retries/DB failures; run integration tests against a test database with real transactions. You do not need to trigger real production OOMs to test allocation-error handling.

## 18. Analyzed Case Studies

### Case A: Stronger Hash Gets "Upgraded"

An account has an Argon2id memory cost higher than the current configuration. `check_needs_rehash` returns `True` because parameters differ; the service immediately rehashes at the lower setting.

**Analysis:** This can be a **downgrade**. The library's `needs_rehash` only signals a difference from the target; use a policy allowlist to preserve stronger profiles or require review rather than rehashing merely on differences.

### Case B: Changing `m/t` Directly in the Database

Operations wants to upgrade old Argon2id records by finding `m=32768,t=2` and replacing it with `m=65536,t=3` across all PHC strings.

**Analysis:** Metadata will misdescribe digests computed with the old cost. Verifiers cannot recompute themselves; a new hash must be generated from a **verified matching password** with a fresh salt and CAS.

### Case C: Raising Cost and Triggering OOM

A product increases memory cost for new hashes without tuning concurrent request limits. During peak hours, concurrent logins and rehash-on-login exhaust RAM.

**Analysis:** Cost increases must pair with benchmarks, admission/concurrency limits, rate limiters, and phased rollout. Never fall back to SHA-256 or arbitrarily lower cost for some requests.

### Case D: Rehash Overwrites a Just-Reset Password

Login A verifies an old hash and prepares a new hash. Simultaneously, B finishes a password reset. A updates without a version condition and accidentally restores the old password.

**Analysis:** Lost-update bug. Use CAS on `credential_version` and old hash; on conflict, never retry unconditionally and never default to issuing a session from the old credential.

### Case E: PBKDF2 Still Verifies

An account uses PBKDF2-HMAC with far fewer iterations than current policy. The team argues that because the library still verifies successfully, no change is needed.

**Analysis:** Successful verification only shows the password matched; it **does not** prove the cost remains adequate. Assess the record against current policy, then rehash after MATCH or require reset if necessary.

### Case F: An Account Inactive for Three Years

The database holds only an old bcrypt hash, and the user has not logged in; the team wants a batch job to convert all records to Argon2id.

**Analysis:** No plaintext password exists to compute a new Argon2id hash. You can only **mark it needing upgrade**, wait for a valid authentication, or enforce a secure reset. Never re-hash the old bcrypt string.

### Case G: Inconsistent Unicode Profiles

The old app used raw UTF-8, while the new build uses NFC. Right after verifying an old password, code creates an NFC hash without recording the input profile.

**Analysis:** Strings with combining characters can change bytes. Design the profile/version migration first, specify exactly what input was verified, and plan how accounts behave on rollback.

### Case H: Account Locked Due to Corrupt Hash

The database contains a PHC string truncated by an overly short column. The verifier throws an exception; the service treats it as a mismatch and increments failed-attempt counters into a long backoff.

**Analysis:** A malformed hash is a **data/operational failure**. Fail closed without incrementing wrong-password counters, alert, and guide the user through policy-approved recovery.

## 19. Implementation Checklist for "Checking Whether a Hash Needs Upgrading"

- [ ] Maintain a **versioned hashing policy**: new scheme, cost profile, input profile, permitted legacy verify list.
- [ ] Records store complete **algorithm/version/salt/cost/digest**, untruncated by DB/ORM.
- [ ] Distinguish **hashes valid to verify** from **hashes still meeting protection requirements**.
- [ ] Treat `check_needs_rehash` as a **configuration-difference signal**, not assuming every difference is weaker.
- [ ] Support `KEEP`, `UPGRADE_ON_MATCH`, `REVIEW_POLICY`, `UNSAFE_TO_VERIFY`, and clear recovery/reset paths.
- [ ] Evaluate combined `m/t/p` of Argon2id, `N/r/p` of scrypt, bcrypt cost, and PBKDF2 PRF/iterations per approved profiles.
- [ ] Never create new hashes with plain MD5/SHA-1/SHA-256, even while legacy verifiers remain.
- [ ] **Verify first**, rehash only from a **matched password**; never re-hash old encoded hashes.
- [ ] Rehashing generates a **fresh salt**, keeps supported metadata formats, and never edits `m/t/p` or digests via text manipulation.
- [ ] Use **CAS/`credential_version`** and transactions to prevent overwriting concurrent password changes/resets.
- [ ] On CAS conflict or unknown commit, re-check credential and session policy rather than retrying unconditionally.
- [ ] Validate PHC format, scheme allowlist, and **safe cost ceilings** before running KDFs.
- [ ] Enforce password/request size limits, rate limiting, backoff, KDF concurrency caps, and suitable RAM budgets.
- [ ] Do not apply new minimum-length policies to block legacy verification before users can transition.
- [ ] Manage Unicode normalization/profiles and legacy 72-byte bcrypt intentionally; never truncate/trim silently.
- [ ] Leaked or overly weak passwords have policies requiring **password changes**, not mere rehashing.
- [ ] Roll out via **expand-then-migrate**, testing readability of new hashes before enabling new writes.
- [ ] Track legacy share, rehash success/conflicts, latency/OOM, and data errors with safe metrics.
- [ ] Never log passwords, encoded hashes, peppers, tokens, raw request bodies, or sensitive SQL parameters.
- [ ] Test wrong passwords, invalid hashes, stronger/unknown profiles, metadata DoS, concurrency/races, Unicode, rollbacks, and incident responses.

**Conclusion:** **Checking whether a hash needs upgrading** means comparing a password hash record against **current security policy and operational capacity**, not merely calling a Boolean helper. Use metadata to determine whether the record is safe to verify and genuinely below an approved profile; after **MATCH**, generate a new hash using the **user-entered password, a fresh salt, and appropriate algorithm/cost**, then commit via CAS to avoid overwrites. Combined with Argon2id/scrypt/bcrypt/PBKDF2, resource bounds, MFA, rate limits, and proper error handling, the system can **steadily elevate offline guessing resistance** while keeping login safe and functional for older accounts.
