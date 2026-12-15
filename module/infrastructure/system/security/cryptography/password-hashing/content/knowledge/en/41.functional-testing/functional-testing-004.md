# Testing Distinct Salts: Testing the Independence of Password Hashes

## 1. Why Must Distinct Salts Be Tested?

A **salt** is random data fed into a password hashing/key derivation function (KDF) alongside the password. Every time a password verifier is generated, it needs its own unique salt produced by a cryptographically secure random number generator (CSPRNG). The salt is normally stored with the password hash record so the verifier can reproduce the calculation when the user logs in.

If two accounts use the same password and the system reuses the same salt, they can end up with identical verifiers when the algorithm and parameters match. This exposes password reuse across accounts. A rainbow table or precomputed guessing results can also be reused across multiple records sharing that salt. **A unique salt per verifier generation** forces an adversary to recompute guesses for each salt individually.

The **"Testing Distinct Salts"** lesson belongs to the **Functional Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords safely against offline guessing attacks, distinguishing password hashing from ordinary encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, tuning costs, upgrading hashes, and protecting login flows. This lesson focuses on testing the behavior that **hashing the same password multiple times with different salts must produce different password verifiers, while each verifier still validates the corresponding password**.

### Learning Outcomes

After this lesson, you will be able to:

- Explain what a salt does and why it does not need to be kept secret.
- Distinguish salt from pepper, password hashes, and encryption keys.
- Write tests confirming that the same password + different salts yield different records.
- Verify that each record still accepts the right password and rejects wrong passwords.
- Verify that salts are saved/read back with the record without being dropped or swapped across accounts.
- Test Argon2id, bcrypt, scrypt, and PBKDF2 via appropriate APIs.
- Test registration, password change, reset, rehash, and concurrency handling.
- Avoid flawed tests such as requiring hashes to match, saving fixed salts in production, or implementing custom KDF algorithms.

## 2. What a Salt Is and What It Is Not

A salt is a random byte sequence generated uniquely for each password verifier creation. Conceptually:

\[
\text{verifier} = \operatorname{KDF}(\text{password}, \text{salt}, \text{parameters})
\]

The same password with identical parameters but different salts yields different outputs. When the user logs in, the system retrieves the salt and parameters from the stored record and runs the KDF to compare against the verifier.

| Component | Purpose | Must It Be Secret? | Storage Method |
| --- | --- | --- | --- |
| **Password** | Secret entered by the user to prove identity. | **Yes.** | Never store in plaintext; keep only in minimal processing scope. |
| **Salt** | Gives each verifier a unique input, preventing reuse of precomputed guessing tables across records. | **No.** | Stored alongside the hash record or encoded inside the record format. |
| **Password hash/verifier** | KDF output used to verify passwords. | Sensitive; protect as credential data. | Credential database with controlled access and backups. |
| **Pepper** | Additional out-of-database secret in a peppered password verifier design. | **Yes.** | KMS/HSM/secret manager; never stored in plaintext alongside the hash. |
| **Encryption key** | Encrypts decryptable data. | **Yes.** | KMS/HSM/secret manager per key lifecycle. |
| **KDF parameters** | Specifies algorithm and cost such as memory/time/iterations. | Need not be secret. | Stored in PHC/MCF or managed metadata columns. |

**A salt is neither a second password nor a pepper.** An attacker can read salts from a database dump; a salt's value comes from preventing shared verifiers across accounts with the same password and invalidating precomputed tables built for another salt. Guessing resistance still depends on an appropriate KDF, sufficient cost, and strong passwords.

### Intuitive Example

~~~text
Same password: "correct horse battery staple"

Record A:
  salt = 16 random bytes A
  verifier = Argon2id(password, salt A, profile)

Record B:
  salt = 16 random bytes B
  verifier = Argon2id(password, salt B, profile)

Expected:
  salt A != salt B
  verifier A != verifier B
  verify(record A, password) == true
  verify(record B, password) == true
~~~

Both records still verify the same password, yet they do not expose that two accounts share a password via identical digests.

## 3. Properties to Test

A good test does more than verify two hash strings differ. It must prove the entire lifecycle of the salt and verifier.

| Property | Test Condition | Expected Result |
| --- | --- | --- |
| Salt freshly generated | Hash the same password twice using the record-creation API. | Two independent salts; records differ with overwhelming probability. |
| Salt persisted | Create a record and read it back from storage. | Salt/PHC metadata preserved intact. |
| Verification uses stored salt | Verify the retrieved record with the original password. | Succeeds. |
| Wrong password rejected | Verify the same record with a different password. | Mismatch. |
| No salt reuse across accounts | Two accounts register with the same password. | Each record has its own salt. |
| Password change generates fresh salt | Change password or create new verifier. | Fresh salt; new record verifies new password. |
| Rehash generates fresh salt | Verify legacy record then upgrade profile. | New hash uses fresh salt; old record still verifies during compatibility window. |
| No salt swapping | Cross-swap salts or records between accounts. | Verification fails, no fallback. |
| Tampered record | Modify salt/digest/parameters in record. | Does not verify unexpectedly; errors classified safely. |
| Concurrency | Multiple concurrent requests create verifiers for the same password. | Each creation uses an independent salt; no shared static salt. |
| Restart/persistence | Restart service and read stored record. | Verification still succeeds with stored salt. |
| Secret hygiene | Run tests and inspect logs/traces. | Passwords, full hashes, and peppers are never logged. |

### Distinguish Two Types of Tests

- **Deterministic unit tests:** supply two fixed, distinct salts to verify that the algorithm/serializer/verifier properly incorporates the salt. Fixed salts are strictly for test fixtures.
- **Randomness integration tests:** call the production-like API to create multiple records, verifying fresh salts are generated and records are stored/read accurately. Such tests carry a negligible collision risk, yet cannot prove CSPRNG quality from a single comparison alone.

Never use fixed test-fixture salts in real registration or real password changes.

## 4. Salt Length and Randomness Source

Salts must come from **the operating system's CSPRNG or a trusted password-hashing library**. Never use:

- Current timestamp.
- Username, email, or account ID.
- Application name or fixed string.
- `random.random()` or non-cryptographic PRNGs.
- A hash of the password as the salt.
- A global salt reused across all accounts.

A common choice is **16 random bytes (128 bits)** for modern password KDFs; adhere to algorithm and library requirements. Argon2 specifies a minimum salt length and common profiles use 16-byte salts. bcrypt encodes its salt within its own bcrypt format. For scrypt/PBKDF2, applications usually store the salt alongside metadata or use a versioned record format.

### Salt Collision Probability

If salts are drawn uniformly at random from a $b$-bit space, the probability of at least one collision among $n$ salts can be approximated by:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

With a 128-bit salt and one billion records, the collision probability is roughly \(1.47 \times 10^{-21}\). This is an exceedingly small probability, **not an absolute guarantee against collisions**. The goal is using a strong CSPRNG and never intentionally reusing salts.

### Testing the Generator

- Prefer the password-hashing library's auto-salting API.
- If generating salts manually for a KDF, use a CSPRNG such as `secrets.token_bytes()` or `os.urandom()` in Python.
- Never invent salt generation by concatenating timestamps and account IDs.
- Do not log salts to "prove randomness"; check via test interfaces and fixture data.
- Do not run statistical randomness checks on a few dozen samples and claim the CSPRNG is secure. Randomness quality relies on the OS/library and platform configuration.

## 5. Where Is the Salt Stored?

Two common storage patterns:

### Pattern A: Self-Contained Hash Format

Common formats such as Argon2id PHC strings contain the algorithm name, version, parameters, salt, and digest. bcrypt modular crypt format likewise stores cost, salt, and checksum in a single string.

Illustrative examples (salt/digest segments below are placeholders only):

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
$2b$12$<bcrypt_salt_and_checksum>
~~~

Pros:

- One record holds everything needed for verification.
- Reduces the risk of storing salt in a separate column and mis-pairing accounts.
- Easy to support multiple profiles via an allowlisted parser.

Risks:

- Never log the full string, as the digest is a sensitive credential verifier.
- Must validate scheme, version, cost, and sizes before running the KDF.
- Must bound record length and handle corrupted formats.

### Pattern B: Storing Salt and Digest in Separate Columns

Conceptual schema example:

~~~sql
CREATE TABLE account_credentials (
    account_id BIGINT PRIMARY KEY,
    password_scheme VARCHAR(32) NOT NULL,
    password_version INTEGER NOT NULL,
    password_salt BYTEA NOT NULL,
    password_digest BYTEA NOT NULL,
    password_cost_profile VARCHAR(64) NOT NULL,
    password_updated_at TIMESTAMPTZ NOT NULL
);
~~~

Pros:

- Structured metadata makes querying profiles and migrations easier.
- Schema constraints/lengths can be enforced directly.

Risks:

- Salt and digest updates must be **atomic within the same transaction**.
- Never pair one account's salt with another account's digest.
- Never let clients pick scheme/cost.
- Schema/records must be versioned while maintaining compatible readers.

Do not store the salt redundantly in both a PHC string and a separate column without a clear design reason. Duplicated data can drift out of sync during updates.

## 6. Testing Argon2id: Same Password, Different Salts

Argon2id is a memory-hard password KDF. `argon2-cffi` provides a high-level API that auto-generates salts, and a low-level API accepting explicit salts for deterministic unit tests.

### Unit Test with Explicit Salts

~~~python
import pytest
from argon2.low_level import (
    Type,
    hash_secret,
    verify_secret,
    ARGON2_VERSION,
)
from argon2.exceptions import VerifyMismatchError


PASSWORD = b"correct horse battery staple"
SALT_A = bytes.fromhex("00112233445566778899aabbccddeeff")
SALT_B = bytes.fromhex("ffeeddccbbaa99887766554433221100")


def argon2id_record(password: bytes, salt: bytes) -> bytes:
    return hash_secret(
        secret=password,
        salt=salt,
        time_cost=1,       # Test-only cost; separate production profile.
        memory_cost=8192,  # KiB; test does not represent production config.
        parallelism=1,
        hash_len=32,
        type=Type.ID,
        version=ARGON2_VERSION,
    )


def test_same_password_with_different_salts_has_different_records():
    record_a = argon2id_record(PASSWORD, SALT_A)
    record_b = argon2id_record(PASSWORD, SALT_B)

    assert SALT_A != SALT_B
    assert record_a != record_b

    assert verify_secret(record_a, PASSWORD, Type.ID)
    assert verify_secret(record_b, PASSWORD, Type.ID)


def test_wrong_password_does_not_verify():
    record = argon2id_record(PASSWORD, SALT_A)

    with pytest.raises(VerifyMismatchError):
        verify_secret(record, b"not the original password", Type.ID)
~~~

In this example, the two salts are fixed **strictly so the unit test is repeatable**. Never deploy `SALT_A` or `SALT_B` to production. Test costs are also not default recommendations; choose production profiles via current guidance and benchmarking.

### Integration Test with Auto-Salting API

~~~python
from argon2 import PasswordHasher


def test_password_hasher_generates_a_new_salt_per_hash():
    hasher = PasswordHasher(
        time_cost=1,
        memory_cost=8192,
        parallelism=1,
        salt_len=16,
        hash_len=32,
    )
    password = "same test password"

    record_a = hasher.hash(password)
    record_b = hasher.hash(password)

    # With the same password and same profile, independent salts produce distinct records.
    assert record_a != record_b
    assert hasher.verify(record_a, password)
    assert hasher.verify(record_b, password)
~~~

This is an integration test relying on the library's auto-salting API. Comparing distinct records is a useful check, but should be combined with library contract checks and storage round-trip tests. Never manually parse or rewrite PHC strings in production when the library provides a parser/verifier.

## 7. Testing bcrypt: Salt Embedded in Modular Crypt Format

bcrypt generates salts via `gensalt()` and embeds salt/cost details in the resulting string. Calling `hashpw()` twice with the same password and fresh salts yields different hash strings; `checkpw()` verifies each record.

~~~python
import bcrypt


def test_bcrypt_same_password_gets_different_salts():
    password = b"same test password"

    record_a = bcrypt.hashpw(password, bcrypt.gensalt(rounds=4))
    record_b = bcrypt.hashpw(password, bcrypt.gensalt(rounds=4))

    assert record_a != record_b
    assert bcrypt.checkpw(password, record_a)
    assert bcrypt.checkpw(password, record_b)
    assert not bcrypt.checkpw(b"wrong password", record_a)
    assert not bcrypt.checkpw(b"wrong password", record_b)
~~~

Notes:

- `gensalt()` is the salt generation API; do not assemble salt strings manually.
- `rounds=4` is a test-only example for speed, not a production profile.
- bcrypt has password length limits depending on implementation/variant; test input boundaries and actual library behavior.
- Never store the salt elsewhere and assemble strings for `checkpw()`. Pass the exact generated bcrypt record.
- Never compare raw bcrypt records across two hash calls as a way to check password correctness; use `checkpw()`.

## 8. Testing scrypt: Salt and Parameters Must Be Stored Together

`hashlib.scrypt()` returns a derived key; it does not produce a unified PHC record like Argon2id. The application must store the scheme, parameters, salt, and digest in a versioned record format.

Test helper example:

~~~python
import hashlib
import hmac


SCRYPT_N = 2 ** 12
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_MAXMEM = 64 * 1024 * 1024


def scrypt_derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )


def test_scrypt_same_password_different_salts():
    password = b"same test password"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = scrypt_derive(password, salt_a)
    digest_b = scrypt_derive(password, salt_b)

    assert salt_a != salt_b
    assert not hmac.compare_digest(digest_a, digest_b)

    assert hmac.compare_digest(scrypt_derive(password, salt_a), digest_a)
    assert hmac.compare_digest(scrypt_derive(password, salt_b), digest_b)
~~~

In a real application, each record must carry full `N,r,p`, output length, salt, and scheme version. `maxmem` is an operational limit of the implementation; configure and test according to your library/OpenSSL runtime. Never trust parameters from an unvalidated record, as huge cost values can cause DoS.

## 9. Testing PBKDF2: Same Independent Salt Principle

PBKDF2-HMAC is not memory-hard like Argon2id/scrypt, yet still requires a unique random salt per verifier and a policy-compliant iteration count.

~~~python
import hashlib
import hmac


PBKDF2_ITERATIONS = 10_000  # Test-only; production per approved policy.
PBKDF2_DKLEN = 32


def pbkdf2_derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password,
        salt,
        PBKDF2_ITERATIONS,
        dklen=PBKDF2_DKLEN,
    )


def test_pbkdf2_same_password_different_salts():
    password = b"same test password"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = pbkdf2_derive(password, salt_a)
    digest_b = pbkdf2_derive(password, salt_b)

    assert salt_a != salt_b
    assert not hmac.compare_digest(digest_a, digest_b)

    assert hmac.compare_digest(pbkdf2_derive(password, salt_a), digest_a)
    assert hmac.compare_digest(pbkdf2_derive(password, salt_b), digest_b)
~~~

10,000 iterations is a test-only value to keep unit tests fast; it is not a production configuration. Production records must store PRF, iterations, salt, output length, and version so the verifier knows exactly how to recompute.

## 10. Comparing Test Contracts Across Four Algorithms

| Test | Argon2id | bcrypt | scrypt | PBKDF2 |
| --- | --- | --- | --- | --- |
| Auto salt generation | `PasswordHasher.hash()` | `gensalt()` + `hashpw()` | Application/CSPRNG or wrapper | Application/CSPRNG or wrapper |
| Where is salt stored? | Inside PHC string | Inside bcrypt record | Application schema/format | Application schema/format |
| Verify | `verify()` / `verify_secret()` | `checkpw()` | Re-derive + constant-time compare | Re-derive + constant-time compare |
| Same password, different salt | Distinct records | Distinct records | Distinct digests | Distinct digests |
| Wrong password | Mismatch exception/false per API | `checkpw` false | Compare false | Compare false |
| Cost | `m,t,p` | bcrypt cost | `N,r,p` | PRF/iterations/dkLen |
| Manage format manually? | Usually no with PHC-aware library | Usually no with bcrypt record | Yes, if API returns derived key only | Yes, if API returns derived key only |

**Do not force identical verification mechanics across all algorithms.** For Argon2id/bcrypt, the library typically manages record formatting and salts. For low-level scrypt/PBKDF2 APIs, the application must design a versioned format and harden its parser. All approaches require constant-time comparison whenever the application compares derived keys directly.

## 11. Testing Salts Through Registration and Login Flows

An isolated unit test does not prove the entire persistence flow works properly. Service-level end-to-end tests with a test database and synthetic passwords are required.

### Registration Flow

1. Client submits password over TLS.
2. Service checks input length and policy.
3. Service calls the library to create a password verifier; the library generates a fresh salt or the adapter calls the CSPRNG.
4. Service saves the complete record inside a transaction.
5. Response omits password, salt, and digest.

**Expected:** Two test accounts registering with the same password receive two distinct verifier records, and both can log in using that password.

### Login Flow

1. Service looks up the right credential record by account.
2. Parses scheme/cost/salt from the record and validates against the allowlist.
3. Calls the verifier with the candidate password and stored record.
4. Does not generate a new salt to verify.
5. If password matches, proceeds to MFA/account-state checks; issues session only after policy completion.

**Expected:** Correct password verifies; wrong password is rejected; stored salt is used accurately; no fallback if the record is corrupted.

### Password Change/Reset Flow

- New password creates a verifier with a fresh salt.
- Salt/digest/parameters are written atomically.
- Old password stops verifying once the transaction commits.
- If password change and login run concurrently, optimistic locking/CAS prevents stale rehashes from overwriting the new credential.
- Reset tokens or recovery proofs are consumed per separate transaction/policy.

### Rehash Flow

- Verify old record using old scheme and old salt.
- Generate new verifier only after password matches.
- New hash uses writer profile and fresh salt.
- CAS protects against races with password change/reset.
- Old record is replaced only when CAS succeeds; conflicts must not blindly retry overwriting.

## 12. Integration Test Example with a Mocked/Test Repository

The following pseudocode illustrates the service contract; `credential_store` and `auth_service` are application test dependencies.

~~~python
def test_two_accounts_with_same_password_get_distinct_verifiers(
    auth_service, credential_store
):
    password = "same password for test only"

    account_a = auth_service.register("a@example.test", password)
    account_b = auth_service.register("b@example.test", password)

    record_a = credential_store.get(account_a.id)
    record_b = credential_store.get(account_b.id)

    assert record_a.verifier != record_b.verifier

    assert auth_service.verify_password(account_a.id, password)
    assert auth_service.verify_password(account_b.id, password)

    assert not auth_service.verify_password(account_a.id, "wrong password")
    assert not auth_service.verify_password(account_b.id, "wrong password")
~~~

This test must ensure registration calls a separate salt generator per record. If using a mock generator, configure it to return two distinct fixture salts and assert both calls; also maintain integration tests using the real library/CSPRNG in the test environment.

Never let two test accounts share one salt just to simplify testing. To test behavior with fixed salts, isolate that into a low-level test helper with fixtures in test code—never persist fixed salts in a shared database.

## 13. Negative Tests and Data Corruption Checks

Distinct salts are critical, yet parsers and storage layers can also introduce bugs.

| Case | How to Inject Fault in Test | Expected Result |
| --- | --- | --- |
| Missing salt | Remove salt field in custom record. | Reject record; never generate a new salt during verify. |
| Empty salt | Store salt of length 0. | Reject per format/profile policy. |
| Salt too short | Use salt shorter than policy/algorithm requirement. | Reject invalid record. |
| Salt too long | Record exceeds parser/schema bounds. | Reject before KDF; no unbounded allocation. |
| Cross-account salt swap | Pair A's salt with B's digest. | Verification fails. |
| Swapped digest | Use digest from another account. | Verification fails. |
| Single-bit salt flip | Modify one byte in salt. | Original password no longer verifies against modified record. |
| Altered cost | Change `m/t/p` or `N/r/p` outside allowlist. | Reject before running KDF. |
| Altered scheme | Change Argon2id prefix to another scheme. | Reject/parse per actual scheme; no blind fallback. |
| Corrupt Base64/encoding | Truncate salt or digest string. | Parser returns safe error. |
| Truncated record | Truncate PHC/MCF or custom record. | Does not verify successfully. |
| Wrong password encoding | Input bytes/string violates contract. | Handle per encoding policy, no fallback. |
| DB read error | Credential row unreadable. | Verifier error; never treat as password mismatch or success. |
| Duplicate registration | Same account created twice due to retry. | Transaction/idempotency policy avoids corrupt records; each credential record has valid salt. |
| Rehash conflict | Password reset occurs between verify and update. | CAS does not overwrite new record. |

**Do not expect every salt modification to raise a parser error.** A modified salt can still be a valid byte string with a different value; in that case the KDF derives a different digest and the original password fails to match. That is normal verifier behavior.

## 14. Testing Concurrency and Cross-Request Independence

An implementation bug can occur when a salt is generated once at module/process level and reused across all requests.

Anti-pattern example:

~~~python
# WRONG: global salt generated once and reused.
GLOBAL_SALT = b"fixed-test-salt-1234"

def create_password_hash(password):
    return kdf(password, GLOBAL_SALT)
~~~

The proper approach is letting the library auto-generate salts on every hash call, or calling the CSPRNG inside the record creation function:

~~~python
import secrets

def create_salt():
    return secrets.token_bytes(16)


def create_record(password: bytes, kdf):
    salt = create_salt()
    digest = kdf(password, salt)
    return {
        "salt": salt,
        "digest": digest,
    }
~~~

This helper only illustrates CSPRNG salt generation; `kdf` must be an approved password KDF, and real records must also store scheme/parameters/version. Never implement a custom KDF.

### Concurrency Tests

- Run multiple concurrent registration tests.
- Inspect salts from the test store or test adapter without logging passwords/hashes.
- Confirm the generator is called once per verifier creation.
- Confirm salts are not shared via caches/global variables.
- Read each record back and verify with its corresponding password.
- Restart the process between registrations to ensure no reliance on in-memory state.
- Test transaction rollbacks: uncommitted records must never be usable as valid credentials.
- Do not run heavy production-cost load tests without resource limits.

With 128-bit salts, collision odds for two random salts are vanishingly small. Tests may inspect a batch of salts in fixtures, but **never use small-sample statistics to claim the CSPRNG is secure**.

## 15. Testing Migrations: Fresh Salt After Profile Upgrade

When upgrading from legacy PBKDF2/bcrypt/scrypt or an older Argon2id profile to the current profile, rehashing must generate a fresh salt. Never keep the old salt and merely edit the cost in the record.

~~~mermaid
flowchart TD
    A["Load legacy password record"] --> B["Validate old scheme and cost"]
    B --> C["Verify candidate with stored salt"]
    C --> D{"Password matches?"}
    D -- "No" --> E["Reject; no new salt/hash"]
    D -- "Yes" --> F{"Needs rehash?"}
    F -- "No" --> G["Continue authentication policy"]
    F -- "Yes" --> H["Generate fresh salt"]
    H --> I["Hash with current writer profile"]
    I --> J["CAS old record/version to new record"]
    J --> K{"CAS success?"}
    K -- "Yes" --> L["Record migration metadata"]
    K -- "No" --> M["Do not overwrite; reconcile state"]
    L --> G
    M --> G
~~~

Tests must cover:

- Wrong password creates no new salt/hash.
- Right password on an outdated profile creates a new record with a different salt.
- New record verifies the right password.
- New record rejects wrong passwords.
- CAS conflicts do not overwrite changed/reset passwords.
- Subsequent logins do not repeatedly rehash once the profile is current.
- If rehash is deferred due to capacity, the old record still verifies per policy and is tracked.
- Never store plaintext waiting for MFA or queued migration.

## 16. Notes on Unicode, Encoding, and Password Normalization

Salts are byte strings; password inputs must also be converted to bytes under an explicit library contract. Unicode differences can cause two visually identical strings to have different byte representations.

For instance, a character may be represented as a precomposed code point or a base character followed by a combining mark. The system needs a **stable encoding/normalization policy** from registration through login, and must never silently alter existing passwords without a migration plan.

Tests must cover:

- ASCII passwords.
- Passwords with Vietnamese diacritics.
- Passwords with emoji and non-BMP characters.
- Passwords containing combining characters.
- Strings with leading/trailing whitespace.
- Long passwords at input limit boundaries.
- Consistent encoding of identical Unicode strings across registration and login.
- Never arbitrarily normalizing or trimming passwords on one endpoint when another does not.

**Never normalize salts as text.** Salts are raw bytes stored/read per the record's encoding; Base64 is merely the serialization representation.

## 17. Avoid Bad Tests: False Assertions

| False Assertion | Why It Is Wrong | Proper Way to Test |
| --- | --- | --- |
| Same password must yield same hash. | Fresh salts make verifiers differ. | Verify each record against the right password. |
| Two accounts with the same password can share a salt to save space. | Exposes password reuse and weakens precomputation defenses. | Generate a distinct salt per record. |
| Salts must be encrypted because they are secrets. | Salts need not be secret; secret protection is the role of peppers/keys. | Store salt with verifier, protect record as credential data. |
| Verify must generate a fresh salt. | Verifier needs the stored salt to reproduce the KDF. | Verify uses the salt in the record. |
| Salt in a PHC string can be changed without rehashing. | Digest will no longer match the input. | Verify password then create a new record with a fresh salt. |
| Distinct salts guarantee strong passwords. | Salts do not increase password entropy. | KDF/work factor, password policy, and MFA remain essential. |
| Salts replace peppers. | Salts are public; peppers are supplementary secrets. | Manage peppers separately if used by architecture. |
| Distinct salts remove the need for slow KDFs. | Attackers can still brute-force individual records. | Use Argon2id/scrypt or approved KDF with proper cost. |
| Salts/hashes can be logged for debugging. | Full verifiers are sensitive data; logging widens leak surfaces. | Log profile ID and test outcome. |
| A test of 100 unique salts proves the CSPRNG is secure. | Small samples do not prove entropy/randomness quality. | Rely on trusted CSPRNG, integration tests, and config review. |

## 18. Practical Scenarios

**Scenario A — Two accounts use the same password and have identical hashes.** Inspecting the database shows two PHC strings with the same digest and salt.

*Analysis:* The application may be using a static salt or reusing salts. Inspect salt generation and record serialization; generate a distinct salt per verifier. If the DB already holds shared-salt records, plan rehashing upon password verification or password resets for inactive accounts.

**Scenario B — A test requires matching hashes to prove login works.** The test hashes the same password twice and compares strings.

*Analysis:* Wrong assertion because fresh salts make hashes differ. Check `verify(record_a, password)` and `verify(record_b, password)` instead of asserting record equality.

**Scenario C — A developer hardcodes a salt for deterministic test results.** The test value gets copied into production code.

*Analysis:* Deterministic fixtures belong strictly in unit tests. Production must use a CSPRNG or library auto-salting API; audit configs and code paths so fixtures never ship.

**Scenario D — Salt is stored in a separate column, but updates are non-transactional.** A request updates the digest first, then fails before updating the salt.

*Analysis:* The record ends up with an incompatible salt/digest pair. Update scheme, parameters, salt, and digest atomically; use CAS for password changes/rehashes.

**Scenario E — Salts get swapped between two accounts.** An ORM mapping bug fetches account A's salt with account B's digest.

*Analysis:* Password verification fails or records break. Verify primary/foreign keys, stable account-ID queries, transactions, and integration tests reading back exact rows.

**Scenario F — Login generates a new salt before verifying.** A developer assumes every login needs a fresh salt and calls the generator before the KDF.

*Analysis:* Fresh salts are only for creating verifiers. Login must read the stored salt; replacing the salt before verifying causes valid passwords to fail. Only rehashing creates a new salt after successful verification.

**Scenario G — Rehash reuses the old salt.** While raising Argon2id memory cost, the service keeps the old salt and swaps parameters.

*Analysis:* Recomputing the digest is possible, yet good policy generates a fresh salt for the new verifier so every record creation has an independent input. Never patch costs inside strings; generate a new record via the library and CAS.

**Scenario H — PBKDF2 and scrypt store digests but forget salts.** After a restart, the service cannot verify records.

*Analysis:* Salt/parameters are mandatory record fields. Store complete metadata, version schemas, and test restores; never guess salts or fall back to default values.

**Scenario I — CSPRNG fails and code falls back to timestamp salts.** The service tries to keep registrations running when randomness errors out.

*Analysis:* Never downgrade to timestamps, usernames, or insecure RNGs. Fail closed for verifier creation, alert on entropy/runtime failures, and restore the CSPRNG source.

**Scenario J — Random salt test flakes occasionally.** The test generates two random salts and asserts they differ.

*Analysis:* Collisions have tiny but non-zero probability. For deterministic unit tests, use two distinct fixture salts; CSPRNG integration tests can verify larger samples without treating them as mathematical proof or generator certification.

**Scenario K — Salts are logged alongside password hashes.** The team assumes salts are public so logging the full record is fine.

*Analysis:* Salts are not secret, yet digests remain verifiers susceptible to offline cracking. Never log PHC/MCF strings or account-linked salt/digest pairs; log only scheme/profile and outcome.

**Scenario L — Unicode passwords register and log in under different encodings.** One endpoint trims/normalizes while another does not.

*Analysis:* Passwords can fail to verify even with the right salt. Unify byte/Unicode policy from the start and test Unicode vectors; never alter existing passwords without a migration plan.

## 19. Functional Testing Matrix

| Test Case | Expected Result |
| --- | --- |
| Same password, two distinct fixture salts, Argon2id | Two distinct records; both verify accurately. |
| Same password, Argon2id auto-salting API twice | Two distinct records with overwhelming probability; both verify accurately. |
| Wrong password against Argon2id record | Mismatch; no new record created. |
| Same password, bcrypt `gensalt()` twice | Two distinct bcrypt records; `checkpw` succeeds on both. |
| Wrong password against bcrypt | `checkpw` returns false. |
| Same password, scrypt with two distinct salts | Distinct derived keys; each reproduces cleanly with its salt. |
| Same password, PBKDF2 with two distinct salts | Distinct derived keys; verified via constant-time compare. |
| Salt/digest persisted and read back | Record intact and correct password verifies after restart. |
| Two accounts, same password | Independent verifiers, no shared salt. |
| Password change | Fresh salt, new password verifies; old password stops matching. |
| Reset/recovery | Fresh salt after valid reset; token consumed per policy. |
| Rehash legacy | Verified with old salt; new hash has fresh salt and new profile. |
| Rehash CAS conflict | Does not overwrite recently changed/reset password. |
| Missing or empty salt | Record rejected before KDF per policy. |
| Salt length out of bounds | Parser rejects safely. |
| Cross-account swapped salt | Verification fails; no fallback. |
| Cost parameters outside allowlist | Rejected before allocating resources. |
| Concurrent registration | Each record creation calls generator independently; no global salt. |
| Process restart | Verification relies on stored salt, not in-memory state. |
| Unicode/password boundaries | Stable encoding, behavior follows policy. |
| Logging | Contains no passwords, full hashes, account-linked salts, peppers, or tokens. |
| Backup/restore test | Salt and verifier restored synchronously; login test passes. |

## 20. Pre-Release Checklist

- [ ] Every password verifier creation uses a fresh salt from a CSPRNG or library's safe API.
- [ ] No global/static salts or salts derived from usernames, timestamps, or passwords.
- [ ] Salt length fits algorithm/profile; 16 random bytes is a common choice to verify per library.
- [ ] Salts are stored with the hash record or in columns bound to the right account.
- [ ] Verification uses stored salts and parameters, never generating a new salt.
- [ ] Same password with two distinct salts yields distinct verifiers and both verify.
- [ ] Wrong passwords are rejected across all schemes.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 use proper APIs and record formats; no custom KDFs.
- [ ] For scrypt/PBKDF2, scheme, parameters, salt, output length, and version are stored completely.
- [ ] For PHC/MCF, full verifiers are never logged and records are validated before KDF.
- [ ] Password change/reset/rehash generate fresh salts and update records atomically.
- [ ] CAS/optimistic locking prevents rehashes from overwriting password changes/resets.
- [ ] Deterministic unit tests use isolated fixture salts; fixtures cannot be selected in production.
- [ ] Integration tests invoke real libraries/CSPRNGs in test environments.
- [ ] Concurrency tests find no shared salts caused by caches/global variables.
- [ ] Restarts/backups/restores preserve salt and verifier pairs intact.
- [ ] Unicode/encoding/normalization rules are defined and tested consistently.
- [ ] Passwords, password-derived fast hashes, salt/digest pairs, peppers, and tokens are never logged.
- [ ] KDF costs are benchmarked; distinct-salt tests do not replace work-factor and rate-limit tests.
- [ ] CSPRNG/entropy failure tests exist: verifier creation fails safely without weak fallbacks.

## 21. Key Takeaways

**Salts must differ across password verifier creations; the same password with different salts must produce different records, yet each record must still verify that exact password.** This property must be tested for Argon2id, bcrypt, scrypt, and PBKDF2.

In production, use a CSPRNG or the library's salt-generation API, store the salt alongside scheme/parameters/digest, and verify using the exact stored salt. On password changes or rehashes, generate a fresh salt and commit records atomically. Salts may be public, yet password hash records remain sensitive; **salts do not replace peppers, work factors, strong passwords, rate limits, or MFA**.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, password KDFs, Argon2id, bcrypt, scrypt, and PBKDF2.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, salts, and KDF parameters.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters and salts.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verifiers, salts, and password protection.
- Python, [hashlib documentation](https://docs.python.org/3/library/hashlib.html) — `scrypt` and `pbkdf2_hmac`.
- Python, [secrets documentation](https://docs.python.org/3/library/secrets.html) — generating cryptographically secure random data.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — APIs for creating and verifying Argon2id PHC records.
- [bcrypt package documentation](https://pypi.org/project/bcrypt/) — `gensalt`, `hashpw`, and `checkpw`.
