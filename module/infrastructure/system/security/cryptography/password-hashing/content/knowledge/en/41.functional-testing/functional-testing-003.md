# Testing Wrong Password Verification: Negative-Path Testing for Password Hashing

## 1. Why Must Wrong Password Cases Be Tested?

A secure login flow must do more than prove **the right password logs in**. The system must also behave properly when a user enters a wrong password, when a verifier is corrupted, when an algorithm is unsupported, when a pepper/KMS is temporarily unavailable, or when concurrent requests arrive.

If only the happy path is tested, critical bugs can slip through:

- Wrong password still gets a session issued;
- Wrong password causes the system to rehash or overwrite the verifier;
- A corrupted verifier is treated as a password mismatch, masking data corruption;
- Distinct responses let attackers enumerate whether accounts exist;
- Overly long inputs or abnormal KDF parameters exhaust CPU/RAM;
- A fallback branch tries a weaker hash when the new verifier fails;
- Logs capture candidate passwords or encoded verifiers;
- Failed requests falsely increment the credential epoch or alter password history.

The **"Testing Wrong Password Verification"** lesson belongs to the **Functional Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords safely against **offline guessing**, distinguishing password hashing from ordinary encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, practicing salting, tuning computation cost, upgrading hashes, and protecting the login flow.

> **Principle:** A password mismatch is a normal verification result. A corrupted verifier, unsupported format, or unavailable cryptographic dependency is an operational/data-integrity error. Neither may grant access, yet they must be distinguished internally so the system does not silently swallow errors or lower security standards.

### Learning Objectives

After this lesson, you will be able to:

1. Build password mismatch test cases for Argon2id, bcrypt, scrypt, and PBKDF2.
2. Distinguish `MATCH`, `MISMATCH`, `INVALID_VERIFIER`, and `ERROR/UNAVAILABLE`.
3. Verify that wrong passwords issue no session, trigger no rehash, and do not overwrite credentials.
4. Test Unicode, whitespace, length, encoding, and boundary cases.
5. Test anti-enumeration responses and handle timing properly.
6. Test rate limiting, lockout policies, KDF resource bounds, and pepper/KMS outages.
7. Test races between login, rehash, password change/reset, and session updates.
8. Build repeatable unit, integration, API, and security regression tests.

## 2. Properly Defining Verification Outcomes

Before writing tests, establish a clear contract for verification outcomes:

| Internal Outcome | Meaning | Handling |
| --- | --- | --- |
| **MATCH** | Candidate password matches a valid verifier | Proceed to MFA, account status, and policy checks, and issue session if eligible |
| **MISMATCH** | Valid verifier, candidate does not match | Deny authentication; do not rehash or replace current verifier |
| **INVALID_VERIFIER** | Hash string malformed, truncated, cost out of bounds, or invalid metadata | Fail closed, internal alert, never fall back to another format |
| **UNSUPPORTED_FORMAT** | Service has no approved adapter for the stored format | Deny access; handle via compatibility/recovery |
| **ERROR/UNAVAILABLE** | KMS, pepper, database, KDF dependency, or required infrastructure failed | Deny access; log operational error and retry per appropriate policy |

**Do not collapse everything into `False` across all layers.** The public API may return a neutral message to avoid disclosing accounts, but the verification layer and monitoring must preserve accurate error classification.

### 2.1. Mismatch Does Not Mean the Verifier Is Corrupted

For example, suppose a valid Argon2id verifier was created from `correct-password`. If a user submits `wrong-password`, the library must return mismatch. There is no need to reset data, change formats, or conclude DB corruption.

Conversely, if a PHC string is missing its salt, has invalid encoding, or specifies a memory cost above allowed limits, that is not a normal typo. Treating it as a mismatch hides data corruption and can cause the system to miss security alerts.

### 2.2. Operational Failures Must Never Turn into Success

If the pepper key is unreachable, the database times out, or the KDF library errors out, the system cannot prove the password is correct. The result must **fail closed**: issue no session, never omit the pepper, never try a weaker algorithm, and never assume the candidate is valid.

## 3. Flow to Be Tested

A login flow typically includes:

1. Parse identifier and password input;
2. Check input size/encoding;
3. Apply rate limit and risk policy;
4. Look up account and current verifier;
5. Parse format, algorithm, salt, cost, and key version;
6. Verify candidate with the appropriate adapter;
7. On mismatch, record the attempt per policy and return rejection;
8. On match, only then evaluate rehashing;
9. Check account status, MFA, and authorization policy;
10. Issue session/token and write success audit.

```mermaid
flowchart TD
    A["Login request"] --> B["Validate size / encoding"]
    B --> C["Rate limit and risk checks"]
    C --> D["Load account + verifier"]
    D --> E["Parse allowlisted format and bounded KDF parameters"]
    E --> F["Verify candidate password"]
    F --> G{"Verification result"}
    G -- "MISMATCH" --> H["Record failed attempt; no session / no rehash"]
    G -- "INVALID / ERROR" --> I["Fail closed; internal alert and safe response"]
    G -- "MATCH" --> J["Account status and MFA policy"]
    J --> K{"Authorized?"}
    K -- "No" --> L["Deny; no session"]
    K -- "Yes" --> M["Optional rehash with CAS"]
    M --> N["Issue session and audit success"]
```

### 3.1. Critical Conditions for the Wrong-Password Branch

Upon receiving `MISMATCH`, the system may update the **failed-attempt counter**, rate-limit bucket, security audit, or risk signal. However, it must NOT:

- Replace `encoded_verifier` with a hash of the wrong password;
- Update `password_changed_at`;
- Increment `credential_epoch` as if the user changed their password;
- Run `check_needs_rehash` and upgrade the verifier;
- Record the wrong password in password history;
- Create a reset token or session;
- Mark MFA as completed.

This must be tested in **database integration tests**, not just via HTTP status assertions.

## 4. Unit Testing with Argon2id

Argon2id is a common preferred choice for password storage when supported by libraries and environments. The library must store an encoded verifier containing the information needed for verification, including variant, version, cost, salt, and digest.

### 4.1. pytest Example

```python
import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


@pytest.fixture
def password_hasher():
    # Lower cost for fast test execution; production must be benchmarked separately.
    return PasswordHasher(
        time_cost=2,
        memory_cost=19_456,
        parallelism=1,
    )


@pytest.fixture
def stored_verifier(password_hasher):
    return password_hasher.hash("correct horse battery staple")


def test_correct_password_matches(password_hasher, stored_verifier):
    assert password_hasher.verify(
        stored_verifier,
        "correct horse battery staple",
    )


def test_wrong_password_raises_mismatch(password_hasher, stored_verifier):
    with pytest.raises(VerifyMismatchError):
        password_hasher.verify(stored_verifier, "wrong password")


def test_wrong_password_does_not_change_stored_verifier(
    password_hasher,
    stored_verifier,
):
    before = stored_verifier
    with pytest.raises(VerifyMismatchError):
        password_hasher.verify(before, "another wrong password")
    assert stored_verifier == before
```

This illustrative test uses `argon2-cffi`. Costs are reduced so the test suite is not overly slow; **do not copy test parameters into production policy**. In the mismatch test, `VerifyMismatchError` is the expected result. Other library exceptions must be handled in the verifier/operational error branch according to the pinned library version.

### 4.2. Do Not Manually Compare Argon2id Digests

Do not manually parse PHC strings, compute digests, and use `==` to decide whether a password matches. Use the library's proven verify API, which handles format, salt, parameters, and internal comparison properly.

### 4.3. Testing Exception Ordering

If `VerifyMismatchError` is a subclass of a broader verification exception in your library version, catch mismatch **before** the general exception:

```python
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)


def classify_argon2_verify(hasher, encoded_verifier, candidate):
    try:
        hasher.verify(encoded_verifier, candidate)
        return "MATCH"
    except VerifyMismatchError:
        return "MISMATCH"
    except InvalidHashError:
        return "INVALID_VERIFIER"
    except VerificationError:
        return "ERROR"
```

Exception names and inheritance hierarchies must be verified against the **pinned `argon2-cffi` version**. This snippet illustrates classification order; production adapters must include the exact exception types and never catch all exceptions and turn them into mismatch.

## 5. Testing bcrypt, scrypt, and PBKDF2

A system may retain legacy verifiers during migration. Each adapter must verify using the exact algorithm, variant, encoding, salt, and cost used at creation time.

### 5.1. Algorithm Testing Matrix

| Algorithm | Positive Case | Negative Case | What to Verify |
| --- | --- | --- | --- |
| **Argon2id** | Correct password matches valid PHC | Wrong password returns mismatch | `m/t/p`, version, salt, encoded format, and resource bounds |
| **bcrypt** | Correct password matches modular crypt string | Wrong password returns mismatch | Prefix, cost, salt, and 72-byte input behavior per legacy runtime |
| **scrypt** | Correct password matches stored verifier | Wrong password returns mismatch | `N/r/p`, dkLen, salt, RAM/CPU bounds |
| **PBKDF2** | Correct password matches stored PRF/iterations | Wrong password returns mismatch | PRF, iterations, salt, dkLen, and encoding |

### 5.2. bcrypt Test Example

```python
import bcrypt
import pytest


@pytest.fixture
def bcrypt_verifier():
    return bcrypt.hashpw(
        b"correct-password",
        bcrypt.gensalt(rounds=12),
    )


def test_bcrypt_wrong_password_is_false(bcrypt_verifier):
    assert bcrypt.checkpw(b"wrong-password", bcrypt_verifier) is False


def test_bcrypt_correct_password_is_true(bcrypt_verifier):
    assert bcrypt.checkpw(b"correct-password", bcrypt_verifier) is True
```

This example uses `bcrypt.checkpw`. If your library version can raise exceptions on invalid or overly long inputs, test that branch separately. **Do not truncate passwords to 72 bytes** to force tests to pass; legacy behavior must be defined and handled through migration/recovery.

### 5.3. PBKDF2 Negative Test Example

```python
import hashlib
import hmac


def derive_pbkdf2(password: bytes, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password,
        salt,
        iterations,
        dklen=32,
    )


def test_pbkdf2_wrong_password_mismatches():
    salt = b"test-salt-unique-to-this-fixture"
    expected = derive_pbkdf2(b"correct-password", salt, 200_000)
    actual = derive_pbkdf2(b"wrong-password", salt, 200_000)
    assert not hmac.compare_digest(actual, expected)
```

This test illustrates the PBKDF2-HMAC-SHA-256 primitive and constant-time digest comparison. Production must read **iterations, PRF, salt, and dkLen from validated verifier metadata**, rather than hardcoding test costs across all records.

### 5.4. scrypt Negative Test

```python
import hashlib
import hmac


def derive_scrypt(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )


def test_scrypt_wrong_password_mismatches():
    salt = b"fixture-salt-not-for-production"
    expected = derive_scrypt(b"correct-password", salt)
    actual = derive_scrypt(b"wrong-password", salt)
    assert not hmac.compare_digest(actual, expected)
```

Parameters in this example are for test fixtures only. Production must use an approved policy, validating `N/r/p/dklen` and memory limits before calling the KDF. Never allow an arbitrary encoded verifier to request gigabytes of RAM.

### 5.5. Testing Same Password with Distinct Verifiers

When creating a new verifier, the salt must be uniquely random. The same password can produce two different encoded verifiers, and both must verify the right password:

```python
def test_same_password_has_independent_salts(password_hasher):
    first = password_hasher.hash("same-password")
    second = password_hasher.hash("same-password")

    assert first != second
    assert password_hasher.verify(first, "same-password")
    assert password_hasher.verify(second, "same-password")
```

This test confirms the library generates fresh salts as configured. It does not prove CSPRNG quality, entropy, or production storage configuration; those properties require separate review/testing.

## 6. Testing the Auth Service Contract on Wrong Passwords

KDF unit tests alone are not enough. You must test the full login service to prove a mismatch **produces no successful-authentication side effects**.

### 6.1. Key Assertions

| Component | On Wrong Password |
| --- | --- |
| HTTP/API result | Authentication failure response per contract |
| Session/token issuer | Must not be called |
| MFA completion | Must not be marked complete |
| Credential writer | Must not update current verifier |
| Rehash service | Must not be called |
| `password_changed_at` | Unchanged |
| `last_rehashed_at` | Unchanged |
| `verifier_revision` | Must not increment solely on mismatch |
| `credential_epoch` | Must not increment solely on mismatch |
| Password history | Must not record wrong password |
| Failed-attempt counter | May increment per policy |
| Rate-limit bucket | May update per policy |
| Security audit | May log safe failure category |

### 6.2. Testing with Mocks

```python
def test_wrong_password_never_issues_session(
    auth_service,
    session_issuer,
    credential_repository,
    rehash_service,
):
    result = auth_service.login(
        identifier="alice@example.invalid",
        password="wrong-password",
    )

    assert result.authenticated is False
    session_issuer.issue.assert_not_called()
    rehash_service.rehash.assert_not_called()
    credential_repository.replace_verifier.assert_not_called()
```

This is pseudocode because dependency names and result types vary by application. Real tests must configure the repository with a valid verifier for a password different from the submitted candidate. Do not mock the entire KDF to return `False` in all tests, or the suite fails to prove the adapter is actually invoked properly.

### 6.3. DB Integration Test: Verifier Remains Unchanged

Create a test account with a known verifier, take a snapshot before the failed login, invoke the endpoint/service, and read it back:

```text
BEFORE:
    encoded_verifier = V1
    verifier_revision = 7
    credential_epoch = 4
    password_changed_at = T1
    last_rehashed_at = T0

LOGIN(candidate = wrong password)

AFTER:
    encoded_verifier = V1
    verifier_revision = 7
    credential_epoch = 4
    password_changed_at = T1
    last_rehashed_at = T0

EXPECTED:
    no session issued
    failed_attempt_count may increase
    safe failure audit may be inserted
```

Do not assert the entire row is immutable if the system maintains failed-attempt counters, lockout state, or audit columns. Assert specifically that **credential and session fields** are not unauthorizedly altered.

## 7. Never Rehash on a Wrong Password

Rehash-on-login must only occur **after the candidate verifies as MATCH**. Calling `check_needs_rehash` before verification or rehashing on mismatch could allow an attacker to overwrite a real account's verifier with the hash of a wrong password.

### 7.1. Testing Call Order

```text
EXPECTED CALL ORDER:

1. load current verifier + revision
2. parse allowlisted format and bounded parameters
3. verify(candidate, stored_verifier)
4. if MISMATCH:
       record failed attempt
       return generic auth failure
       STOP
5. if MATCH:
       check policy / needs_rehash
       optionally create new verifier
       CAS update
       continue MFA/account policy
```

### 7.2. Testing That Rehash Is Not Called

```python
def test_mismatch_does_not_rehash(
    auth_service,
    rehash_service,
):
    result = auth_service.login(
        identifier="legacy-user@example.invalid",
        password="not-the-password",
    )

    assert result.authenticated is False
    rehash_service.rehash.assert_not_called()
```

If the system holds legacy bcrypt/PBKDF2 records, wrong passwords must still verify against the old verifier. Never generate an Argon2id hash from a wrong candidate, bump policy versions, or switch formats simply because a client sent a request.

## 8. Testing Malformed, Tampered, and Unsupported Verifiers

This is a distinct negative path from wrong passwords. Examples include:

- Truncated PHC string or missing fields;
- Malformed Base64 salt/digest;
- Prefix not on the allowlist;
- Unsupported KDF version;
- Cost/iterations exceeding limits;
- Digest with invalid size;
- Conflicting metadata format and encoded verifier;
- Missing or disallowed pepper key ID.

### 8.1. Classification Table

| Input/State | Desired Internal Outcome | Session Issued? |
| --- | --- | --- |
| Valid verifier + wrong password | MISMATCH | No |
| Valid verifier + correct password | MATCH | Not yet; account/MFA policy remains |
| Malformed verifier | INVALID_VERIFIER | No |
| Retired/unsupported format | UNSUPPORTED_FORMAT | No |
| KDF cost above maximum | INVALID_VERIFIER or policy reject | No |
| Pepper/KMS timeout | ERROR/UNAVAILABLE | No |
| Database read timeout | ERROR/UNAVAILABLE | No |
| Verifier field null when password login enabled | DATA_INTEGRITY_ERROR | No |

### 8.2. Testing No Fallback to Old Hashes

Suppose a transitioning schema has a new `encoded_verifier` and an old `legacy_hash`. If the new verifier is present but malformed, it must never fall back to `legacy_hash`:

```python
def test_malformed_current_verifier_does_not_fallback(
    auth_service,
    legacy_verifier_adapter,
):
    # Fixture has a current verifier present but malformed,
    # alongside a legacy field from the migration phase.
    result = auth_service.login(
        identifier="user@example.invalid",
        password="candidate",
    )

    assert result.authenticated is False
    legacy_verifier_adapter.verify.assert_not_called()
```

This test protects the **single current verifier source of truth** invariant. Fallback is only permitted when a record has genuinely not yet migrated and transition policy still allows it—not when the active verifier is corrupted.

### 8.3. Testing Cost Bounds Before KDF

A verifier might contain huge `m/t/p` or iteration counts. Before executing the KDF, the adapter must validate configured limits:

```python
def test_rejects_argon2_memory_cost_above_limit(
    verifier_parser,
    kdf_spy,
):
    malformed_or_hostile_phc = (
        "$argon2id$v=19$m=999999999,t=3,p=1$"
        "c2FsdA$ZGlnaWVzdA"
    )

    result = verifier_parser.verify(
        malformed_or_hostile_phc,
        "candidate",
    )

    assert result == "INVALID_VERIFIER"
    kdf_spy.verify.assert_not_called()
```

This pseudocode assumes the parser enforces cost bounds and returns an internal outcome. Never call the KDF just "to see if" a parameter is valid; doing so can trigger resource exhaustion in tests or production.

## 9. Testing Account Enumeration

If the API responds differently for non-existent accounts versus wrong passwords, attackers can enumerate valid accounts:

```text
non-existent identifier -> "User not found"
existing identifier + wrong password -> "Incorrect password"
```

Public responses should share the **same neutral contract**, such as:

```text
"Invalid login credentials."
```

Depending on the threat model, unify status codes, response shapes, redirects, challenge behaviors, and observable side channels. It is not always possible for every request to take the exact same millisecond, so focus on reducing exploitable differences.

### 9.1. Testing Response Shape

```python
def test_unknown_user_and_wrong_password_have_same_public_contract(
    client,
    existing_identifier,
):
    wrong_password = client.post(
        "/login",
        json={
            "identifier": existing_identifier,
            "password": "definitely-wrong",
        },
    )
    unknown_user = client.post(
        "/login",
        json={
            "identifier": "missing@example.invalid",
            "password": "some-candidate",
        },
    )

    assert wrong_password.status_code == unknown_user.status_code
    assert wrong_password.json() == unknown_user.json()
    assert "user_exists" not in wrong_password.json()
```

In real tests, the `existing_identifier` fixture must be created from test data. Never use production accounts. Some systems return generic responses while differing in execution time, requiring separate timing evaluation.

### 9.2. Dummy Verification for Non-Existent Identifiers

One strategy to reduce timing enumeration is running a dummy verification of comparable cost for non-existent identifiers:

- Use a valid dummy verifier generated from a dedicated test/deployment fixture;
- Never use the dummy verifier as a real account's current credential;
- Match the policy/cost to the active system configuration;
- Rate-limit requests before the KDF so attackers cannot abuse the endpoint for KDF DoS;
- Never expose the dummy verifier or format details in public responses/logs.

This mitigates one side channel, not an absolute guarantee of identical timing. If the system supports multiple KDF costs/legacy formats, design a time budget and test distributions rather than assuming one dummy hash masks all differences.

### 9.3. Do Not Test Timing with a Hard Assertion

Never write a test like:

```python
assert abs(time_for_unknown - time_for_wrong_password) < 1
```

Timing depends on CPU scheduling, caches, network, KDF cost, load, and the CI environment. A single-sample assertion is flaky and does not prove anti-enumeration safety. For security/performance assessments, collect many samples in a controlled environment, analyze distributions/variance, and set thresholds according to the threat model. Unit tests should focus on response contracts and control flow.

## 10. Testing Password Inputs and Unicode

Passwords are sensitive data; incorrect encoding or normalization handling can lock users out or create unexpected equivalences.

### 10.1. Do Not Arbitrarily Trim or Alter Case

Passwords are normally verified using the exact string/bytes processed at enrollment. Never automatically:

- `strip()` leading/trailing whitespace;
- Lowercase/uppercase;
- Collapse multiple spaces into one;
- Strip Unicode characters;
- Normalize Unicode at login without normalizing during verifier creation.

If the system has a normalization policy, it must be applied **consistently across enrollment, change, reset, and verify**, with versioning and test vectors.

### 10.2. Input Matrix

| Input | Test Objective |
| --- | --- |
| Correct password | MATCH |
| One character different | MISMATCH |
| Wrong case | MISMATCH if original password is case-sensitive |
| Extra leading/trailing whitespace | Follows contract, no silent trimming |
| Vietnamese Unicode strings | Consistent encoding |
| Combining mark characters | Consistent normalization behavior |
| Emoji/supplementary characters | No UTF-8/UTF-16 truncation |
| Empty string | Per policy; no crash or bypass |
| Very long input | Safely bounded before KDF or handled per explicit contract |
| Null/control characters | Validated/rejected per policy, no silent truncation |
| Invalid UTF-8 at byte layer | Safely rejected, never substituted with replacement strings |

### 10.3. Testing Long bcrypt Inputs

Traditional bcrypt has a 72-byte input limit in many implementations. Different library versions handle overly long inputs differently, including rejection or legacy truncation. Tests must reflect **the exact library/version that created the verifier**, never silently truncating:

```text
Test cases:
    - candidate 71 bytes
    - candidate 72 bytes
    - candidate 73 bytes
    - multi-byte UTF-8 password whose character count differs from byte count

Expected:
    - behavior matches the pinned library contract
    - no silent truncation introduced by application code
    - legacy records use the documented historical verification path
```

Changing semantics is a migration/recovery decision, not an ad-hoc tweak inside the login function.

## 11. Testing Rate Limiting and Failed-Attempt Policies

Password mismatches can be submitted repeatedly to brute-force accounts or exhaust resources. Functional tests must verify rate limiting without turning account lockouts into a DoS weapon.

### 11.1. Rate-Limit Dimensions

- By source/IP/network risk;
- By account identifier or account bucket;
- By device/client/session signals where appropriate;
- By endpoint/tenant;
- By workload and KDF concurrency budget;
- Globally across the system to stop multi-instance bypasses.

Never rely solely on IP, as multiple legitimate users may share NAT while attackers can distribute traffic.

### 11.2. Testing Failed Attempts

```python
def test_wrong_password_increments_failure_counter_only(
    auth_service,
    account_repository,
    session_issuer,
):
    before = account_repository.snapshot("user-1")

    auth_service.login("user-1", "wrong-password")

    after = account_repository.snapshot("user-1")

    assert after.failed_attempts == before.failed_attempts + 1
    assert after.encoded_verifier == before.encoded_verifier
    assert after.verifier_revision == before.verifier_revision
    assert after.credential_epoch == before.credential_epoch
    session_issuer.issue.assert_not_called()
```

Method/field names are pseudocode. If policy uses a separate bucket or records attempts in an audit table, test according to the actual design. Avoid permanent full-account lockouts after N failures; prefer backoff/risk controls that reduce the risk of attackers locking out others.

### 11.3. Testing Rate Limits and Recovery

1. Submit failures below threshold: mismatch response and counter increments per policy;
2. Reach threshold: system applies backoff/challenge/rate limit;
3. Submit from another source: verify account-wide and global policies;
4. Correct password while rate-limited: handled per published contract, no accidental bypass;
5. Rate-limit window expires: authentication can resume per policy;
6. Rate limit cannot be reset simply by changing identifier casing/encoding;
7. Exact counter or account status is never exposed to attackers.

## 12. Testing Pepper, KMS, and Dependency Failures

If password verification uses a pepper, fetching the key is a mandatory dependency of the scheme. When the key is unavailable, the service cannot complete verification.

### 12.1. Cases to Test

| Scenario | Expected |
| --- | --- |
| Right pepper key and right password | Can MATCH |
| Right pepper key and wrong password | MISMATCH |
| Missing key ID | ERROR/UNAVAILABLE or key configuration error |
| KMS timeout | ERROR/UNAVAILABLE, no session issued |
| KMS permission denied | Internal alert, never drop pepper |
| Retired key version still referenced by record | No fallback to another key; recovery/rotation path |
| Wrong HMAC/pepper key | No false MATCH |
| KMS returns malformed response | Fail closed and log error |

### 12.2. Testing No Downgrade on Dependency Failure

```python
def test_pepper_unavailable_does_not_fallback_to_unpeppered_hash(
    auth_service,
    pepper_provider,
    legacy_unpeppered_adapter,
    session_issuer,
):
    pepper_provider.get_key.side_effect = TimeoutError()

    result = auth_service.login(
        identifier="peppered-user",
        password="candidate",
    )

    assert result.authenticated is False
    legacy_unpeppered_adapter.verify.assert_not_called()
    session_issuer.issue.assert_not_called()
```

This is pseudocode for a peppered scheme. Not every system has an unpeppered adapter; the assertion protects a core invariant: **a pepper retrieval failure must never downgrade into a weaker verification branch**.

## 13. Testing Databases, Caches, and Concurrency

A failed verification must never alter the current credential. Yet in multi-instance deployments, races can occur with valid logins, rehashes, resets, or revocations.

### 13.1. Race Between Mismatch and Reset

A wrong-password request may read verifier snapshot `V1`. Simultaneously, the legitimate user resets the password to `V2`. The wrong-password request finishing later must never write `V1` back or overwrite credential revision/epoch.

```mermaid
sequenceDiagram
    participant A as Wrong-password login
    participant B as Valid password reset
    participant DB as Credential DB
    A->>DB: Read V1, revision=7, epoch=3
    DB-->>A: V1
    Note over A: Verify candidate -> MISMATCH
    B->>DB: Commit V2, revision=8, epoch=4
    DB-->>B: Success
    A->>DB: Record failed attempt only
    Note over A,DB: Never write verifier/revision/epoch
    A-->>A: Return generic auth failure
```

### 13.2. Testing Concurrent Mismatches

- Multiple concurrent wrong attempts must not lose failed-attempt counts via lost updates;
- Counters/rate-limit buckets must use atomic updates or defined semantics;
- No failed request may write the verifier;
- Multiple sessions must not be created;
- Events/audits must not contain candidate passwords;
- If an account is suspended/revoked mid-verification, access must not be granted using the stale snapshot.

### 13.3. Stale Cache

If a cache stores verifiers or account status:

- Mismatches must never update the verifier cache;
- Resets/revocations must invalidate/reconcile per policy;
- Stale events must never roll back epoch/revision;
- Cache misses/errors must never fall back to weak credentials;
- Test multi-node behavior to confirm consistency per system guarantees.

Never use a single unit test to claim linearizability. Run integration tests against real databases/coordination systems with failure injection where appropriate.

## 14. Testing Logging, Auditing, and Metrics

Wrong passwords are attacker-controlled input. Logging raw request bodies or `Authorization` headers during negative-path testing can accidentally create a plaintext store of password candidates.

### 14.1. What Must Never Be Logged

- Correct or wrong candidate passwords;
- Full encoded verifiers, salts/digests unless specifically approved;
- Pepper keys, HMAC keys, or KMS plaintext responses;
- Reset tokens, access tokens, session cookies;
- Raw `Authorization` headers;
- Request body contents containing credentials.

### 14.2. Safe Audit/Metrics

You may log:

- Outcome category: `MISMATCH`, `INVALID_VERIFIER`, `UNAVAILABLE`;
- Bounded algorithm family/format family labels;
- Bounded failure reasons;
- Source/risk buckets;
- KDF latency buckets and queue saturation;
- Rate-limit decisions;
- Secret-free request correlation IDs;
- Event ID and timestamp.

Do not use email, username, password, or encoded hashes as high-cardinality metric labels. If account lookup is needed in audits, use controlled internal identifiers in a separately access-controlled store.

### 14.3. Testing Redaction

```python
def test_auth_failure_log_does_not_contain_password(
    caplog,
    auth_service,
):
    candidate = "this-is-a-secret-test-value"
    auth_service.login("user-1", candidate)

    assert candidate not in caplog.text
    assert "Authorization: Bearer" not in caplog.text
```

In real tests, inspect structured log fields and tracing exporters as well. Use unique synthetic secrets for tests; never embed real user passwords in fixtures or snapshots.

## 15. Distinguishing Mismatch from Other Account States

A rejected login can happen for reasons other than the password:

| State | Verification Outcome | Session Issued? | Notes |
| --- | --- | --- | --- |
| Wrong password | MISMATCH | No | Failed attempt per policy |
| Correct password, account disabled | MATCH but policy deny | No | Do not treat disabled account internally as mismatch |
| Correct password, MFA required | MATCH | Challenge only if policy permits | No full session yet |
| Correct password, password expired per policy | MATCH but requires recovery/change | No regular session | Use verified change flow |
| Corrupt verifier | INVALID_VERIFIER | No | Alert/recovery |
| KMS unavailable | ERROR | No | Dependency failure |
| Account does not exist | No real verifier | No | Neutral public response |
| Account rate limited | KDF may not run or policy rejects | No | Do not leak state |

### 15.1. Do Not Fake MATCH to Hide Disabled Accounts

On the public API, messages may be uniform. Internally, however, audit logs must distinguish:

- Password mismatch;
- Correct password but disabled account;
- Suspended account;
- Incomplete MFA;
- Revoked credential;
- Unavailable dependency.

This helps incident response and support avoid confusing credential errors with account-status blocks.

## 16. Testing the API and HTTP Contract

### 16.1. Minimum Endpoint Test Set

| Request | Expected Public Behavior |
| --- | --- |
| Valid identifier + right password + complete MFA | Succeeds per policy |
| Valid identifier + wrong password | Generic authentication failure |
| Non-existent identifier | Same public error contract as wrong password |
| Missing password field | Validation error without leaking account state |
| Wrong type for password field | Safe rejection, no crash |
| Overly long password | Rejected per limit before KDF or per explicit contract |
| Corrupt verifier | Safe response; internal alert/error category |
| KMS/database unavailable | No session issued; appropriate operational response |
| Rate limit hit | Response per rate-limit contract, no password leak |
| Account disabled | Neutral public response; distinct internal state |

### 16.2. Testing That No Cookie/Token Is Issued

On wrong password:

- No valid session `Set-Cookie`;
- No access/refresh tokens;
- No auth grant created;
- No update to last-successful-login;
- MFA not marked satisfied;
- No login-success event emitted;
- No redirect to an authenticated page as though signed in.

Some frameworks set pre-auth anti-CSRF or correlation cookies; tests should distinguish those technical cookies from authenticated sessions.

### 16.3. Preventing Responses from Leaking Verifier Metadata

Error responses must never return:

```json
{
  "error": "wrong_password",
  "stored_algorithm": "bcrypt",
  "cost": 10,
  "pepper_key_id": "key-v1",
  "account_exists": true
}
```

This is an **anti-pattern response**. It leaks account existence, algorithm, and key metadata. Return neutral public responses and keep details in access-controlled internal logs/audits.

## 17. Property and Regression Testing

Beyond fixed cases, property-based testing can generate random inputs to verify invariants:

- Wrong passwords never create a session;
- Wrong passwords never alter the current verifier;
- Malformed verifiers never invoke the KDF beyond bounds;
- Unknown formats never fall back;
- Tokens/sessions are issued only after MATCH + policy pass;
- No log field contains candidate secrets;
- Same verifier + same candidate produces the same outcome under stable dependencies;
- Two verifiers for the same password with different salts both verify correctly.

Pseudocode example:

```python
from hypothesis import assume, given, strategies as st
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import pytest


test_hasher = PasswordHasher(time_cost=1, memory_cost=8_192, parallelism=1)
enrolled_password = "synthetic-enrollment-password"
stored_verifier = test_hasher.hash(enrolled_password)


@given(candidate=st.text(min_size=1, max_size=200))
def test_mutated_password_does_not_authenticate(candidate):
    assume(candidate != enrolled_password)

    with pytest.raises(VerifyMismatchError):
        test_hasher.verify(stored_verifier, candidate)
```

This standalone example uses a synthetic password and low cost for illustration; in large test suites, generate the verifier once in a session/module fixture to avoid running the hashing KDF for every example. `assume` filters out candidates matching the enrolled password. Property tests do not replace test vectors for Unicode, bcrypt length, PHC parsers, and legacy schemes.

### 17.1. Regressions After Algorithm Migration

When migrating bcrypt → Argon2id:

1. Legacy account + wrong password: mismatch on bcrypt, no rehash;
2. Legacy account + right password: verify bcrypt first, only then allow rehash;
3. New account + wrong password: mismatch on Argon2id;
4. Migrated record but malformed: invalid verifier, never try old bcrypt;
5. Rollback to old service: must not be accepted if it cannot read current format;
6. Concurrent password reset: rehash CAS conflict, never resurrect old password.

## 18. Testing Performance and DoS Resistance

Even the negative path must execute the KDF for valid verifiers. Attackers can deliberately flood wrong passwords to burn memory/CPU.

### 18.1. What to Measure

- Verify latency p50/p95/p99 by KDF format/cost;
- KDF concurrency and peak memory;
- Queue wait/backpressure;
- Mismatch/invalid verifier/error rates;
- Rate-limit rejections;
- KMS latency and timeouts;
- Database pool saturation;
- Separate rehash workload (must never occur on mismatch);
- Impact when multiple instances receive concurrent traffic.

### 18.2. Testing Concurrency Limits

Load tests should prove the system:

- Never spawns concurrent KDF calls exceeding the RAM budget;
- Applies backpressure/queueing or rejects per policy under overload;
- Never bypasses rate limits across multiple nodes;
- Never lowers KDF cost to reduce latency during an attack;
- Never lets untrusted verifier parameters request unbounded resources.

### 18.3. Do Not Hardcode Rigid Latency Thresholds in Unit Tests

KDFs are intentionally slow and hardware-dependent. Unit tests should verify logical outcomes. Benchmarks/performance tests run in stable environments near production specs; set thresholds from real latency/RAM budgets rather than one universal constant across all machines.

## 19. Test Fixtures and Safe Data

### 19.1. Use Synthetic Data

- Create test accounts in an isolated DB;
- Generate verifiers from synthetic passwords;
- Never import production dumps just to test wrong passwords;
- Never use real employee passwords as fixtures;
- Never save candidates in snapshots/logs;
- Clean up fixtures/reset DB after tests per procedure.

### 19.2. Create Independent Fixtures

Do not reuse one hardcoded verifier across all tests if tests need to validate salts/costs/parsers. Generate verifiers in fixtures or use vetted public test vectors, never test data that could be confused with production credentials.

### 19.3. Avoiding Flaky Tests

- Mock clocks for expiry/rate-limits;
- Use fake KMS with deterministic outcomes;
- Test concurrency with barriers/latches instead of arbitrary `sleep` calls;
- Use transaction rollback/DB fixture isolation;
- Do not assert timing on a single sample;
- Pin KDF libraries and test behavior on version upgrades;
- Separate the performance suite from the unit suite.

## 20. Comprehensive Test Matrix

| Group | Test Case | Expected |
| --- | --- | --- |
| KDF | Argon2id wrong password | MISMATCH |
| KDF | bcrypt wrong password | MISMATCH |
| KDF | scrypt wrong password | MISMATCH |
| KDF | PBKDF2 wrong password | MISMATCH |
| KDF | Same password, different salts | Two distinct verifiers, both MATCH |
| KDF | Unicode/space/case inputs | Per enrollment/verify contract |
| KDF | bcrypt over 72 bytes | Per pinned legacy behavior, no silent truncation |
| Format | Malformed PHC | INVALID_VERIFIER |
| Format | Unsupported prefix/version | UNSUPPORTED_FORMAT |
| Format | Cost out of bounds | Reject before KDF |
| State | Wrong password | No session/token |
| State | Wrong password | No rehash/write to current verifier |
| State | Wrong password | No credential epoch increment |
| State | Wrong password | Failed-attempt counter per policy |
| State | Right password, disabled account | Policy deny, no full session |
| Enumeration | Non-existent user vs wrong password | Equivalent public response contract |
| Timing | Unknown user vs wrong password | Statistical analysis, no single-sample assertion |
| Pepper | KMS unavailable | ERROR, no downgrade |
| DB | Concurrent reset + mismatch | Current credential not overwritten |
| Cache | Revoke/update during verify | No authorization from stale state per policy |
| Rate limit | Repeated failures | Apply backoff/rate limit |
| Logging | Candidate secret in logs | Absent |
| Session | Wrong password | No auth cookies/tokens |
| Recovery | Legacy verifier | Verifies only via proper adapter during transition |
| Migration | New verifier malformed, old field exists | No fallback to old verifier |
| Performance | Flood of wrong requests | KDF concurrency stays within budget |

## 21. Common Testing Mistakes

| Mistake | Why It Is Insufficient | How to Improve |
| --- | --- | --- |
| Testing only correct passwords | Misses critical negative paths | Test right, wrong, malformed, and unavailable |
| Asserting all exceptions are mismatch | Hides corruption/KMS outages | Classify internal outcomes |
| Mocking KDF to always return False | Never tests real adapter/parser | Include library unit tests and integration tests |
| Wrong password test only checks HTTP 401 | Misses session/DB side effects | Assert tokens, sessions, verifier, epoch, and history |
| Calling rehash before verify | Could overwrite with wrong password | Rehash only after MATCH |
| Falling back to old hash when new hash errors | Could resurrect rotated passwords | Maintain a single current verifier source of truth |
| Comparing digests with custom `==` | Lacks timing safety guarantees | Use library verify or `compare_digest` for raw digests |
| Using Argon2id for per-request random tokens | Burns RAM/CPU, enables DoS | Use digest/HMAC for high-entropy tokens |
| Using SHA-256 for human passwords | Vulnerable to offline guessing | Use salted/costed password KDF |
| Trimming/normalizing password only at login | Users cannot verify original passwords | Enforce consistent tested normalization contract |
| Truncating bcrypt input at 72 bytes yourself | May accept wrong passwords | Preserve exact legacy behavior, handle via migration/recovery |
| Asserting timing with one hard threshold | Flaky, fails to prove side-channel safety | Analyze distributions in security tests |
| Not testing unknown users | Account enumeration may exist | Enforce response contract and dummy verify per threat model |
| Not testing KMS outages | Could bypass pepper | Fail closed and test dependency failures |
| Locking accounts permanently after N failures | Attackers can DoS victims | Use backoff/risk policies and recovery |
| Logging wrong passwords to debug | Creates a secret archive | Redaction and safe structured audits |
| Testing only one instance | Multi-node caches/races untested | Multi-instance integration tests |
| Not pinning KDF libraries | Behavior changes across versions | Pin dependencies + upgrade regression suite |

## 22. Scenario Exercises with Solutions

### Exercise 1 — Wrong Password Still Receives a Session

**Problem:** The API returns HTTP 401, yet the browser still receives a valid refresh token. What test catches this?

**Solution:** Assert that the session/token issuer is never called; verify no session cookie, refresh token, or auth grant exists in the DB. HTTP status alone does not prove no session was created.

### Exercise 2 — Rehashing a Wrong Password

**Problem:** An account uses low-cost bcrypt. A user enters a wrong password; the service still calls `check_needs_rehash` and writes Argon2id. Where is the bug?

**Solution:** Rehash ran before MATCH. Test call order and assert the rehash service is not called on mismatch; verifier/revision/epoch must remain untouched.

### Exercise 3 — Truncated Verifier

**Problem:** A PHC string is missing its digest; the service returns "wrong password" without raising an alert. Why is this wrong?

**Solution:** This is `INVALID_VERIFIER`, not `MISMATCH`. Tests for malformed verifiers must verify fail-closed behavior, internal error classification, and alerting; no fallback.

### Exercise 4 — Account Enumeration

**Problem:** A non-existent user returns 404, while an existing user with a wrong password returns 401. What is the risk?

**Solution:** Attackers can enumerate accounts. Test that response status/body/headers/redirects/challenges share a neutral contract, and evaluate timing side channels separately.

### Exercise 5 — Pepper Timeout

**Problem:** On a KMS timeout, the service skips the pepper and verifies against an unpeppered hash to preserve availability. Is this acceptable?

**Solution:** No. This is a security downgrade. Tests for KMS timeout must confirm `ERROR/UNAVAILABLE`, no session issued, and no weaker adapter invoked.

### Exercise 6 — Long bcrypt Input

**Problem:** A 73-byte password is truncated to 72 bytes and verifies as MATCH. Is this acceptable?

**Solution:** Never truncate arbitrarily. Test the exact legacy library/version behavior, distinguish bytes from Unicode characters, and handle semantics changes through migration/recovery.

### Exercise 7 — Lost Failed-Attempt Counter

**Problem:** Two concurrent wrong attempts both read counter 3 and write 4; the final value is 4 instead of 5. What should be tested?

**Solution:** Concurrent integration tests verifying atomic increments/transactions or update expressions; counters and rate limits must not suffer lost updates.

### Exercise 8 — Rehash Overwrites Newly Reset Password

**Problem:** Request A verifies bcrypt P1; B resets P1 to P2 and commits; A commits a hash of P1 afterward. Why is CAS needed?

**Solution:** Without a conditional update, P1 gets resurrected after reset. A must use CAS against its snapshot revision/epoch; on conflict, it must not write and must revalidate state before issuing a session.

### Exercise 9 — Static Salt

**Problem:** Two accounts with the same password produce identical verifiers; which test exposes this?

**Solution:** Generate two verifiers from the same password and assert they differ while both verify correctly. Investigate CSPRNG/salt handling if the test fails.

### Exercise 10 — SHA-256 for Passwords

**Problem:** A developer uses SHA-256 to test wrong passwords because tests run fast. Can the same approach be used in production?

**Solution:** No. Primitive tests may use digests to illustrate certain properties, but production human passwords require a dedicated KDF. The test suite needs real adapters and benchmarks.

### Exercise 11 — Wrong Unicode Handling

**Problem:** A password created with NFC Vietnamese characters is normalized to NFD at login, causing mismatch. Fix by lowercasing/trimming all input?

**Solution:** No. Define a normalization contract at enrollment/change/verify, version it if changed, and test Unicode vectors. Do not alter password semantics via arbitrary transformations.

### Exercise 12 — Never Log Candidates

**Problem:** The security team wants to log wrong passwords to see which wordlists attackers are trying. What is the risk?

**Solution:** Logs create a repository of candidate passwords that could leak and be tried offline elsewhere. Record only failure categories, risk/source buckets, and controlled metrics; never log secrets.

### Exercise 13 — Cost Out of Bounds

**Problem:** A verifier has a massive Argon2id memory cost; tests call verify and time out. What should proper tests do?

**Solution:** Validate metadata/cost bounds before the KDF and reject invalid verifiers. Test with a spy confirming the KDF is never invoked.

### Exercise 14 — Wrong Passwords Recorded in History

**Problem:** Every failed login appends the candidate to password history. Why is this wrong?

**Solution:** History tracks previously established passwords, not login candidates. Never store wrong passwords; record only failed attempts/risk events per policy.

### Exercise 15 — IP-Only Rate Limiting

**Problem:** An attacker distributes requests across many IPs and bypasses limits. What test detects this?

**Solution:** Test combined account-level, global, tenant, and source controls; never rely on IP alone. Simultaneously avoid permanent lockouts so attackers cannot DoS users.

## 23. Wrong-Password Verification Testing Completion Checklist

- [ ] Distinct contracts exist for `MATCH`, `MISMATCH`, `INVALID_VERIFIER`, `UNSUPPORTED_FORMAT`, and `ERROR/UNAVAILABLE`.
- [ ] Wrong passwords are tested across supported Argon2id, bcrypt, scrypt, and PBKDF2 schemes.
- [ ] Tests use stored salt/cost/PRF/encoding; no hardcoded modern assumptions applied to legacy records.
- [ ] Wrong passwords never issue sessions, access tokens, refresh tokens, or auth grants.
- [ ] Wrong passwords never trigger rehashing, write current verifiers, or increment verifier revisions.
- [ ] Wrong passwords never increment credential epochs or `password_changed_at`.
- [ ] Failed-attempt counters/rate limits/audits change strictly per defined policy.
- [ ] Malformed/unsupported verifiers are classified internally, fail closed, and never fall back.
- [ ] Out-of-bounds KDF costs are rejected before allocating resources.
- [ ] Pepper/KMS/database outages never trigger a weaker verification branch.
- [ ] Public responses do not distinguish non-existent accounts from wrong passwords.
- [ ] Timing side channels are evaluated with proper statistical methods, not single-sample assertions.
- [ ] Unicode, whitespace, case, empty strings, invalid encoding, long inputs, and bcrypt 72-byte behavior are tested.
- [ ] Passwords are never trimmed/normalized/truncated outside a consistent contract.
- [ ] Concurrent mismatches, resets, rehashes, revocations, and cache invalidations are tested.
- [ ] Rate limiting includes account/source/global dimensions without enabling lockout DoS.
- [ ] Logs/traces/metrics never contain passwords, verifiers, tokens, peppers, or `Authorization` headers.
- [ ] Unit tests, DB integration tests, API tests, and multi-instance tests are properly scoped.
- [ ] Fixtures use synthetic data, never copied production credentials.
- [ ] KDF dependencies are pinned with upgrade regression tests.
- [ ] Performance tests measure latency/RAM/concurrency separately without making unit tests timing-dependent.
- [ ] Test suite proves mismatches can never resurrect reset/revoked credentials.

**Completion criteria:** You have built a suite of **functional negative-path tests** proving wrong passwords are always rejected with no successful-authentication side effects, while the system distinguishes mismatches from corrupted verifiers or dependency failures, leaks no account details, never downgrades the KDF, never overwrites credentials, and enforces rate limits/resource bounds. Tests must be repeatable with synthetic data, covering every supported KDF and critical login concurrency races.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, peppers, work factors, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, account enumeration, rate limiting, and authentication.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery flows and reset tokens.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log and audit controls.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): authentication, resource exhaustion, and API abuse.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): hash, verify, exceptions, and rehash checks.
- [Python hashlib — PBKDF2 and scrypt](https://docs.python.org/3/library/hashlib.html): PBKDF2-HMAC and scrypt APIs.
- [Python hmac — compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): digest comparison.
- [pytest documentation](https://docs.pytest.org/): fixtures, exception assertions, and test isolation.
