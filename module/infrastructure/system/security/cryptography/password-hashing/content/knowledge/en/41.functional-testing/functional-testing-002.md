# Testing Correct Password Verification

**Testing correct password verification** verifies that a password accurately entered by a user is successfully verified by the system against the **stored password hash**, using the exact algorithm, salt, parameters, and string-to-byte conversion rules used when the credential was created. This is the core check of the login flow: legitimate users must be able to log in after registration, after changing their password, and after credential data is read back from storage.

A test that merely calls the hash function and compares two resulting strings is wrong. Password KDFs typically generate a **random salt**, so hashing the same password twice can produce different encoded hashes. To test a correct password, tests must **verify the candidate password against the stored encoded hash** using the KDF library's API.

This lesson belongs to the **Functional Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords safely against offline guessing attacks, distinguishing one-way password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, using salts, tuning work factors, upgrading hashes, and protecting the login flow. This lesson focuses on **successful verification behavior when the user enters the correct password** and the conditions that must hold for that result to be trustworthy.

**Expected outcome:** Given a valid credential, the correct password must verify successfully against the stored record; wrong passwords, corrupted records, or disallowed account states must not grant access. Tests must also confirm that the application does not store plaintext, does not alter salt/cost during verification, and does not confuse "password correct" with "authorized for a full session".

## 1. The Verification Contract

A verification operation takes two main inputs:

1. **Candidate password:** the string just entered by the user.
2. **Stored credential:** the encoded hash or record containing algorithm, version, salt, cost, digest, and related metadata.

The verifier prepares the candidate into bytes according to the record's encoding policy, then calls the matching KDF implementation to verify. Conceptually:

~~~text
candidateBytes = prepare(candidatePassword, stored.encodingPolicy)
valid = KDF_Verify(
    algorithm = stored.algorithm,
    parameters = stored.parameters,
    salt = stored.salt,
    digest = stored.digest,
    candidate = candidateBytes
)
~~~

For the correct password, the verification result must be `true`. For any other password, the result must be `false` or a mismatch exception per the library API. **Do not compute a new hash with a fresh salt and compare strings**, because the outputs will differ even when the password is right.

### Distinguishing Three Outcomes

| Outcome | Meaning | Should a Full Session Be Issued? |
|---|---|---|
| Password verify succeeded | Candidate matches credential record | Only if all other account/MFA checks also pass |
| Password mismatch | Candidate does not match | No |
| Verification could not execute | DB, KMS, KDF capacity, or record format failed | Must not assume wrong password or bypass |

**Correct verification is a necessary condition, not a sufficient condition for successful login.** An account may be disabled, require a reset, require MFA, or be under a security hold even when the password matches.

## 2. Flow to Be Tested

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Login API
    participant DB as Credential store
    participant P as Encoding policy
    participant KDF as Password KDF
    participant S as Account / session policy

    U->>API: Submit identifier and password
    API->>DB: Read credential record
    DB-->>API: Encoded hash + metadata
    API->>P: Prepare password per record policy
    P-->>API: Candidate bytes
    API->>KDF: Verify candidate against encoded hash
    KDF-->>API: Match / mismatch
    alt Password mismatch
        API-->>U: Generic login failure response
    else Password match
        API->>S: Check account, MFA, and security state
        S-->>API: Full auth / step-up / deny
        API-->>U: Appropriately scoped session or challenge
    end
~~~

Tests should observe these boundaries:

- The API receives the candidate password accurately.
- The credential is read from the storage source.
- The verifier uses stored metadata.
- Match results are passed accurately to account checks.
- No full session is issued if MFA or account policy is not satisfied.
- Passwords are never written to logs, traces, events, or the database.

## 3. Testing at the Right Layer

| Test Layer | What to Verify | Example |
|---|---|---|
| **Unit test** | KDF adapter verifies candidate against encoded hash | Hash fixture then verify same password |
| **Repository integration** | Hash and metadata are stored/read intact | Create credential, read back from database, verify |
| **Service integration** | Login service calls verifier properly and handles result | Correct password produces authenticated result |
| **API end-to-end** | User logs in via HTTP successfully | Register, log out, log back in |
| **Cross-node test** | Another node can verify created record | Node A hashes, Node B verifies |

A unit test calling the KDF library directly does not prove the login API reads the right database column. An API test that mocks the verifier to return `true` also does not prove the KDF library is invoked properly. Have at least **unit tests for the adapter and integration tests going through the credential store**.

## 4. Preparing Safe Fixtures

Use dedicated synthetic accounts and passwords for testing:

~~~json
{
  "account_id": "verify-demo-001",
  "identifier": "alice@example.test",
  "test_password": "Synthetic-Password-42!",
  "encoding_policy_id": "utf8_nfc_v1",
  "credential_version": 1,
  "account_status": "ACTIVE"
}
~~~

This fixture is strictly for test environments. The `test_password` field is an input to the test runner, **not a column persisted in the credential table**.

### Recommended Fixtures

- A valid ASCII password.
- A Unicode password with diacritics.
- A password with leading/trailing whitespace to confirm no automatic trimming.
- A wrong password differing by one character.
- A valid encoded hash for each supported algorithm.
- A legacy record with an older cost/encoding policy.
- A corrupted record or invalid metadata.
- Active, disabled, reset-required, and MFA-required accounts.

Do not use real customer/employee passwords, production hashes, production peppers, or real KMS keys in CI. If KMS testing is needed, use an isolated sandbox key with approved permissions.

## 5. Positive-Path Testing: Correct Passwords Must Verify

This is the most fundamental test:

~~~text
Given:
  password = synthetic test password
  storedHash = KDF_Hash(password, freshSalt, approvedPolicy)

When:
  result = KDF_Verify(password, storedHash)

Then:
  result == true
~~~

In a real system, include storage and retrieval steps:

~~~text
1. Submit synthetic password to registration service.
2. Service creates encoded hash with fresh salt.
3. Database commits encoded hash and metadata.
4. Test reads back credential via repository.
5. Test calls login service with the original password.
6. Login service verifies successfully.
7. Account is active and does not require MFA, so it receives a session per policy.
~~~

**Key point:** Tests must use the record read back from storage, not the hash variable still sitting in memory from the registration call. This catches serialization, truncation, column mapping, encoding, and transaction bugs.

## 6. Do Not Compare Two Hash Calls

With random salts:

~~~text
encoded_1 = Hash(password, salt_1, policy)
encoded_2 = Hash(password, salt_2, policy)

salt_1 != salt_2
encoded_1 != encoded_2       # Normal behavior

Verify(password, encoded_1) == true
Verify(password, encoded_2) == true
~~~

Do not write the assertion:

~~~text
Hash(password) == storedHash
~~~

because a new `Hash` call normally generates a fresh salt. The correct assertion is:

~~~text
Verify(password, storedHash) == true
~~~

Separate salt tests can check that two hash calls produce distinct salts, but **verification tests must use the exact encoded hash that was created**. Do not fix production salts just to make two outputs identical.

## 7. Testing Wrong Passwords to Prove the Boundary

A test that only shows the right password is accepted is insufficient. Verify that a wrong candidate is rejected:

~~~text
storedHash = Hash("Synthetic-Password-42!", freshSalt, policy)

Verify("Synthetic-Password-42!", storedHash) == true
Verify("Synthetic-Password-43!", storedHash) == false
~~~

Useful variations:

- Off by one character at the start, middle, or end.
- Wrong uppercase/lowercase.
- Missing or extra whitespace.
- Empty string.
- Unicode password with different bytes.
- Passwords near the application/KDF byte limit.

Do not let wrong-password tests mutate the credential. Do not issue sessions, refresh tokens, or MFA-complete states on verification mismatch.

## 8. Testing by KDF Algorithm

The verifier must read each record's format and parameters properly. A system may support multiple algorithms during a migration window.

| Algorithm | Required Metadata | Correct-Password Test |
|---|---|---|
| **Argon2id** | Version, memory cost, time cost, parallelism, salt, digest | PHC encoded hash verified by Argon2 library |
| **bcrypt** | Prefix/version, cost, salt, digest | `checkpw` API verifies correct password per legacy behavior |
| **scrypt** | N, r, p, derived-key length, salt, digest | Re-derive with exact parameters and compare safely |
| **PBKDF2-HMAC** | PRF, iterations, derived-key length, salt, digest | Use exact stored PRF and iterations |

### Argon2id

An illustrative PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Tests verify:

- The string is parsed by a compatible library.
- The correct candidate password verifies.
- Wrong candidates yield mismatch.
- Memory/time/parallelism are read from the encoded record.
- Out-of-bounds costs are rejected before allocating large resources.

### bcrypt

Tests must check prefix/version, cost, and input behavior. Many traditional bcrypt implementations process only **the first 72 bytes**, not 72 characters. Library versions may truncate or reject longer inputs.

Correct-password tests must use inputs within the defined policy length. Separately test inputs longer than 72 bytes and confirm application behavior is compatible across serving nodes/libraries. Do not silently pre-hash to work around the limit without a versioned protocol.

### scrypt and PBKDF2

If an adapter derives output directly using platform libraries, tests must confirm all parameters are read from the record. For byte outputs, use a platform-provided constant-time comparison function such as `hmac.compare_digest` in Python rather than writing byte-by-byte comparisons or early-exit branches.

Do not implement KDF algorithms yourself just for testing. Test the adapter via approved libraries.

## 9. Testing Encoding and Unicode

Password KDFs operate on bytes. Two visually identical strings can have different UTF-8 representations:

~~~text
NFC: U+00E9        -> UTF-8 C3 A9
NFD: U+0065 U+0301 -> UTF-8 65 CC 81
~~~

If registration normalizes to NFC while login uses raw UTF-8, passwords may fail verification. Tests must confirm **the same encoding policy is applied across both flows**.

| Input | Outcome to Verify |
|---|---|
| ASCII | Verifies successfully with correct password |
| Vietnamese NFC | Byte preparation matches policy |
| Vietnamese NFD | Behavior matches chosen policy |
| Emoji/non-BMP | No truncation or encoding corruption |
| Leading/trailing whitespace | Preserved unless policy specifies trimming |
| Multi-byte long passwords | Check byte limits, not just character count |
| Legacy passwords | Verified under stored encoding policy |

Do not automatically lowercase, trim, strip diacritics, or normalize passwords unless it is part of a versioned policy. Do not let frontend and backend choose different normalization rules.

## 10. Testing Stored Metadata Instead of Default Config

A common bug is verifying an old record using the current KDF configuration. For instance, a hash was created with an older Argon2id memory cost, but the verifier ignores record metadata and uses the new default.

Tests should create at least two records:

~~~text
record_old = Argon2id(password, oldParameters, salt_old)
record_new = Argon2id(password, currentParameters, salt_new)

Verify(password, record_old) == true
Verify(password, record_new) == true
~~~

Confirm that the verifier:

- Uses the exact stored algorithm/version.
- Reads each record's exact cost parameters.
- Uses the stored salt and digest.
- Prepares the candidate per the record's encoding policy.
- Does not replace old costs with current defaults during verification.
- Rejects malformed records or costs outside the allowlist before running the KDF.

**New hashes** are created under the active policy; **old hashes** are verified using their own metadata during the permitted compatibility window.

## 11. Testing Cost Bounds and Malformed Records

Database records are data that must be validated. If metadata is altered to specify huge memory costs or iteration counts, a single login request could trigger a DoS.

Negative-path tests:

| Record | Expected Outcome |
|---|---|
| Valid PHC string | Verifies normally |
| Truncated hash | Fails closed safely, no crash |
| Unknown prefix/algorithm | Never falls back to a fast algorithm |
| Empty or malformed salt | Rejected |
| Invalid digest encoding/length | Rejected |
| Memory cost over limit | Rejected before running KDF |
| Iterations over limit | Rejected before running KDF |
| Missing required metadata | Never guesses defaults |
| Legacy record in allowlist | Verified by legacy verifier |

Never return stack traces or algorithm internals to the client. Internal telemetry must record the proper error category for operational investigation.

## 12. Cross-Node and Cross-Version Testing

In multi-instance environments, a user may register on node A and log in on node B. B must be able to verify the record saved by A.

~~~text
Node A:
  record_A = Hash(password, salt_A, approvedPolicy)
  persist(record_A)

Node B:
  loaded_A = readCredentialFromStore(account)
  Verify(password, loaded_A) == true

Node B:
  record_B = Hash(password, salt_B, approvedPolicy)
  persist(record_B)

Node A:
  Verify(password, readCredentialFromStore(account)) == true
~~~

Do not require nodes A and B to generate identical encoded hashes. Tests must confirm they share the same format, encoding policy, and metadata interpretation.

Run contract tests across library versions that may coexist during rolling deployments. If a new node writes a format older nodes cannot read, deploy readers supporting the format before enabling the new writer.

## 13. Integration Testing with the Credential Store

A repository/integration test should check the entire lifecycle:

1. Create a test account.
2. Call the service to create a credential from a synthetic password.
3. Confirm the transaction commits.
4. Close/recreate the repository context or read from a different connection.
5. Load the credential record.
6. Verify the correct password.
7. Verify a wrong password.
8. Confirm metadata was not truncated or re-encoded.
9. Confirm the database contains no plaintext password.

### Persistence Checks

Do not merely assert `password_hash` is non-null. Confirm:

- The encoded hash uses a supported format.
- Algorithm/policy version is right.
- Credential version is right.
- Encoding policy ID is right.
- Salt and digest remain intact across serialize/deserialize.
- No auxiliary columns or audit payloads store raw passwords.

Do not print full encoded hashes in test logs or snapshot reports. Report only pass/fail status and necessary non-sensitive metadata.

## 14. Testing the Login API with the Correct Password

An end-to-end API test can verify:

~~~text
Given an active test account with a stored password hash
When the client submits the correct password over TLS
Then password verification succeeds
And account policy is evaluated
And the expected authentication result is returned
~~~

Results depend on account state:

| Account State | Correct Password | Result |
|---|---|---|
| Active, MFA not required | Match | Full session may be issued |
| Active, MFA required | Match | Issue restricted pre-auth/challenge only |
| Disabled | Match | Deny full authentication |
| Reset required | Match | Route to password reset flow |
| Security hold | Match | Apply deny/review per policy |
| Stale credential version | Match against old record | Require re-verification or deny |

Tests must verify the API does not treat a KDF `true` result as automatic authorization for a session. MFA, account state, and session security epochs must still be enforced.

## 15. Testing After Password Change

How to confirm verification works after changing a password:

~~~text
1. Account initially stores hash(P_old).
2. User verifies P_old and changes to P_new.
3. System hashes P_new with a fresh salt and commits.
4. Login with P_new -> verify true.
5. Login with P_old -> verify false.
~~~

If the database commit fails, the old credential must remain intact. If two password-change requests run concurrently, updates must use transactions/CAS so a newer change is not overwritten.

Tests should not merely call the password-change service and check its return variable. Read the credential back from the store and go through the login service.

## 16. Testing After Rehash

When the user enters the correct password and the record needs upgrading:

1. Verifier checks the password using legacy metadata.
2. Service determines the record needs rehashing.
3. A new encoded hash is generated from the just-verified password using a fresh salt and the active policy.
4. Update via CAS against the observed credential version.
5. Read the record back and verify the password again.

Expected result:

~~~text
Verify(password, oldRecord) == true
Rehash commits with fresh salt
Verify(password, newRecord) == true
Verify(wrongPassword, newRecord) == false
~~~

If a rehash runs concurrently with a password reset, CAS must prevent a hash of the old password from overwriting the new credential. Rehash errors must not be recorded as password mismatches.

## 17. Testing Timing-Safe Behavior in Scope

Functional tests can verify that code calls the library's safe verify/compare API and handles outcomes properly. They **do not prove constant-time execution** by measuring a few runs and comparing durations.

Actual latency is affected by CPU, scheduler, cache, GC, network, and system load. Timing analysis requires statistical methods and an isolated environment.

Functional/code review requirements:

- Use the Argon2/bcrypt library's verify API.
- For self-derived scrypt/PBKDF2, use a platform-provided constant-time compare.
- Never write custom early-exit comparison loops.
- Never log digests or candidate passwords for debugging.
- Do not put rigid elapsed-time assertions in ordinary functional CI.

## 18. Distinguishing Mismatches from Infrastructure Errors

A correct password can fail to verify if a dependency fails. Do not collapse every exception into "wrong password".

| Scenario | Internal Classification | Behavior |
|---|---|---|
| Candidate mismatch | Password mismatch | Deny login |
| Malformed encoded hash | Credential data error | Issue no session, raise appropriate alert |
| Unsupported algorithm | Compatibility/configuration error | Never fall back to weak hash |
| Database unavailable | Infrastructure error | Issue no session, allow retry per policy |
| KMS/pepper unavailable | Key dependency error | Never drop pepper |
| KDF worker capacity exhausted | Capacity error | Reject/retry safely |
| Account disabled | Account policy denial | Issue no full session |
| MFA incomplete | Step-up pending | Issue restricted-scope challenge only |

Public responses can remain generic to prevent account enumeration. Internal telemetry must classify accurately so support does not instruct users to reset passwords during a DB/KMS outage.

## 19. pytest Example with Argon2id

The following example uses `argon2-cffi` and synthetic passwords. Pin the library version in your test environment; the costs below are **illustrative only** and must be benchmarked and separately approved before production use.

~~~python
import pytest
from argon2 import PasswordHasher, Type, exceptions


@pytest.fixture
def hasher():
    return PasswordHasher(
        type=Type.ID,
        time_cost=3,
        memory_cost=65536,  # KiB; illustrative only
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )


def test_correct_password_verifies(hasher):
    password = "Synthetic-Password-42!"
    encoded_hash = hasher.hash(password)

    assert hasher.verify(encoded_hash, password) is True


def test_wrong_password_does_not_verify(hasher):
    encoded_hash = hasher.hash("Synthetic-Password-42!")

    with pytest.raises(exceptions.VerifyMismatchError):
        hasher.verify(encoded_hash, "Wrong-Synthetic-Password")


def test_each_hash_uses_a_fresh_salt(hasher):
    password = "Synthetic-Password-42!"
    first_hash = hasher.hash(password)
    second_hash = hasher.hash(password)

    assert first_hash != second_hash
    assert hasher.verify(first_hash, password)
    assert hasher.verify(second_hash, password)


def test_malformed_encoded_hash_is_rejected(hasher):
    with pytest.raises(exceptions.InvalidHashError):
        hasher.verify("not-a-valid-hash", "Synthetic-Password")
~~~

These tests prove that the Argon2id API creates hashes, verifies right/wrong passwords, generates fresh salts, and rejects malformed formats. They **do not prove** database persistence, login API behavior, MFA, CAS, distributed rate limiting, backup/restore, or appropriate production cost.

## 20. Contract Tests for KDF Adapters

If the application supports multiple algorithms, define a shared contract:

~~~text
Verifier.verify(storedRecord, candidatePassword)
  -> MATCH | MISMATCH | INVALID_RECORD | UNSUPPORTED | DEPENDENCY_ERROR
~~~

For each supported adapter:

1. Create a record from a synthetic password.
2. Confirm algorithm/cost metadata complies with policy.
3. Verifying the same password must yield `MATCH`.
4. Verifying a different password must yield `MISMATCH`.
5. Corrupting each metadata field must return `INVALID_RECORD`.
6. Replacing the algorithm with a non-allowlisted value must return `UNSUPPORTED`.
7. Dependency errors must return `DEPENDENCY_ERROR`, never converted to `MISMATCH`.

Contract tests ensure consistent adapter behavior while still using each library's native KDF API.

## 21. Testing That Passwords Are Neither Stored Nor Leaked During Verification

A correct password passes through many layers: API, middleware, verifier, tracing, and logging. Tests must verify the candidate is never recorded.

You can submit a synthetic marker string as a password, capture logs in the test environment, and confirm the marker never appears in:

- Application logs.
- Error messages/stack context.
- Trace attributes and span names.
- Metrics labels.
- Audit events.
- Database credential tables.

Never put full password hashes, peppers, reset tokens, OTPs, or session tokens into logs. Log only outcomes, error codes, and non-sensitive metadata needed for operations.

## 22. Acceptance Test Suite

| ID | Scenario | Expected Result |
|---|---|---|
| V01 | Verify correct password against Argon2id record | MATCH |
| V02 | Verify wrong password | MISMATCH |
| V03 | Verify hash read back from DB | MATCH |
| V04 | Hash same password twice | Distinct salts; both records verify |
| V05 | Compare hash outputs instead of verify | Test catches improper assertion |
| V06 | Verify valid bcrypt record | MATCH per prefix/cost |
| V07 | Verify valid scrypt record | MATCH per N/r/p/dkLen |
| V08 | Verify valid PBKDF2 record | MATCH per PRF/iterations |
| V09 | Verify legacy record | Uses stored old metadata |
| V10 | Verify malformed hash | INVALID_RECORD, no crash |
| V11 | Unsupported algorithm | UNSUPPORTED, no weak fallback |
| V12 | Cost out of bounds | Rejected before KDF |
| V13 | Malformed salt/digest | Rejected |
| V14 | Unicode NFC | Matches per encoding policy |
| V15 | Unicode NFD | Behavior per stored policy |
| V16 | Emoji/non-BMP | Correct byte handling |
| V17 | Leading/trailing whitespace | Not trimmed outside policy |
| V18 | bcrypt input over 72 bytes | Behavior per library/application policy |
| V19 | Correct password, active account | Proceeds per auth policy |
| V20 | Correct password, disabled account | No full session issued |
| V21 | Correct password, MFA pending | Restricted challenge only |
| V22 | Correct password, reset-required | Routed to reset flow |
| V23 | Correct password after password change | MATCH against new hash |
| V24 | Old password after change | MISMATCH |
| V25 | Correct password after rehash | MATCH against new record |
| V26 | Rehash concurrent with reset | CAS does not overwrite new credential |
| V27 | Node A creates, Node B verifies | MATCH |
| V28 | DB unavailable | DEPENDENCY_ERROR, no session issued |
| V29 | KMS/pepper unavailable | Pepper not bypassed |
| V30 | KDF capacity exhausted | Capacity error, mismatch counter not incremented |
| V31 | Password marker in logs | Absent |
| V32 | Naive timing check | Not used as constant-time proof |
| V33 | Valid legacy cost record | Verified using stored parameters |
| V34 | Record missing required encoding policy | Does not guess or normalize arbitrarily |

These cases serve as a baseline. Add fixtures for each library version, schema, encoding policy, and actual credential type in your system.

## 23. Correct-Password Verification Testing Checklist

- [ ] Tests create credentials using synthetic passwords.
- [ ] Tests read the encoded hash back from the database before verifying.
- [ ] Correct password returns `MATCH`; wrong password returns `MISMATCH`.
- [ ] Two fresh hash outputs are never compared to decide password correctness.
- [ ] Salts are freshly generated; tests never force fixed production salts.
- [ ] Verifier uses the stored algorithm, salt, cost, and encoding policy.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 tests cover all supported algorithms.
- [ ] Legacy record and cross-version/cross-node tests exist.
- [ ] Unicode, whitespace, and byte boundary tests exist.
- [ ] bcrypt inputs longer than 72 bytes have clear implementation-matched behavior.
- [ ] Cost metadata is validated before running the KDF.
- [ ] Malformed/unsupported records never fall back to fast hashes.
- [ ] Disabled/reset-required accounts never receive full sessions even with the right password.
- [ ] Pending MFA receives only a restricted challenge.
- [ ] DB/KMS/KDF capacity failures are never misclassified as wrong password.
- [ ] Rehash runs only after successful verification and never overwrites newer credentials.
- [ ] Plaintext passwords are never saved or sent to logs/traces/metrics.
- [ ] Functional tests do not claim to prove constant-time execution or sufficient cost strength.
- [ ] Performance/security testing runs in appropriate pipelines.
- [ ] Test fixtures and test secrets are completely isolated from production.

## 24. Conclusion

Testing correct password verification must prove that **a candidate password verifies successfully against the stored encoded hash**, using the right algorithm, salt, work factor, and encoding policy. Tests must traverse persistence to catch mapping/schema bugs, and should include both unit tests for KDF adapters and integration/API tests for the login flow.

Critical bugs commonly stem from comparing two salted hash calls, ignoring legacy metadata, inconsistent Unicode handling, reading records incorrectly, confusing infrastructure failures with password mismatches, or issuing sessions before checking MFA/account state. A strong test suite must also confirm wrong passwords are rejected and no secrets leak to logs.

**Conclusion:** Test correct passwords using **the KDF library's verify API against the actual stored record**, not by generating a new hash and comparing strings. Combining synthetic fixtures, persistence tests, cross-node compatibility checks, and failure-path tests verifies that legitimate users can log in without weakening the security guarantees of password hashing.
