# Testing Distinct Hashes: Properly Testing Salt and Password Hashing

## 1. Why Must the Same Password Produce Different Hashes?

In the **Functional Testing** chapter, the **"Testing Distinct Hashes"** lesson focuses on an important property of password hashing: **hashing the same password multiple times must produce different encoded hashes when a distinct random salt is used each time**.

Suppose a user registers with the password `correct-horse-example`. If the system always generates the same hash for the same password, two accounts sharing a password will have identical verifiers. Anyone with a database dump can identify accounts that share the same password, and can also leverage a single guess to check multiple records.

A password KDF solves this problem using a **unique salt per credential**. The salt is randomly generated, stored alongside the encoded hash, and fed into the derivation function. Because the salt differs, the resulting hash differs even when the password, algorithm, and work factor are identical.

Illustrative example:

~~~text
Password:       correct-horse-example
Algorithm:      Argon2id
Profile:        argon2id-v3

Hash generation attempt A:
  salt_A:       16 random bytes
  encoded_A:    $argon2id$...salt_A...digest_A

Hash generation attempt B:
  salt_B:       16 different random bytes
  encoded_B:    $argon2id$...salt_B...digest_B

Expected:
  salt_A != salt_B
  encoded_A != encoded_B
  verify(encoded_A, password) == true
  verify(encoded_B, password) == true
~~~

**Do not test by requiring two hashes to be equal to prove the password is correct.** With a secure password hashing API, hash generation typically creates a new salt on every call. During verification, use the `verify(encoded_hash, candidate_password)` API so the library reads the salt and parameters from the stored record.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why the same password can produce multiple different encoded hashes.
2. Distinguish between password, salt, digest, encoded hash, algorithm, and work factor.
3. Write tests proving that hashing twice with different salts yields different results.
4. Verify that each hash still accepts the correct password and rejects incorrect passwords.
5. Distinguish deterministic unit tests from CSPRNG-backed integration tests.
6. Verify that salts are stored and read back accurately, and are not derived from username/email.
7. Test Argon2id, bcrypt, scrypt, and PBKDF2 libraries via the proper APIs.
8. Avoid flaky tests caused by comparing outputs across randomized hash calls.
9. Test malformed hashes, tampering, cost/profile bounds, and compatibility errors.
10. Keep passwords, salts/digests, and full encoded hashes out of test/CI logs.

**Scope:** This lesson tests salt and encoded hash behavior. It does not replace algorithm evaluation, work-factor benchmarking, end-to-end login flow testing, or a security review.

## 2. Concepts to Distinguish Before Writing Tests

| Component | Meaning | Must It Be Secret? |
|---|---|---|
| **Password** | User-entered secret | Yes |
| **Salt** | Unique random value for a single verifier generation | No |
| **KDF/Password hashing algorithm** | Argon2id, bcrypt, scrypt, PBKDF2 | No |
| **Work factor/parameters** | Memory, time, iterations, cost, parallelism... | No, but must be controlled |
| **Digest** | Derived output from password, salt, and parameters | Sensitive; should not be public |
| **Encoded hash/record** | String or structure storing algorithm, parameters, salt, and digest | Sensitive; protect like a verifier |
| **Pepper** | Server-side secret if used by the design | Yes |
| **Verify API** | Checks a candidate password against a stored record | Does not return the original password |

### 2.1. Salt Is Neither a Password Nor a Pepper

The salt is stored alongside the encoded hash so the library can perform verification. The salt does not need to be hidden in a KMS or decrypted. Each credential must have its own salt generated from a cryptographic random source (CSPRNG).

A pepper is an optional server-side secret. It has a different management model and threat model from a salt. **Do not replace per-credential salts with a shared pepper**; also do not log the pepper or put real peppers into test fixtures.

### 2.2. Digest Differs from Encoded Hash

With some APIs, the returned output is a self-describing string containing the algorithm, version, parameters, salt, and digest. For example, an Argon2 PHC string has fields separated by dollar signs. bcrypt has its own encoded format containing variant/cost/salt/hash.

Do not assume every algorithm shares the same format or slice strings at fixed offsets. Tests should use an official parser/API or the application's wrapper.

### 2.3. Same Password, Different Salts

Conceptual model:

\[
H_1 = KDF(P, S_1, C)
\]

\[
H_2 = KDF(P, S_2, C)
\]

With the same password \(P\) and the same profile \(C\), but different salts \(S_1 \ne S_2\), the derived outputs will differ with overwhelming probability under standard deployment conditions.

The salt does not need to be secret. What matters is that the salt is **independent, random, and not misused through reuse**.

### 2.4. Same Salt, Same Password, and Same Parameters

Common password KDFs are deterministic functions when given identical inputs and parameters. Therefore, with the same password, same salt, same algorithm/version, and same parameters, the derived output is typically identical.

This property is useful for testing deterministic test vectors. However, **production must never fix the salt** to achieve identical outputs across hash generations.

## 3. Behaviors That Need Testing

A good test does more than assert that two hash strings differ. It must verify all related properties:

| Property | Expected Behavior |
|---|---|
| Salt generation | Each new credential creation generates a random salt |
| Salt uniqueness | Two generations use different salts in fixed-salt tests or CSPRNG integration tests |
| Encoded hash difference | Same password/profile, different salt → different encoded record |
| Positive verification | Each record verifies successfully with the correct password |
| Negative verification | Different passwords are rejected |
| Persistence | Saving and reading back the record does not alter its format |
| Parameters | Algorithm/version/cost are read accurately from the record |
| Upgrade | Old records still verify; rehash uses a fresh salt and the new profile |
| Tampering | Corrupted or modified records are not accepted |
| Error handling | Malformed records do not cause the application to fail open |
| Logging | Passwords, hashes, and secrets do not appear in logs/test reports |

### 3.1. Testing Only That Two Hashes Differ Is Not Enough

The following test is insufficient:

~~~python
assert hash_password(password) != hash_password(password)
~~~

It can catch an implementation that always returns the same string, but it does not prove:

- That the salts are actually different.
- That both records verify.
- That the database-stored record can still be read back.
- That wrong passwords are rejected.
- That the work factor is preserved.
- That there are no intermittent errors or race conditions.

A proper test verifies **distinct salts, distinct encoded hashes, and correct verification for each record**.

### 3.2. Do Not Compare Outputs Across Algorithms

There is no requirement that an Argon2id hash be "longer", "differ by a certain percentage", or share a prefix with bcrypt. Each library has its own format.

Do not take a SHA-256 digest and compare it directly against an encoded Argon2id string to decide which algorithm is right. Test each implementation through its own contract.

## 4. Deterministic Testing with Two Different Salts

A deterministic unit test can inject two **distinct, test-fixed salts** into a low-level KDF function. The goal is to prove the relationship between salt and output without depending on a CSPRNG.

Conceptual example:

~~~python
def test_same_password_different_salts_produce_different_hashes():
    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    assert salt_a != salt_b

    hash_a = derive_for_test(password, salt_a, TEST_PROFILE)
    hash_b = derive_for_test(password, salt_b, TEST_PROFILE)

    assert hash_a != hash_b
~~~

Here `derive_for_test` and `TEST_PROFILE` are illustrative names. In real code, use the appropriate library API or an application-controlled abstraction.

### 4.1. Why Are Deterministic Tests Useful?

- Results are reproducible on every CI run.
- Independent of salt collision probability.
- Helps detect implementations that accidentally ignore the salt.
- Enables testing serialization/parsers with fixed inputs.
- Avoids needing production credentials or salts.

### 4.2. Never Fix Salts in Production

Some systems add a salt parameter to an API for testing. Prevent the test seam from becoming a production call path:

- Do not allow clients to supply salts.
- Do not allow production configuration to set a fixed salt.
- Do not use a default salt if the caller omits it.
- Do not share a single salt across all accounts.
- Do not reuse a salt simply because the same user changes their password.
- Do not derive a salt from username, email, timestamp, or ID.

If an abstraction allows injecting a salt generator, expose that seam only in test scope or guard it behind explicit configuration/constructors.

## 5. Testing the Production Path Using CSPRNG

Unit tests with fixed salts prove the KDF function uses the salt. However, you also need integration tests calling **the exact API used by actual signup/password change**, to verify the production path generates fresh salts automatically.

Test procedure:

1. Create credential A using a synthetic password.
2. Create credential B using the same synthetic password via the same production service.
3. Parse the records using the official parser/library.
4. Assert salt A differs from salt B.
5. Assert encoded hash A differs from encoded hash B.
6. Verifying A with the synthetic password must succeed.
7. Verifying B with the synthetic password must succeed.
8. Verifying both with a different password must fail.
9. Save/read back via the test repository and repeat verification.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant S as Password service
    participant R as Random salt source
    participant K as Password KDF
    participant DB as Test repository
    T->>S: create(synthetic password)
    S->>R: generate salt A
    R-->>S: salt A
    S->>K: hash(password, salt A, profile)
    K-->>S: encoded hash A
    S-->>T: record A
    T->>S: create(same synthetic password)
    S->>R: generate salt B
    R-->>S: salt B different from A
    S->>K: hash(password, salt B, profile)
    K-->>S: encoded hash B
    S-->>T: record B
    T->>T: assert salt A != salt B
    T->>T: assert encoded A != encoded B
    T->>S: verify(record A, password)
    S-->>T: true
    T->>S: verify(record B, password)
    S-->>T: true
    T->>DB: save/read record A and B
    DB-->>T: records preserved
~~~

### 5.1. Do Not Use Execution Time to Conclude a Salt Is Random

Tests should not merely check hashes generated in two different milliseconds or two requests one second apart. Salts must come from a CSPRNG; timestamps are not secure salts.

### 5.2. Collision Remains Probabilistic

With sufficiently long salts and a proper CSPRNG, the probability of accidental collision is minuscule, though not mathematically zero. Production-path tests can typically assert that two salts differ across a small number of generations, since a collision in a small test is exceedingly unexpected. Do not use a small test to claim absolute uniqueness across the entire system.

At very large scale, track salt length design, entropy, and CSPRNG source; there is no need for a unique index on the salt column if the schema/algorithm does not require it and collision risk is properly handled by design.

## 6. Contract Testing for Argon2id, bcrypt, scrypt, and PBKDF2

Algorithms have different APIs and encoded formats. Create a common application-level abstraction, while letting each adapter call **the library's standard hash/verify API**.

| KDF | New Hash Test | Verify Test | Notes |
|---|---|---|---|
| Argon2id | Hash API auto-generates salt or accepts test salt | Verify API accepts encoded hash | PHC string contains version, parameters, salt, digest |
| bcrypt | `hashpw(password, gensalt(cost))` | `checkpw(password, encoded)` | Encoded string contains salt/cost; byte-based input limit |
| scrypt | Generate salt and call derive API | Re-derive with stored salt/parameters, compare safely | App must store parameters/format explicitly |
| PBKDF2-HMAC | Generate salt, call PBKDF2 with PRF/iterations | Re-derive and constant-time compare | Must store PRF, iterations, salt, output length |

### 6.1. Argon2id

An Argon2 library may provide a high-level API that generates salts automatically and returns a PHC encoded string. Tests should call that API twice, then use the verify API:

~~~python
def test_argon2_same_password_gets_distinct_encoded_hashes():
    from argon2 import PasswordHasher

    ph = PasswordHasher(
        time_cost=TEST_TIME_COST,
        memory_cost=TEST_MEMORY_KIB,
        parallelism=TEST_PARALLELISM,
    )
    password = "synthetic-password-for-test"

    encoded_a = ph.hash(password)
    encoded_b = ph.hash(password)

    assert encoded_a != encoded_b
    assert ph.verify(encoded_a, password)
    assert ph.verify(encoded_b, password)

    assert not ph.verify(encoded_a, "wrong-password")
    assert not ph.verify(encoded_b, "wrong-password")
~~~

The `TEST_...` constants must be a test profile chosen for fast and stable tests; **do not use test costs as the production profile**. Depending on the library, wrong passwords may raise a dedicated exception; tests must match the actual contract rather than assuming every library returns a boolean.

### 6.2. bcrypt

~~~python
def test_bcrypt_same_password_uses_fresh_salt():
    import bcrypt

    password = b"synthetic-password-for-test"
    encoded_a = bcrypt.hashpw(password, bcrypt.gensalt(rounds=TEST_COST))
    encoded_b = bcrypt.hashpw(password, bcrypt.gensalt(rounds=TEST_COST))

    assert encoded_a != encoded_b
    assert bcrypt.checkpw(password, encoded_a)
    assert bcrypt.checkpw(password, encoded_b)
    assert not bcrypt.checkpw(b"wrong-password", encoded_a)
~~~

A bcrypt encoded string includes both salt and cost. Do not extract the digest manually for comparison. Use `checkpw` to verify.

**Input limit:** Many bcrypt implementations process at most 72 bytes. Byte length differs from character count; a Unicode string can exceed the limit even with a modest character count. Test boundaries according to the documentation of the library version in use; do not silently truncate passwords. Some newer versions may reject overly long inputs instead of truncating, so tests must reflect the actual runtime.

### 6.3. scrypt

Low-level scrypt APIs typically require the application to supply the salt and parameters. Tests can create two distinct test salts:

~~~python
def test_scrypt_same_password_different_salts():
    import hashlib

    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    params = {
        "n": TEST_N,
        "r": TEST_R,
        "p": TEST_P,
        "dklen": TEST_DKLEN,
    }

    digest_a = hashlib.scrypt(password, salt=salt_a, **params)
    digest_b = hashlib.scrypt(password, salt=salt_b, **params)

    assert digest_a != digest_b
~~~

This is a primitive test. Integration tests must verify that the application wrapper **generates salts via CSPRNG, stores N/r/p/dklen, and verifies records after reading from the DB**. `maxmem` limits and concurrency must also be verified in operational tests.

### 6.4. PBKDF2-HMAC

PBKDF2 typically requires explicitly storing the salt, PRF, iteration count, output length, and version/format. Deterministic test example:

~~~python
import hashlib
import hmac

def test_pbkdf2_same_password_different_salts():
    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = hashlib.pbkdf2_hmac(
        "sha256", password, salt_a, TEST_ITERATIONS, dklen=TEST_DKLEN
    )
    digest_b = hashlib.pbkdf2_hmac(
        "sha256", password, salt_b, TEST_ITERATIONS, dklen=TEST_DKLEN
    )

    assert not hmac.compare_digest(digest_a, digest_b)
~~~

Production-path tests should call the wrapper to generate a random salt and serialize all metadata. During verification, use `hmac.compare_digest` for digests if the wrapper manages comparison itself; it is preferable to use an evaluated password-hashing library if a full verify API is available.

### 6.5. Do Not Force an Abstraction That Assumes All KDFs Are Identical

An application interface might look like:

~~~text
create(password) -> encoded_record
verify(encoded_record, candidate_password) -> match / mismatch
needs_rehash(encoded_record) -> boolean
rehash(password, encoded_record) -> new_encoded_record
~~~

However, each adapter must enforce format, parameters, byte encoding, salt, and error handling specific to its library. Do not collapse all algorithms into `hash(password, salt, cost)` with identical rules when bcrypt, Argon2id, and other APIs differ.

## 7. Positive and Negative Verification Testing

### 7.1. Positive Tests

For each newly created record:

- The exact password must verify successfully.
- Verification after serialize/deserialize must succeed.
- Verification after test repository write/read must succeed.
- Both records A and B must verify with the same password if both were created from that password.
- Verification must use the stored parameters/salt.

### 7.2. Negative Tests

Verify that:

- Different passwords do not verify.
- Empty or null passwords are handled according to policy without panicking or failing open.
- Different encodings are not silently normalized outside the contract.
- Truncated/malformed hash records are rejected safely.
- Missing salt/digest/parameter fields are not filled with weak defaults.
- Out-of-whitelist costs do not execute the KDF with unbounded resources.
- Hashes from disallowed schemes do not bypass policy.
- Internal exceptions never turn into `true`.

### 7.3. Do Not Assert Wrong Exception Types

Some verify APIs return `False`; others raise `VerifyMismatchError` or an equivalent exception. Tests should use an adapter that normalizes outcomes at the application level while still distinguishing normal mismatches from malformed records, resource exhaustion, and library errors.

Pseudocode example:

~~~text
result = password_service.verify(record, candidate)

assert result == MATCH       # correct password
assert result == MISMATCH    # wrong password

assert malformed_record -> INVALID_RECORD
assert KDF resource error   -> TEMPORARY_FAILURE
assert unexpected exception -> INTERNAL_ERROR

# No error case may ever be mapped to MATCH.
~~~

## 8. Testing Salt Persistence and Database Round Trips

A salt is only useful if the application stores and reads back the record accurately. Tests must cover repository/serialization:

1. Create an encoded hash from a synthetic password.
2. Write the record to the test database.
3. Read the record in a fresh connection/session.
4. Verify the synthetic password against the retrieved record.
5. Check that scheme/profile/version did not change.
6. Check that salt/digest bytes were not trimmed, case-folded, normalized, or truncated.
7. Check that the schema column has sufficient length for current and policy-defined future formats.
8. Check backup/restore or serialization if within integration scope.

### 8.1. Common Persistence Bugs

- Column too short, truncating the encoded hash.
- ORM trimming whitespace or changing encoding.
- Binary salt converted to non-canonical text.
- Base64/hex decoding missing padding or wrong case.
- Schema migration dropping cost/version columns.
- Serializer storing only the digest while dropping the salt.
- API changing format so older parsers cannot read it.
- Hash column logged by ORM debug logging.

Do not test solely by asserting `database_value == original_hash`; **verify the password after reading it back**. Byte-for-byte comparison can serve as a supplemental storage-fidelity check, but verification proves the authentication contract still works.

## 9. Testing Rehash and Profile Upgrades

Different salts also appear when rehashing the same password under a new profile. When upgrading cost or algorithm:

- The old hash must verify before upgrading.
- `needs_rehash` must detect the old profile/cost.
- Rehash generates a new encoded hash with a fresh salt.
- The correct password verifies against the new hash.
- Wrong passwords remain rejected.
- New profile metadata is stored properly.
- CAS/versioning prevents rehash from overwriting concurrent password changes.
- Raw passwords or encoded hashes are not written to telemetry.

Tests can verify:

~~~text
old_record = create_with_profile(password, OLD_PROFILE)

assert verify(old_record, password) == MATCH
assert needs_rehash(old_record) == true

new_record = rehash_after_successful_verify(old_record, password)

assert new_record != old_record
assert parse_profile(new_record) == CURRENT_PROFILE
assert verify(new_record, password) == MATCH
assert verify(new_record, wrong_password) == MISMATCH
assert needs_rehash(new_record) == false
~~~

### 9.1. Do Not Compare Encoded Strings to Detect Password Changes

Both a password change and a rehash can produce a different encoded hash. To know whether the password changed, check the business event/credential version and authenticated flow; do not infer it from `old_hash != new_hash`.

### 9.2. Concurrency Test

Simulate two requests:

- Request A verifies the old password and starts a rehash.
- Request B changes the password, creates a new hash, and commits.
- Request A finishes afterward.

Expected: A's compare-and-swap must not overwrite B's new record. Afterward, the old password must no longer verify once the password change has committed; the new password must verify successfully.

## 10. Testing Malformed Hashes, Tampering, and Parser Limits

Do not trust an encoded record just because it came from the database. DB records can be altered, legacy data may differ in format, migrations can fail, or records can be truncated.

Test cases:

- Unsupported prefix/scheme.
- Missing or invalid version.
- Cost too low/outside policy or too high causing resource exhaustion.
- Wrong salt length or encoding.
- Missing/truncated digest.
- Malformed Base64/PHC delimiters.
- Record containing control/Unicode characters invalid for the format.
- Record with duplicate or unexpected extra fields.
- bcrypt prefix/variant unsupported by runtime.
- Invalid scrypt N/r/p or exceeding `maxmem`.
- Invalid PBKDF2 iterations/PRF/output length.

The outcome must be a classified record error; do not fall back across multiple weak parsers until one accepts it. Do not silently patch cost/parameters inside an encoded record "to make verify run".

### 10.1. Tamper Testing

Modifying a single character in an encoded hash should cause verification to fail or the parser to reject it. Do not assert that every single-character edit always raises one specific mismatch exception; depending on position, the format may become malformed before the KDF runs.

The goal is **never returning MATCH for an invalid record** and never leaking sensitive content via error outputs.

## 11. Testing Encoding, Unicode, and Input Limits

Passwords are user-chosen strings, whereas KDF APIs typically accept bytes or strings using library encoding rules. There must be a consistent contract.

Tests should cover:

- ASCII passwords.
- Unicode passwords with Vietnamese diacritics.
- Non-BMP characters/emoji.
- Composed and decomposed Unicode forms.
- Leading/trailing whitespace if allowed by policy.
- Long passwords and algorithm input boundaries.
- Strings containing null bytes if supported or required to be rejected.
- Byte length differing from character length.

**Do not introduce Unicode normalization in a new version** if the legacy system did not do so; changing normalization can prevent existing passwords from verifying. If policy defines normalization, apply it consistently across create and verify, version the behavior as needed, and test compatibility.

### 11.1. bcrypt and the 72-Byte Limit

Some bcrypt implementations only use up to the first 72 input bytes; handling of longer inputs varies by version. Tests must:

- Check a password with an exact byte length of 72.
- Check a password exceeding 72 bytes.
- Check Unicode strings that exceed the byte limit despite having few characters.
- Confirm whether the current runtime rejects or has defined legacy behavior.
- Never silently truncate so that two distinct passwords are treated as the same credential.
- Re-test semantics of legacy records when migrating libraries.

Do not add pre-hashing to bcrypt without a reviewed design; doing so changes the scheme and format.

## 12. Testing Salt Generators and Random Sources

### 12.1. Testing the CSPRNG Abstraction

If the application generates salts before calling the KDF, unit tests can mock the salt source to verify:

- The salt has the exact length required by policy.
- The generator is invoked on every new credential creation.
- The generated output is passed into the KDF.
- Salts are not derived from clock, username, or non-cryptographic RNGs.
- When the CSPRNG fails, credential creation fails safely rather than using a default salt.

However, **if the library generates salts itself**, do not write a custom generator. Prefer letting the library handle salt generation via its recommended API.

### 12.2. Do Not Use Ordinary PRNGs

Do not use `random.random()`, timestamps, counters, or misused UUIDs instead of a CSPRNG. In Python, `secrets` or `os.urandom` can provide cryptographic randomness; in Node.js use `crypto.randomBytes`; in Java use `SecureRandom`.

Do not write tiny statistical tests and declare the CSPRNG secure. Unit tests verify the contract/call path; evaluating entropy sources and libraries belongs to a security review.

### 12.3. Do Not Assert "Salts Never Collide" on Small Samples as Absolute Proof

Tests may generate two records and assert distinct salts to catch fixed-salt bugs. However, that does not prove the generator can never collide across all runs. Assurance comes from an appropriate CSPRNG, sufficient salt length, and proper usage.

## 13. Property-Based Testing and Test Matrix

Property-based testing helps exercise more passwords/salts/records than a few manual examples. Still, constrain profiles so tests do not become too slow or overload CI.

Useful properties:

1. For any password in the test domain, a successfully created record must verify that password.
2. Any chosen different password must not verify, unless the test intentionally selects identical bytes.
3. Two different salts under the same profile must produce different digests for selected test vectors.
4. Serializing then parsing a record must preserve metadata and verification behavior.
5. Malformed records always fail closed.
6. The active profile is used for new credentials.
7. Rehash upgrades the profile while preserving verification of the authenticated password.
8. No telemetry event contains a canary secret.

### 13.1. Test Matrix

| Test Case | Input/Setup | Expected |
|---|---|---|
| Same password, salt A/B | Same password/profile, two distinct salts | Different hashes |
| Same record, correct password | One valid encoded hash | MATCH |
| Same record, wrong password | Different password | MISMATCH |
| New credential twice | Production create path | Distinct salts and encoded hashes |
| Same salt/profile vector | Test-only fixed inputs | Deterministic output per KDF |
| Storage round trip | Write/read encoded record | Verify remains MATCH |
| Salt missing | Malformed record | INVALID_RECORD |
| Cost out of bounds | Abnormal metadata | Reject before KDF |
| Tampered encoded hash | Altered format/digest | Reject/MISMATCH, never MATCH |
| Rehash legacy | Old profile, correct password | New profile, fresh salt |
| Concurrent password change | Race between rehash and change | CAS does not overwrite |
| Unicode password | UTF-8/contract test | Consistent create/verify |
| bcrypt >72 bytes | Boundary input | Behavior per library/policy |
| CSPRNG failure | Simulated random source failure | No fallback to fixed salt |
| Telemetry canary | Synthetic secret | Absent from logs/traces |

## 14. Avoiding Flaky Tests and False Confidence

### 14.1. Do Not Compare Hashes Across Test Runs Against Fixed Fixtures

If the API uses random salts, the output must change across runs. Do not save an expected encoded hash and assert `hash(password) == expected_string` when the hash function generates a fresh salt. Instead:

- Test output format with an appropriate parser/regex/schema.
- Test verification using the official API.
- Test deterministic vectors at a low level with fixed salts/parameters.
- Test the production path with two generations and verify both.

### 14.2. Do Not Use Sleep to "Wait for Randomness"

A CSPRNG does not need delays. If a test must wait for background storage or events, wait on the completion condition/transaction via test framework primitives rather than sleeping arbitrarily and hoping salts differ.

### 14.3. Do Not Use Heavy Production Costs in Every Unit Test

Argon2id/scrypt/PBKDF2 are designed to consume resources. Unit tests can use a lower test profile **only in the test environment** for speed, while separate integration/performance tests validate the production profile. There must be tests ensuring the production configuration is selected properly; never let a low test profile leak into production.

### 14.4. Do Not Mock Verification in Integration Tests

Unit tests may mock dependencies to check orchestration. Integration tests, however, must call the real KDF library to catch format, encoding, parameter, and persistence bugs. Do not mock `verify` to return `True` and claim password hashing works.

## 15. CI/CD: Integrating Hash Testing into the Pipeline

A well-structured pipeline may include:

~~~mermaid
flowchart TD
    A["Commit / pull request"]
    B["Static checks and dependency review"]
    C["Unit: fixed salt / deterministic vectors"]
    D["Unit: same password, distinct salts"]
    E["Integration: production hash/verify API"]
    F["Repository round-trip"]
    G["Negative/malformed/Unicode/bcrypt boundary"]
    H["Migration + concurrency tests"]
    I["Telemetry canary scan"]
    J["Build artifact"]
    K["Release approval"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K
~~~

### 15.1. Splitting Tests by Cost

- **Fast unit tests:** deterministic salt, format parser, adapter contract, wrong-password.
- **Integration tests:** real library, test repository/database, serialization.
- **Security regression tests:** malformed hash, cost bounds, encoding, no secret in telemetry.
- **Concurrency tests:** rehash/password change CAS, worker limits.
- **Performance tests:** production profile, KDF latency, memory/concurrency on appropriate infrastructure.

Do not run thousands of memory-hard Argon2id operations in parallel on a shared CI runner just to "test more". That can trigger OOM kills or break other jobs.

### 15.2. Protecting Test Reports

Do not print passwords, encoded hashes, salts, or digests in assertion failures. Instead of:

~~~python
assert verify(encoded, password), f"Failed for {password=} {encoded=}"
~~~

use a message without sensitive values:

~~~python
assert verify(encoded, password), "Stored test credential did not verify"
~~~

Do not store test artifacts containing raw secrets in CI logs, screenshots, trace attachments, or long-lived caches. Use synthetic passwords never used in any real environment.

## 16. Real-World Bugs Caught by "Distinct Hash" Tests

| Implementation Bug | Symptom | Catching Test |
|---|---|---|
| Fixed salt in config | Same password/profile yields identical encoded hash | Distinct salt integration test |
| Salt not passed into KDF | Digest does not vary with salt | Deterministic distinct-salt test |
| Salt derived from username | Two accounts sharing username/normalization share salt | Salt source/independence test |
| Salt overwritten with default | Multiple records share the same salt | Persistence/profile tests |
| Digest stored without salt | Verify fails after DB round-trip | Repository round-trip |
| Column truncation | Parser/verify fails on long records | Schema boundary test |
| Verify generates a new salt | Correct password always mismatches | Correct-password test |
| String comparison of hashes on login | Correct password rejected due to different salt | Authentication contract test |
| Cost not read from record | Legacy credentials fail to verify | Backward compatibility test |
| Client-controlled cost | Attacker can select weak or huge cost | Input validation/parser limits |
| Rehash overwrites new password | Old password can return | CAS concurrency test |
| Silent bcrypt password truncation | Two different long passwords both accepted | Byte boundary test |
| CSPRNG failure falls back to constant | Salt repeats across credentials | CSPRNG failure test |
| Encoded hash logged | CI/log sink becomes a verifier store | Telemetry canary/secret scan |

## 17. Pre-Merge Review Checklist

### 17.1. Salt and KDF

- [ ] Every new credential is created with its own salt, generated via CSPRNG or library auto-salt API.
- [ ] Salt is not derived from username, email, timestamp, counter, or constant string.
- [ ] Salt is stored in the encoded record or metadata required for verification.
- [ ] Same password/profile with different salts yields different encoded hashes.
- [ ] Each encoded hash verifies with the original password.
- [ ] Incorrect passwords are rejected.
- [ ] Verification uses the library API and stored parameters.
- [ ] Test profiles are never used as production profiles.
- [ ] Cost/scheme are allowlisted and validated before running the KDF.
- [ ] bcrypt input boundaries are tested by byte length and actual runtime.

### 17.2. Persistence and Migration

- [ ] Database write/read preserves the encoded record intact.
- [ ] Schema does not truncate hashes or drop metadata.
- [ ] Legacy formats have compatibility tests.
- [ ] Rehash generates a fresh salt and uses the current profile.
- [ ] CAS/versioning prevents overwriting password changes.
- [ ] Malformed records fail closed.
- [ ] No automatic fallback to weak algorithms.

### 17.3. Telemetry and CI

- [ ] Passwords, full encoded hashes, salts/digests, peppers, and tokens are never logged.
- [ ] Assertion/error messages contain no sensitive inputs.
- [ ] CI artifacts store no real credentials.
- [ ] Canary secrets do not appear in logs/traces/test reports.
- [ ] Integration tests use real libraries; unit tests mock only within scope.
- [ ] KDF concurrency is bounded in test/performance environments.
- [ ] Tests run deterministically without relying on `sleep` or assuming fixed random outputs.

## 18. Self-Check Questions

1. Why must the same password produce different encoded hashes when using distinct random salts?
2. Does a salt need to be secret? Why must it still be stored?
3. How does a salt differ from a pepper in purpose and management?
4. How does a digest differ from an encoded hash?
5. Why shouldn't you compare encoded hashes directly to verify a password?
6. For the same password, salt, and parameters, what does KDF determinism mean?
7. What property does a unit test with two fixed distinct salts prove?
8. Why is an integration test calling the production hash API still necessary?
9. What bugs can a test checking two different hashes without verifying both miss?
10. Why shouldn't timestamps or usernames be used as salts?
11. How do Argon2id/bcrypt APIs auto-generate salts?
12. Which parameters must scrypt and PBKDF2 store to allow re-verification?
13. Why shouldn't outputs across different algorithms be compared directly?
14. How can wrong passwords be represented via booleans or exceptions depending on the library?
15. How does a malformed hash differ from a password mismatch?
16. Why must out-of-bounds costs be rejected before invoking the KDF?
17. How can bcrypt's 72-byte limit affect Unicode passwords?
18. Why shouldn't Unicode normalization be added on a version upgrade without compatibility testing?
19. What does a repository round-trip test prove that a unit test does not?
20. Why must rehashing also generate a fresh salt?
21. How does CAS protect a password change from a rehash race?
22. Why must low test costs never be used as proof that the production profile is right?
23. Why is `sleep` not a valid way to test random salts?
24. Which secrets must never be placed in assertion messages or CI artifacts?
25. Does a "distinct hashes" test prove the CSPRNG is absolutely secure?

**Key takeaway:** **Two different encoded hashes for the same password is the expected behavior when each credential creation uses its own random salt.** Proper testing must confirm distinct salts, distinct encoded hashes, that both records verify with the right password, and that both reject wrong passwords. Combine deterministic unit tests using distinct fixed salts, integration tests through CSPRNG and real APIs, repository round trips, malformed/Unicode/bcrypt boundary tests, and rehash and concurrency tests. Do not fix salts in production, do not compare hash strings for login, and do not put passwords/hashes into logs or CI reports.
