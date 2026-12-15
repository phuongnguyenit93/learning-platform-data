# Password Hash Format Management

A password hash format specifies how to store the algorithm, version, cost parameters, salt, and hash digest so that the application can verify the password later. A well-managed format helps the system identify which configuration generated a hash, support multiple algorithm generations during a transition period, and upgrade hashes when users log in.

If only a digest string is stored without metadata, the application may not know how to verify it after libraries or policies change. If metadata is stored separately without versioning conventions and data validation, different components may interpret the same record differently. Therefore, the hash format should be treated as part of the long-term data interface between the application, the KDF library, and the credential store.

## 1. What Information Must a Hash Format Contain?

A password hash record typically needs enough information to verify a password without storing the plaintext password:

- **Algorithm identifier:** Argon2id, bcrypt, scrypt, or PBKDF2 along with the specific variant.
- **Algorithm/format version:** indicates how to interpret and verify the data.
- **Cost parameters:** memory cost, time cost, parallelism, work factor, iteration count, and PRF depending on the algorithm.
- **Salt:** a unique random value for the password record.
- **Digest:** the output of the password hashing function.
- **Extended metadata when needed:** pepper version or policy identifier, if designed and stored securely.

A self-describing format typically packages the algorithm, parameters, salt, and digest within a single string. At login, the library reads that metadata to verify. This approach allows each record to retain the configuration active at the time it was created, even when the application's default configuration has changed.

Illustrative example of an Argon2id PHC string structure:

```text
$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<digest-base64>
```

In this example, `argon2id` is the algorithm identifier, `v=19` is the encoded Argon2 version, `m` is the memory cost in KiB, `t` is the number of iterations, and `p` is parallelism. The last two fields contain the encoded salt and digest, respectively. The parameter values here only illustrate the syntax; actual configurations must be benchmarked and approved based on the system's hardware, load, and policy.

A self-describing format does not by itself make a hash secure. It only describes how to verify it. Security still depends on the algorithm, parameters, salt generation, pepper management if applicable, and protection of the data store.

## 2. Common Formats

Each algorithm has different storage conventions and compatibility characteristics. You should not assume every library uses the same format string for the same algorithm.

| Algorithm | Common storage representation | Key metadata |
|---|---|---|
| Argon2id | PHC string, usually starting with `$argon2id$` | Argon2 version, memory cost, time cost, parallelism, salt, and digest |
| bcrypt | Modular Crypt Format, usually starting with `$2b$` or another compatible prefix | Prefix/version, cost factor, salt, and digest encoded in the string |
| scrypt | PHC string or library-defined format | `N`, `r`, `p`, salt, and digest; some formats represent `N` as log2 |
| PBKDF2 | Library- or application-dependent format | PRF/hash function, iteration count, salt, digest length, and wrapper version if any |

Argon2id has a widely used PHC format in which parameters and salt are stored alongside the digest. bcrypt uses the Modular Crypt Format structure; the cost factor is encoded in the string and needs to be interpreted correctly by a supporting library. scrypt and PBKDF2 have multiple representations across libraries, so the system needs to lock in a standard internal format or use a format explicitly supported by the library.

For PBKDF2, recording only "PBKDF2" is insufficient. You need to know the PRF used, such as HMAC-SHA-256, the iteration count, output length, and how the salt/digest are encoded. Similarly, for scrypt you need to store `N`, `r`, `p`, and the associated memory limit. If any of these parameters are missing, the application may be unable to reproduce the original verification.

Do not manually construct a string resembling PHC or Modular Crypt Format and assume it is compatible. Use the encode/verify API of the chosen library, record the library version, and test that generated strings can still be read after dependency upgrades.

## 3. Choosing How to Store in the Database

There are two common approaches. Choose one as the primary source of truth and avoid storing the same information in multiple places without synchronization rules.

### Storing a self-describing string in a single field

Simple schema example:

```sql
CREATE TABLE user_credentials (
    user_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

`password_hash` holds the entire self-describing string generated by the library. This reduces the risk of the application forgetting to store a parameter and is usually convenient when using the library's verify/needs-rehash APIs. Use `TEXT` or a limit with sufficient capacity for all currently supported formats and planned transitions; avoid fixed-length columns that are too short and truncate the string.

### Storing metadata in separate fields

Some systems need to query or aggregate statistics by algorithm and version. A separate structured layout can be stored:

```sql
CREATE TABLE user_credentials (
    user_id BIGINT PRIMARY KEY,
    hash_format_version SMALLINT NOT NULL,
    algorithm_id VARCHAR(32) NOT NULL,
    algorithm_version VARCHAR(16),
    parameters JSON NOT NULL,
    salt VARBINARY(64) NOT NULL,
    digest VARBINARY(128) NOT NULL,
    pepper_key_version VARCHAR(64),
    updated_at TIMESTAMP NOT NULL
);
```

The schema above only illustrates the components. Data types and lengths must follow the limits of the library, encoding format, and database platform. If storing metadata separately, there must be a single parser/serializer, an explicit schema version, and consistency checks across `algorithm_id`, parameters, salt, and digest.

Do not store both a full PHC string and a separate set of metadata that could conflict without defining which field is the source of truth. If separate metadata is needed for querying, explicitly define it as a derived copy generated from the canonical string, with reconciliation checks and updates within the same transaction.

### Avoiding truncation and data corruption

Encoded hashes often contain `$` characters, digits, letters, and characters from specific encoding alphabets. Check column types, encoding, ORM, API serialization, and migrations to ensure strings are stored intact. Do not use case-insensitive collations if they could alter comparisons or format identifier lookups. Do not apply trim, URL decode, or multiple escaping passes to hash strings.

## 4. Reading and Verifying Formats Safely

At login, the application retrieves the hash record and passes it to the appropriate parser/verify API. Do not write a custom algorithm parser using ad-hoc string splitting when the library already provides an official parser.

High-level processing flow:

```text
Receive user password
        |
        v
Retrieve password hash record
        |
        v
Check supported format and version
        |
        +---- Invalid / unsupported ----> Reject safely, log error code
        |
        v
Check parameters against policy bounds
        |
        v
Call corresponding library verify API
        |
        +---- Mismatch ----> Return generic login error
        |
        v
Login succeeded -> Check needs_rehash
        |
        +---- Upgrade needed ----> Generate new hash and update with concurrency control
```

### Algorithm and version allowlist

Accept only the algorithms, versions, and formats that the application actively supports. Do not dynamically load plugins or invoke arbitrary modules based on `algorithm_id` read from the database. A record with an unfamiliar prefix or unsupported version must go to a controlled error path rather than trying arbitrary parsers sequentially.

### Bounding parameters before running the KDF

Metadata in the data store must be treated as input that could be malformed or tampered with. A modified record could request an enormous memory cost, an excessive iteration count, or parallelism beyond the server's capacity. Before running the KDF, validate parameters against the allowlist and approved operational bounds. Do not rely solely on whether the string parses syntactically.

If parameters exceed bounds, log a security event and reject processing that record, routing it through the account recovery workflow. Do not silently lower parameters during verification because that changes the meaning of the hash. Likewise, do not reduce cost just to avoid timeouts when encountering anomalous data.

### Handling malformed formats and non-existent accounts

Corrupted formats, missing metadata, or unsupported algorithms must be handled safely. User-facing messages should avoid revealing whether an account exists; internal logs can record standardized error codes, service version, and correlation ID. Do not log passwords, full hash strings, salts, peppers, or tokens.

If timing differences between existing and non-existent accounts need to be reduced, apply a dummy verification strategy or timing-equalization mechanism suited to the authentication design. Do not attempt to run a KDF with parameters supplied by a malformed record merely to create a similar delay.

## 5. Distinguishing Format Version from Algorithm Version

These two concepts are related but distinct:

- **Format version:** defines the data structure, field names, and how parameters, salt, and digest are encoded. For example, an application might have its own envelope version to evolve metadata schemas.
- **Algorithm version:** defines how the KDF generates or verifies the hash. For example, Argon2 has its own version field inside the PHC string.

A change in field names or data packaging does not necessarily mean the algorithm changed. Conversely, an algorithm version change may require a compatible verification library even if the outer envelope structure remains unchanged.

If an internal format has a version, clearly define parsing rules, backward compatibility, and release procedures. Example:

```json
{
  "format_version": 1,
  "algorithm": "argon2id",
  "encoded_hash": "$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<digest-base64>"
}
```

This is an example of an envelope structure, not a mandatory standard format. If `encoded_hash` is already fully self-describing, an envelope is only necessary when the application has metadata outside the hash string or needs separate schema versioning. Avoid duplicating algorithm information across multiple fields without consistency checks.

## 6. Managing Multiple Hash Generations During Transition

In practice, a database may contain multiple formats simultaneously. For example, new passwords use Argon2id, an older group of accounts still uses bcrypt, and a very old group uses PBKDF2 with low parameters. The application must know how to verify each group during the transition period.

Typical upgrade workflow:

1. Identify the format and policy of each existing hash group using trusted metadata or canonical prefixes.
2. Maintain compatible verification for older formats still permitted during the transition period.
3. When a user logs in successfully, check `needs_rehash` against the current algorithm and parameters.
4. If an upgrade is needed, generate a new hash from the plaintext password just provided using the current library and configuration.
5. Update the record in a way that prevents overwriting concurrent changes; optimistic locking or comparing the old hash value can be used.
6. Emit aggregate metrics on record counts by format/policy without putting hashes or personal identifiers in labels.
7. When the compatibility window ends, handle remaining accounts through an approved password reset or recovery workflow.

An old password hash cannot be directly converted into a new hash without the original password. Hash functions are designed to be one-way; hashing the old hash string again creates a different scheme and would force users to enter the old hash as their password to log in. The correct approach is to verify the password entered by the user, then generate the new hash from that same password.

### Safe updates under concurrent logins

A user may log in on two devices or change their password while another request is upgrading the hash. Avoid letting a stale rehash operation overwrite a newer password. A common approach is a conditional update:

```sql
UPDATE user_credentials
SET password_hash = :new_hash,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

If the number of updated rows is 0, the record changed after it was read; do not overwrite it. Re-read the state and proceed according to current authentication logic. In production implementations, avoid including actual hash values in query logs or traces; use bound parameters and control driver/ORM logging.

## 7. Migrating from Legacy Formats

Before retiring an old format, create a controllable and recoverable migration plan:

- **Inventory:** identify prefixes, algorithms, parameters, library versions, and record counts for each format.
- **Assessment:** determine which formats remain safe to verify and which must be disabled or require a forced password reset.
- **Compatibility deployment:** add parsers/verifiers for old formats to the allowlist for a bounded period.
- **Upgrade on login:** rehash to the current format after successful verification.
- **Monitoring:** use metrics by algorithm and policy version to observe the decline of legacy hashes.
- **Closing the transition:** end support for the old format once remaining records have been handled per policy; keep a recovery workflow for inactive accounts.
- **Legacy code removal:** remove unneeded parsers, dependencies, and code branches after confirming no valid records depend on them.

If an old format lacks a per-record salt, uses a fast hash, or has serious design flaws, do not extend verification just to wait for users to log in. Evaluate forcing a password reset for the affected cohort. When a hash cannot be reliably identified, do not guess the algorithm from string length or try multiple interpretations; use an approved recovery workflow.

## 8. Format and Compatibility Testing

The storage format must be tested across its entire lifecycle: creation, storage, reading, verification, upgrading, backup, and restore.

| Scenario | Expected result |
|---|---|
| Create new hash | String/record contains full algorithm, version, parameters, salt, and digest |
| Create two hashes for the same password | Different salts produce different records; both verify correctly |
| Verify correct password | Library verifies successfully using stored metadata |
| Verify incorrect password | Verification fails without leaking internal information |
| Read supported old hash | Parser/verifier remains compatible during migration window |
| Hash with unsupported prefix or version | Safely rejected and generates an appropriate investigation event |
| Truncated or malformed encoding hash | Format error detected without silently altering data |
| Parameters exceed policy bounds | KDF is not executed with cost exceeding allowed limits |
| `needs_rehash` returns true | After successful verification, new hash is generated and conditionally updated |
| Two requests upgrade the same hash concurrently | Does not overwrite a new password change or newer record |
| Backup/restore | Strings and metadata remain intact and verifiable by supported app versions |
| Library upgrade | Previously created hashes still verify correctly or have a clear transition path |

Maintain synthetic test vectors for each supported format. Test vectors must use synthetic passwords, salts, and digests dedicated to testing, never copying production user records. When upgrading libraries, re-run the test suite to detect changes in parser, encoding, or compatibility behavior.

## 9. Format Monitoring and Governance

Tracking format distribution shows whether migration is progressing and detects anomalous records. Useful metrics include:

| Metric | Meaning |
|---|---|
| `password_hash_records` | Number of records by algorithm and policy version |
| `password_hash_parse_failures_total` | Number of parse errors by normalized error category |
| `password_hash_verify_operations_total` | Number of verify operations by algorithm and outcome |
| `password_hash_rehash_operations_total` | Number of successful or failed hash upgrades |
| `password_hash_legacy_records` | Number of records still on legacy formats |
| `password_hash_unsupported_format_total` | Number of records with unsupported formats or versions |

Do not use user ID, email, hash, salt, or token as metric labels. When a specific record needs investigation, use an event/correlation ID in access-controlled logs. Alert when parse failures spike, formats outside the allowlist appear, or the legacy hash ratio stops declining as planned.

Every format change needs an owner, version, rationale, backward compatibility assessment, rollout plan, testing, rollback plan, and end-of-support date for old formats. Adding a new format does not mean automatically enabling it for all accounts; it requires benchmarking and staged rollout.

## 10. Common Mistakes

- **Storing only the digest:** missing algorithm, salt, or parameters makes reliable future verification impossible.
- **Inventing an unversioned format:** schema changes prevent newer application versions from reading old records.
- **Assuming all libraries use the same format:** PBKDF2 or scrypt strings can differ across libraries.
- **Truncating strings due to short database columns:** makes hashes unparseable or unverifiable.
- **Allowing any algorithm ID from data:** opens paths to invoke uncontrolled parsers or plugins.
- **Trusting parameters in the database to always be valid:** tampered values can cause the KDF to consume excessive resources.
- **Re-hashing the old hash instead of the password:** does not produce an equivalent hash and prevents users from logging in with their original password.
- **Removing legacy support too early:** accounts that have not logged in to upgrade lose verification capability.
- **Keeping legacy formats indefinitely:** increases code surface area and prolongs support for weak algorithms.
- **Storing secrets in metadata:** peppers or secret keys may be exposed alongside database backups.

## 11. Format Management Checklist

Before releasing or modifying a password hash format, confirm:

- The format stores complete algorithm, version, parameters, salt, and digest.
- Format version is distinguished from algorithm version.
- Parser/verifier uses supported library APIs and accepts only an allowlist.
- Parameters are validated within policy bounds before running the KDF.
- The database does not truncate or alter strings/metadata.
- No plaintext passwords, peppers, tokens, or secrets appear in records or logs outside designated locations.
- `needs_rehash` and an upgrade flow using the freshly verified password are in place.
- Rehash updates do not overwrite concurrent password changes.
- Legacy formats have a support deadline, migration tracking, and recovery workflow.
- Test vectors, backup/restore, and library compatibility have been tested.
- The change has approval, a rollout plan, rollback plan, and an owner.

Good format management enables the system to continue verifying hashes created across multiple phases while still upgrading to current policy. When metadata is explicit, parsers are bounded, and migration is controlled, changing algorithms or libraries does not break logins or force the system to retain old formats longer than necessary.
