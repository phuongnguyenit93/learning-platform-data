# Testing Password Hash Record Formats: Verifying Readability, Verification, and Safe Upgrades

> **Chapter:** Functional Testing
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understanding how to store and verify passwords securely against offline guessing attacks, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, tuning computation cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Design a functional test suite for **password hash record formats** across creation, storage, reading, parsing, verification, and migration. Distinguish Argon2 PHC strings, bcrypt Modular Crypt Format, and library-dependent PBKDF2 formats; inspect metadata, salts, digests, costs, versions, input profiles, and pepper versions; handle malformed/unsupported records fail-closed; and use fixtures, test vectors, property-based/fuzz testing, and integration tests without leaking real passwords.

## 1. Why Must Record Formats Be Tested?

A password hash record is not just a string for comparison. It is a **data package describing how the verifier must verify a candidate password**: algorithm, variant, work parameters, salt, digest, and sometimes external metadata such as input profile or pepper version.

For example, Argon2id is commonly represented as a PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

When the application reads a record, the parser must understand every field; the verifier must execute the right algorithm and cost; and migrations must write new records readable by every still-serving application version. A tiny serialization bug can cause:

- Users entering the right password yet failing to log in after a deployment.
- Two application versions interpreting the same record differently.
- Truncated records or malformed Base64 propagating unhandled exceptions to the API.
- Huge `m/t/p` or scrypt `N/r/p` parameters causing the parser/verifier to allocate abnormal resources.
- The system ignoring the pepper or input profile, producing wrong verification outcomes.
- Unsupported records falling back to weaker algorithms.
- Migrations writing new hashes whose transaction fails or which older app instances cannot read.
- Logs/test reports inadvertently capturing passwords, PHC strings, salts, digests, or peppers.

**Record format testing** verifies the contract between hash generation code, storage, parser, and verifier. It does not replace password-quality checks, brute-force defenses, or full-system security testing.

## 2. Structure of a Password-Hash Record

A record can be stored in two main ways:

1. **Self-describing encoded hash:** scheme and parameters are embedded inside the string, such as Argon2 PHC or bcrypt MCF.
2. **Separate database columns:** scheme, version, salt, digest, cost, and metadata reside in distinct columns.

An illustrative application schema:

~~~text
password_credentials
--------------------
credential_id
user_id
encoded_hash
scheme
algorithm_version
input_profile
pepper_version
policy_version
credential_revision
created_at
updated_at
~~~

Not every system needs separate scheme/version columns if the encoded format is already self-describing; however, out-of-band metadata such as **input_profile, pepper_version, policy_version, and revision** may be essential for the verifier to pick the right pipeline.

### Properties to Verify

| Property | Meaning | What to Test |
| --- | --- | --- |
| **scheme** | Argon2id, bcrypt, scrypt, PBKDF2, or legacy verifier. | Accept only allowlisted schemes. |
| **variant/version** | E.g., Argon2id `v=19`, bcrypt prefix/version. | Parse accurately; unknown versions must not be guessed or auto-fallback. |
| **parameters** | `m/t/p`, cost, `N/r/p`, PRF/iterations/dklen. | Data types, ranges, allowed profiles, and resource bounds. |
| **salt** | Unique random value per hash. | Decodes properly, matches policy length; freshly generated via CSPRNG/library. |
| **digest/hash** | Stored derived output. | Decodes properly, matches profile length, no plaintext comparison. |
| **input_profile** | Password encoding/Unicode/preprocessing rules. | Signup, login, and change/reset use the same version. |
| **pepper_version** | External secret key version if peppered. | Fetches exact key version; missing key fails closed. |
| **policy_version** | Cost/hash policy for the credential. | Distinguishes current, legacy, and needs-upgrade. |
| **credential_revision** | Credential state version. | CAS/migration never overwrites newer resets/changes. |

**Inspecting a record alone cannot prove all security properties.** A salt appearing long enough does not prove it came from a CSPRNG; that requires testing the creation path and trusting the library. Similarly, an encoded string labeled Argon2id does not prove `m/t/p` represent a good policy.

## 3. Argon2id PHC Strings: Structure and Semantics Checks

Argon2 typically uses the PHC string format with fields delimited by dollar signs:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$c2FsdFZhbHVlMTIzNDU2Nw$ZGlnaWVzdFZhbHVlLi4u
~~~

The string above only illustrates structure. Salt and digest are Base64 under PHC conventions; this example is not a password hash fixture for production use.

Components:

| Part | Example | Meaning |
| --- | --- | --- |
| Identifier | `argon2id` | Argon2id variant. |
| Version | `v=19` | Algorithm version represented in PHC. |
| Parameters | `m=65536,t=3,p=1` | Memory cost in KiB, time cost, parallelism. |
| Salt | Base64 string | Unique salt for this hash. |
| Digest | Base64 string | Stored hash output. |

### Structural Checks

- Exact field count per the grammar supported by the library.
- Exact scheme identifier; `argon2i`/`argon2d` must not be confused with `argon2id`.
- Current version or legacy version permitted by policy.
- Parameter names are not missing, duplicated, or misspelled.
- Parameter values are valid integers without overflow or ambiguous representations.
- Salt and digest Base64 decode cleanly without truncation or out-of-grammar characters.
- Salt/digest lengths satisfy the application profile.
- Parser safely handles empty strings, whitespace, nulls, abnormal Unicode, and oversized inputs.
- Malformed PHC returns a controlled error; issues no session and never crashes the process.

### Semantic and Resource-Guard Checks

A PHC string can be syntactically valid yet still disallowed from running. For example, huge `m`, huge `t`, or out-of-budget `p` can cause a DoS.

**Separate two test layers:**

1. **Parser acceptance:** Does the string obey the grammar and parse into metadata?
2. **Policy acceptance:** Does that metadata fall within the allowlist/range permitted to verify on this runtime?

For example, a record with `m=1048576` KiB may parse validly yet must not be executed by the application if policy forbids that memory level. Do not conflate "parses cleanly" with "permitted to verify".

### Example of Syntactically Valid PHC That Must Not Be Automatically Accepted

~~~text
$argon2id$v=19$m=999999999,t=999999,p=999$<salt>$<digest>
~~~

The parser must avoid allocating based on parameters before range checking. Never call the KDF just to see whether the provider rejects it; **pre-KDF guards** protect resources.

## 4. bcrypt Modular Crypt Format: Prefix, Cost, and Input Limits

bcrypt is usually stored in modular crypt string format, for example:

~~~text
$2b$12$<22-char-salt><31-char-checksum>
~~~

This is an illustrative template, not a real checksum. A typical bcrypt record is 60 characters long, though tests must adhere to the exact prefixes and formats supported by the application's library.

Checkpoints:

- Prefix/version such as `2a`, `2b`, or library-supported variants; never assume all prefixes are equivalent.
- Cost parses properly and sits within policy/runtime bounds.
- Salt encoding and checksum alphabet match the grammar.
- Total length/field lengths are never truncated when saved to the database.
- Verify through the library API; never slice the checksum out for custom string comparison.
- Older hashes generated by another implementation need compatibility fixtures before upgrading libraries.

### The 72-Byte Limit

Many traditional bcrypt implementations process at most 72 input bytes; handling of longer inputs depends on implementation and version. Tests must establish **the library's actual contract**:

- How are 71-, 72-, and 73-byte inputs handled?
- Does the library reject overly long inputs, truncate them, or apply another compatibility rule?
- Do versions before and after an upgrade share identical behavior?
- Are Unicode passwords measured in UTF-8 bytes or character counts?
- Does any input preprocessing/version alter bytes before bcrypt runs?

**Never truncate passwords yourself** to make tests pass. Truncation can make two different passwords share a prefix and alter authentication behavior. If a system uses legacy bcrypt with input limits, document the behavior and enforce controlled migration/input profiles.

## 5. PBKDF2 and scrypt: Library-Dependent Storage Formats

There is no single universal serialization string that every PBKDF2 application must use. One library may store:

~~~text
pbkdf2_sha256$<iterations>$<salt>$<digest>
~~~

Another library may use a PHC-style string, its own modular format, or multiple database columns. **Never take one framework's serialization example and treat it as a universal PBKDF2 format.**

For PBKDF2, tests must check:

- PRF/hash function, e.g., HMAC-SHA-256 or HMAC-SHA-512, is explicitly recorded.
- Iterations are a positive integer on the allowlist.
- Salt and derived key length are recorded properly.
- Salt/digest encoding conforms to the library format.
- Format version and scheme name are unambiguous.
- Old/new readers can verify stored fixtures.
- Excessively large or malformed iterations are guarded before execution.

For scrypt, verify:

- `N`, `r`, `p`, and `dkLen` parse accurately.
- `N` satisfies implementation requirements (typically a power of 2 in standard APIs).
- Memory/work factors lie within policy ranges and provider limits.
- Salt/digest lengths are valid.
- `maxmem`/provider limits are not bypassed.
- Malformed records never trigger excessive resource allocation.

### Format Comparison Matrix

| Algorithm | Common Format | Specific Tests |
| --- | --- | --- |
| Argon2id | PHC string | Identifier/version, `m/t/p`, Base64 salt/digest, lengths. |
| bcrypt | Modular Crypt Format | Prefix/version, cost, salt/checksum, input limit. |
| scrypt | PHC or library-specific format | `N/r/p/dkLen`, `maxmem`, salt/digest. |
| PBKDF2 | Framework/library-specific format or separate columns | PRF, iterations, salt, `dkLen`, serialization version. |

**Format tests must be tied to the exact library and version in use.** When upgrading a package, verify fixtures generated by the old version with the new version before deploying.

## 6. Do Not Confuse Password-Hash Records with Decryptable Data

Password hashing is one-way. The verifier accepts a candidate password and checks whether it yields a match against the stored record.

Correct flow:

~~~text
candidate password
      |
versioned input profile
      |
KDF verify(candidate, salt + parameters + stored digest)
      |
match / mismatch / verification error
~~~

There is no step that decrypts a password from a PHC string. Passwords must not be stored symmetrically encrypted for "easy checking", nor can a digest be decrypted.

### Behaviors That Tests Must Reject

- Code attempting to decode a PHC string like ciphertext.
- Comparing a plaintext password against an encoded hash.
- Re-hashing an encoded hash and treating it as a new password.
- Comparing two independently generated encoded hashes for the same password: fresh salts make strings differ.
- Changing the scheme label without recomputing the hash from the original password.
- Stripping or altering the salt in a record while keeping the old digest.
- Editing `m/t/p`, bcrypt cost, scrypt `N/r/p`, or PBKDF2 iterations in the string and treating the credential as upgraded.

**To verify, use the password-hashing library's verify/check API.** If raw digests must be compared at a lower layer, use an appropriate constant-time primitive; ordinary applications should let the KDF library handle verification.

## 7. Test Fixtures: Creating Test Data Without Real Passwords

Fixtures are intentionally crafted test records paired with expected behaviors. Never use employee passwords, customer passwords, production accounts, or breached dumps.

A fixture set should include:

| Fixture | Purpose | Expected |
| --- | --- | --- |
| Argon2id current valid | Happy path | Right password matches, wrong mismatches. |
| Argon2id legacy valid | Compatibility/migration | Verifies right; policy flags rehash if applicable. |
| bcrypt supported prefix | Reader compatibility | Verifies accurately with current library. |
| scrypt supported profile | Reader compatibility | Verifies accurately and memory guard holds. |
| PBKDF2 framework format | Serialization compatibility | Verifies accurately via matching adapter/framework. |
| Wrong password | Negative path | Mismatch, no session. |
| Truncated PHC/MCF | Corruption | Classified parse error, no crash. |
| Invalid Base64 | Parser boundary | Safe rejection. |
| Unsupported scheme/version | Forward compatibility | No automatic fallback. |
| Cost out of range | Resource guard | Rejected before KDF. |
| Missing pepper version/key | Dependency/metadata | Fail closed or recovery per policy. |
| Input profile mismatch | Unicode/encoding | Deterministic outcome per profile, no guessing. |
| Duplicate/conflicting metadata | Schema integrity | Rejected or handled per explicit contract. |

### What Should Fixtures Record?

- Fixture name and purpose.
- Library/version that generated the record.
- Scheme, format version, and policy profile.
- Synthetic test password or setup recipe; **never production passwords**.
- Expected verification result.
- Expected parser/policy classification.
- Expected migration decision.
- Test owner and last-updated timestamp.

Because fixtures contain encoded hashes, they remain somewhat sensitive authentication data. Keep them out of public logs or docs where they could be mistaken for real credentials; use synthetic passwords, test scopes, and appropriate storage.

### How Do Test Vectors Differ from Fixtures?

**Standard test vectors** verify that an implementation conforms to an algorithm/specification. **Application fixtures** verify the product's serializer, database mapping, input profile, pepper lookup, and migration behavior. Both are required: test vectors do not replace integration tests, and homegrown fixtures do not replace standard compliance checks.

## 8. Testing New Record Creation

A hash-creation test must verify both format and data properties:

1. The hash function uses the right target scheme/policy.
2. A fresh salt is generated by the library via a secure random source.
3. The record serializes in a supported format.
4. The parser reads back the newly created record.
5. Verifying the right candidate password yields match.
6. Verifying a different password yields mismatch.
7. Hashing the same password a second time normally yields a different record due to a different salt.
8. Both independent records verify the same password.
9. Out-of-band metadata (input profile, pepper version, policy version) is stored transactionally with the credential.
10. Plaintext passwords are never stored in records, logs, traces, events, or exceptions.

### pytest Example with `PasswordHasher`

~~~python
from argon2 import PasswordHasher, Type


def test_argon2id_record_round_trip():
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=1,
        salt_len=16,
        hash_len=32,
        type=Type.ID,
    )
    password = "correct-horse-test-only"

    encoded = hasher.hash(password)

    assert encoded.startswith("$argon2id$")
    assert hasher.verify(encoded, password) is True
    assert hasher.check_needs_rehash(encoded) is False


def test_same_password_gets_independent_salts():
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=1,
        type=Type.ID,
    )
    password = "fixture-password-only"

    first = hasher.hash(password)
    second = hasher.hash(password)

    assert first != second
    assert hasher.verify(first, password) is True
    assert hasher.verify(second, password) is True
~~~

The example uses illustrative parameters; in a real test suite, lighter policy fixtures can be used for speed, yet **production-like integration tests** must still validate the exact deployed profile. Never lower production costs just to speed up unit tests.

## 9. Testing the Parser: Valid, Invalid, and Edge-Case Syntax

Parsers must treat stored data as **untrusted input**. Although the database is internal, records can be corrupted by migrations, bugs, imports, rollbacks, legacy data, or integrity incidents.

### Positive Test Cases

- A well-formed Argon2id PHC string with valid format/version.
- Valid Base64 salt and digest at policy-permitted boundary lengths.
- Valid parameters matching the current profile.
- Allowlisted legacy profiles with compatible verifiers.
- Supported bcrypt prefixes/versions.
- PBKDF2 format matching the adapter/framework version.
- scrypt records with policy-accepted `N/r/p`.
- Serialize → parse round trip preserving semantics.

### Negative Test Cases

- Empty string, null, or whitespace-only.
- Missing identifier/version/parameter/salt/digest.
- Extra delimiters or duplicate fields.
- Base64 with invalid alphabet or truncation.
- Negative numeric parameters, invalid zero, overflow, or oversized values.
- Spoofed schemes, unsupported variants, or non-allowlisted versions.
- Abnormally long hash strings.
- Encodings containing NUL/control characters or contract-invalid Unicode.
- Empty or wrong-length salt/digest.
- PBKDF2 missing PRF/iterations or adapter failing to recognize format.
- Invalid bcrypt cost or unsupported prefix.
- Out-of-band metadata contradicting the scheme inside the encoded hash.
- Record claiming Argon2id scheme while policy metadata declares bcrypt.
- Missing or non-existent pepper version.

### Distinguishing Parse Errors from Policy Rejections

| Outcome | Example | Handling |
| --- | --- | --- |
| **Malformed** | Missing fields, bad Base64, broken syntax. | Do not run KDF; fail closed; log normalized data error. |
| **Unsupported** | Scheme/version without a reader. | No fallback; alert and controlled recovery/migration. |
| **Out of policy** | Valid syntax but cost exceeds runtime bounds. | Reject before KDF; triage record. |
| **Legacy allowed** | Older scheme/cost still on allowlist. | Verify via exact verifier; rehash on match if applicable. |
| **Current compliant** | Meets target policy. | Verify normally. |
| **Metadata conflict** | Input profile/pepper version mismatch. | Fail closed or handle per explicit version rules; never guess. |

A syntactically valid record with out-of-budget parameters **must never call the KDF just to try it**. Parser and guards must block before allocating resources.

## 10. Testing Out-of-Band Metadata Outside the Encoded Hash

Not all required details fit inside PHC/MCF. Specifically, **Unicode input profiles and pepper versions** are frequently managed at the application layer.

### Input Profiles

Suppose an application has two versions:

~~~text
raw_utf8_v0
utf8_nfc_v1
~~~

A Unicode password can be represented by multiple visually equivalent code-point sequences. If signup uses NFC while legacy login used raw UTF-8, bytes fed into the KDF can differ.

Tests must:

- Create fixtures for each `input_profile`.
- Verify identical strings using the stored profile.
- Never upgrade a legacy record's profile merely by editing metadata.
- Test composed/decomposed Unicode, emoji, and supplementary characters.
- Confirm signup/change/reset all use the current profile.
- Profile migrations require a verified candidate password or reset flow; a one-way hash cannot be converted from an old profile to a new one without the original password.

### Pepper Version

If the system uses a pepper, records must identify the required key version per design. Test:

- Active key version is reachable.
- Legacy records using older allowed key versions still verify.
- Revoked/unreachable keys raise a clear dependency error.
- Never swap the pepper version to current and assume the existing digest stays valid.
- Never omit the pepper or fall back to a default key when the KMS errors out.
- Key caching and failover follow TTL/revocation policies.
- Test fixtures contain no real pepper secrets; mock key providers or use isolated test keys.

### Policy Version

Policy version tracks which configuration produced the record; it need not match the algorithm version or package version. Tests must distinguish:

- **Algorithm version:** e.g., Argon2 `v=19`.
- **KDF policy version:** approved `m/t/p`, cost, salt/digest lengths.
- **Input profile version:** password byte-preparation rules.
- **Pepper version:** key ID/version if applicable.
- **Serializer version:** DB record representation.
- **Library version:** dependency version creating/reading the record.

Never conflate these versions into one overloaded field where you can no longer diagnose why an old hash fails to verify.

## 11. Testing Verify: Match, Mismatch, and Errors Must Be Distinct

A verifier needs explicit outcomes so the application can distinguish:

| Outcome | Condition | Behavior |
| --- | --- | --- |
| **Match** | Candidate password matches a valid record. | May proceed to account/MFA/revision/session checks. |
| **Mismatch** | Valid record, verifier ran, password did not match. | Return generic invalid credentials; increment mismatch signals. |
| **Malformed record** | Parser could not read format. | Fail closed; do not treat as ordinary wrong password. |
| **Unsupported scheme/version** | No permitted verifier exists. | Fail closed, alert, and recover. |
| **Resource guard rejection** | Cost exceeds policy/budget. | Do not run KDF; protect resources. |
| **Pepper/provider error** | Key or backend unavailable. | Never omit pepper; return appropriate service error. |
| **Internal error** | Unexpected adapter/storage failure. | Issue no session; record safe reason code. |

**Never catch all exceptions and return `false`.** If a library/native binding fails, users could get falsely told their password is wrong and locked out, while operations misses the outage.

### Timing-Safe Verification

Application tests should call the library's official verify API. Never compare digests with plain string equality operators when the library provides a verifier. Testing cryptographic constant-time primitives belongs to a lower layer; at the application layer, verify no code path decodes and compares unsafely.

## 12. Testing Storage/Database Round Trips

A record being right in memory is not enough; test how the database writes and reads it back.

### Schema and Mapping Checks

- `encoded_hash` column is wide enough for current and legacy formats; never truncated.
- Collation does not alter or compare strings unexpectedly.
- Binary/text encoding is explicitly defined.
- Nullability/defaults for scheme, revision, and metadata are appropriate.
- Transactions write hash and metadata together; no partial records.
- Unique constraints/foreign keys bind credentials/users properly.
- Backups/restores preserve exact bytes of encoded hashes and metadata.
- ORM serializers/deserializers do not trim whitespace or normalize strings unexpectedly.
- Schema migrations do not alter column types in ways that truncate PHC/MCF.
- Read replicas/backups restore accurate revisions without resurrecting revoked credentials.

### Round-Trip Test

~~~text
1. Create password hash with policy fixture.
2. Write encoded_hash + scheme + input_profile + pepper_version
   + policy_version + credential_revision to test database.
3. Commit transaction.
4. Read record back via real repository.
5. Compare byte/string representation per contract.
6. Parse the retrieved record.
7. Verify right fixture password -> match.
8. Verify different password -> mismatch.
9. Confirm plaintext password does not appear in DB.
10. Roll back a test transaction and confirm no partial record remains.
~~~

**Do not test only with mocked repositories.** Maintain at least one integration test against a real database/driver/ORM in a test environment to catch truncation, collation, encoding, and transaction bugs.

## 13. Testing Migrations and Reader/Writer Compatibility

During rolling deployments, multiple application versions may concurrently read and write credentials.

For example:

- App v1 reads legacy bcrypt and PBKDF2.
- App v2 reads bcrypt, PBKDF2, and Argon2id.
- App v3 writes Argon2id with a new policy and new input profile.

If v3 writes new records while v1 still serves logins, requests routed to v1 may fail to verify.

### Read-New-Before-Write-New

1. Deploy readers supporting old + new formats across all instances/regions.
2. Test fixtures for every scheme/profile against the actual built binaries.
3. Verify standby and rollback versions can read the new format.
4. Enable the new writer via canary rollout.
5. Monitor parse errors, mismatches, provider errors, latency, and login success.
6. Rehash-on-login using the just-verified candidate password, a fresh salt, and CAS by revision.
7. Retire legacy readers only when no valid credentials still depend on them or an approved recovery path exists.

### Testing CAS Under Concurrent Changes

~~~text
Given:
    credential revision = 10, hash = H_legacy

Request A:
    login verifies H_legacy successfully
    computes new H_argon2id

Request B:
    password reset commits revision = 11, hash = H_reset

When:
    Request A attempts CAS on revision = 10

Expect:
    CAS does not overwrite revision 11
    rehash_committed does not increment
    account state is re-read
    no session issued from stale credential snapshot
~~~

**Never rehash an old encoded hash.** Rehashing requires a verified candidate password. On a CAS conflict, never blindly retry overwriting.

## 14. Property-Based Testing and Parser Fuzzing

A password-hash record parser handles potentially corrupted or tampered data. Beyond unit tests on sample strings, use property-based tests and fuzzing.

### Desired Properties

- Parsing a record produced by a valid serializer and re-serializing preserves semantics.
- The parser never crashes on any byte/text string within test limits.
- Malformed/unsupported records never invoke the KDF.
- Out-of-allowlist parameters are rejected before allocation.
- Verification matches occur only for the right candidate password per fixture and input profile.
- Distinct salts do not break independent verification of two records.
- Truncating or mutating characters in a record never silently parses as a different credential.
- No exception/log output contains candidate passwords or full encoded hashes.
- Parse time for malformed records is bounded; no catastrophic backtracking or memory blowup.
- The serializer never drops versions, costs, pepper/input metadata, or revisions.

### Illustrative Hypothesis Example

~~~python
from hypothesis import given, strategies as st


@given(st.text(max_size=4096))
def test_untrusted_record_never_crashes_parser(value):
    try:
        parsed = parse_password_record(value)
    except (MalformedRecord, UnsupportedRecord, PolicyRejected):
        return

    # If the parser accepts it, the record must satisfy schema/allowlist invariants.
    assert parsed.scheme in ALLOWED_SCHEMES
    assert parsed.parameters_are_bounded()
    assert parsed.salt_length_is_valid()
    assert parsed.digest_length_is_valid()


@given(st.binary(max_size=8192))
def test_arbitrary_bytes_do_not_crash_decoder(raw):
    try:
        parse_password_record_bytes(raw)
    except (MalformedRecord, UnsupportedRecord, PolicyRejected):
        pass
~~~

The parse/exception/strategy names above are **hypothetical interfaces**; replace them with your real parser API. Fuzz tests should not run the KDF with arbitrary parameters. Separate the **parser fuzz target** from the **bounded verifier integration target**; even when the parser accepts a record, policy guards must still run before the KDF.

### Controlled Fuzzing

- Run in a process/container with memory, CPU, and time limits.
- Seed a corpus of scrubbed valid/legacy/malformed fixtures.
- Bound input sizes so the harness itself does not become a DoS.
- Catch crashes, hangs, excessive allocations, and parser inconsistencies.
- Never let fuzz targets call production KMS or touch user databases.
- When a crash is found, create a minimal secret-free regression fixture.
- Re-run regression tests across target library versions before rollout.

## 15. Testing Library and Runtime Compatibility

A record can be valid under the library that created it yet incompatible with another reader due to prefix, version, encoding, `maxmem`, or input handling.

### Compatibility Matrix

| Writer | Reader | What Must Be Proven |
| --- | --- | --- |
| Old library version | Current library | Legacy fixtures verify. |
| Current library | Standby/backup runtime | New hashes read and verify. |
| Linux runtime | Windows/other container runtime | Encoding/native provider matches contract. |
| Python adapter | Java/Go adapter if applicable | Serialization and input bytes are compatible. |
| Old schema | New schema after migration | No truncation/lost metadata. |
| Current writer | Rollback reader | Rollback does not lock users out of logging in. |

Not every language needs its own custom parser when sharing standard formats and supported libraries. However, if multiple services verify the same credential, maintain **interoperability tests** with shared fixtures and explicit input-profile rules.

### Unicode and Byte Semantics

- Passwords convert to bytes per the stored input profile.
- UTF-8, NFC/NFKC normalization, and Unicode handling must be policy-defined; never change arbitrarily across versions.
- Test composed/decomposed forms, emoji, non-BMP characters, null bytes, and control characters per contract.
- Never substitute character count for byte limits when a library enforces byte limits.
- Never silently trim, lowercase, or canonicalize passwords.
- Legacy records require their old profile; never mutate metadata to force verification to pass.

## 16. Testing Data Safety and Observability Failures

Record format tests must also verify data does not leak through operational systems.

Never log:

- Candidate passwords or post-normalization passwords.
- Full PHC/MCF strings, salts, or digests.
- Pepper/key material.
- Reset tokens, recovery codes, session cookies, or bearer tokens.
- Entire database rows in exceptions/debug dumps.

Finite reason codes are safe to log:

~~~text
password_record_parse_error{reason="invalid_base64"}
password_record_policy_reject{reason="cost_out_of_range"}
password_verify_total{scheme="argon2id",result="mismatch"}
password_verify_dependency_error{component="pepper_provider"}
~~~

Metric labels must have low cardinality. If a specific credential must be investigated, use an ACL-protected, retention-bounded audit store with controlled correlation IDs; never put user IDs or hashes into Prometheus labels.

### Testing Redaction

- Use a synthetic password with an easily recognizable marker in tests.
- Invoke login/reset/change with that marker.
- Collect test logs, traces, APM spans, and error reports.
- Scan to verify the marker, encoded hashes, and dummy secrets do not appear.
- Confirm exceptions do not print full credential objects.
- Inspect reverse proxy/request-body capture and telemetry agents too, not just the app logger.

## 17. End-to-End Functional Testing Matrix

| Flow | Test | Expected Result |
| --- | --- | --- |
| Signup | Create new password credential | Record matches current policy, fresh salt, parse/verify succeeds. |
| Correct login | Read record and verify candidate | Match, followed by account/MFA/session policy deciding session issuance. |
| Wrong login | Valid record, wrong candidate | Mismatch; record unchanged, no session issued. |
| Password change | Verify old and hash new | Valid new record, revision incremented, session policy applied. |
| Password reset | Valid token and new password | New hash, token consumed, revision/epoch updated atomically. |
| Rehash-on-login | Legacy verifies right | New record created from verified candidate, CAS/commit succeeds. |
| Rehash conflict | Concurrent reset occurs | CAS does not overwrite, does not report migration success. |
| Unsupported scheme | Record lacks allowed verifier | Fail closed, recovery/alert; no weak fallback. |
| Malformed PHC/MCF | Parser cannot read | Controlled error, no crash or record leak. |
| Out-of-range cost | Record parses but cost exceeds policy | Policy rejects before KDF. |
| Pepper unavailable | Key version unreachable | Dependency error, never omit pepper. |
| Input profile mismatch | Wrong profile metadata | Does not guess profile; handles per version/recovery policy. |
| DB round trip | Write/read record via ORM | Bytes/metadata intact, no truncation. |
| Rolling deploy | Old/new readers serve together | Writer enabled only once required readers support format. |
| Backup/restore | Restore record and revision | Does not resurrect revoked passwords/tokens beyond approved RPO. |
| Telemetry | Send test password marker | Marker/PHC/pepper absent from logs/traces/metrics. |

## 18. Practical Scenario: Deploying a New Library Breaks Logins

A system stores Argon2id PHC, legacy bcrypt, and legacy PBKDF2 records. After upgrading the password-hashing library, a group of users report entering the right password yet getting rejected.

### Ordered Investigation

1. Classify errors: mismatch, malformed, unsupported version, provider/KMS error, or DB truncation?
2. Take **test fixtures** for each scheme/profile generated by the old library version and verify with the new version.
3. Check whether encoded hashes remain intact after database round trips.
4. Inspect the Argon2id PHC parser, bcrypt prefix/cost, and PBKDF2 adapter serialization.
5. Check whether input profile/Unicode byte handling changed between versions.
6. Check pepper version/key retrieval—never drop the pepper "just to test".
7. Check whether legacy parameter guards accidentally reject valid hashes.
8. Check whether all instances/standbys share identical reader capabilities.
9. If rolling back, ensure the rollback version can read any newly created hashes; never edit scheme labels or re-hash encoded hashes.
10. Re-enable the writer only after fixture tests and canary verification pass.

### Evidence Needed Before Concluding

- Test vectors/fixtures reproducing the failure.
- Classification of parser vs. verifier vs. input profile vs. dependency.
- Database byte round-trip results.
- Verification results on both old and new versions.
- Proof of no fallback/downgrade.
- Impact assessment on reset/change/rehash and account recovery.
- Reader compatibility test results across the entire fleet.

## 19. Record-Format Test Suite Checklist

1. **Document format contracts** for each scheme and serializer version.
2. **Distinguish Argon2 PHC, bcrypt MCF, scrypt, and library-specific PBKDF2 formats**; never assume a universal serialization.
3. **Test parser and policy guards separately**; parseable does not mean permitted to run.
4. **Allowlist schemes/versions/profiles**; unknowns never auto-fallback.
5. **Bound parameters before the KDF** to prevent DoS records.
6. **Verify salt/digest encoding and lengths**, keeping salt randomness tests on the creation path.
7. **Test bcrypt byte limits** and exact library behavior.
8. **Test PBKDF2 PRF/iterations/dkLen** and adapter formatting.
9. **Test scrypt `N/r/p/dkLen/maxmem`** per provider.
10. **Maintain legacy/current fixtures** produced by the exact library versions that must be supported.
11. **Test database/ORM/backup/restore round trips**, catching truncation/collation/encoding issues.
12. **Test input profile/Unicode/pepper version** without mutating metadata to force verification.
13. **Test match/mismatch/parse/provider/policy errors** as distinct outcomes.
14. **Test signup/login/change/reset/rehash** end-to-end, including CAS conflicts and transaction rollbacks.
15. **Test rolling deploys/rollbacks** following read-new-before-write-new.
16. **Use property-based/fuzz tests** for parsers in sandboxes with CPU/RAM/time limits.
17. **Test against leaking passwords/hashes/peppers/tokens** in logs, traces, metrics, and error reports.
18. **Run regression tests on every library, schema, or policy upgrade**, keeping fixtures free of production credentials.

**Key takeaway:** Record formats are the contract binding algorithms, libraries, databases, and application versions. Good tests verify **parsers, policy guards, salts/digests, input profiles, pepper versions, storage round trips, verification semantics, and migration compatibility**. Argon2id PHC, bcrypt MCF, and PBKDF2 serializations must not be conflated; invalid or unsupported records must fail closed before allocating KDF resources or sessions. Use synthetic fixtures, test vectors, property-based/fuzz tests, and integration tests to ensure deploys and rollbacks never break password verification.

**References:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018), [Password Hashing Competition — PHC String Format](https://github.com/P-H-C/phc-string-format), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python hashlib](https://docs.python.org/3/library/hashlib.html), [Hypothesis Documentation](https://hypothesis.readthedocs.io/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). When implementing, verify exact serialization and exception contracts against the specific library versions actually deployed.
