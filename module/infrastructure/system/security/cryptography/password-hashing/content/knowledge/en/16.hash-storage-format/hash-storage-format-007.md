# Database field length when storing password hashes

## 1. Why is column length a security decision?

In a login system, the `password_hash` field in the database **must not contain the original password**. It contains a *password verifier* — data used by the library to check a user-entered password. With algorithms such as **Argon2id, bcrypt, scrypt, and PBKDF2**, a verifier typically must include the **algorithm, random salt, cost parameters, and derived output**.

Consequently, choosing the storage column type and length **cannot be based solely on** the maximum permitted password length, the hash output bit length, or the currently used algorithm name.

Common mistakes include:

- A `CHAR(60)` column suffices for bcrypt, yet **is too small** when migrating to a PHC-style Argon2id string.
- A `VARCHAR(64)` column designed for hex-encoded SHA-256 fails when the system switches to a secure password KDF.
- A library or driver **truncates the hash string** due to length limits, preventing users from logging in even with the right password.
- A storage format **drops the salt or cost parameters**, forcing the application to guess legacy configurations and risking incorrect verification.
- The database/ORM uses a type, collation, or normalization operation that **alters the verifier string**, which must be preserved verbatim.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this topic connects **secure hash storage**, **algorithm/cost upgrades**, and **login flow protection**. Even a strong password KDF becomes fragile to operate if the schema cannot store its output and metadata intact.

> **Principle:** Store **intact verification data and required parameters**, choose column sizes with room for upgrades, reject data exceeding explicit limits, and verify readback. **Never silently truncate** a password hash string.

## 2. Distinguishing four easily confused lengths

| Concept | Example | Meaning |
| --- | --- | --- |
| **User password length** | 15 Unicode characters, 80 UTF-8 bytes | Secret input prior to hashing; governed by password policy and library limits |
| **Salt length** | 16 bytes = 128 bits | Random salt unique to each hash creation, usually encoded for storage |
| **KDF output length** | 32 bytes = 256 bits | Binary derived output before hex/Base64 representation |
| **DB field length** | 60, 97, 255, 512, or 1024 characters | Capacity to hold the **complete verifier format**, including prefix, cost, salt, and hash when packaged |

Two examples show the difference:

1. Common bcrypt outputs a **60-character ASCII** string, even when the user's password is only 12 characters long.
2. Argon2id may output a **32-byte** raw result, yet its PHC-formatted string includes the algorithm, parameters, salt, and output and can be **about 97 characters** long for an example configuration.

In other words, **32 bytes of output does not mean `VARCHAR(32)` is enough**, and **a 64-character hex SHA-256 digest is no reason to size a password hash column at 64**.

### Bytes, characters, and storage

An ASCII-encoded hash such as `$argon2id$...` typically uses **one byte per character in UTF-8**. However:

- `VARCHAR(n)` in many database engines counts limits in **characters**, while byte limits may be dictated by encoding, data type, or storage engine.
- `CHAR(n)` can introduce **space padding** and specific comparison behavior, making it awkward for variable-length hash strings.
- Unicode passwords can be longer in UTF-8 bytes, yet that is a **pre-KDF input concern**; never use the password byte limit as the verifier column length.
- When storing binary forms, use appropriate types like `BYTEA`/`VARBINARY` and know exactly **where metadata lives**; never replace a PHC string with a raw 32-byte digest and discard the salt/cost.

## 3. How do different formats vary in length?

### 3.1. bcrypt: typically fixed at 60 characters

A bcrypt string in common format has the layout:

~~~text
$2b$12$<22-char encoded salt><31-char encoded hash>
~~~

This is an explanatory template, **not a valid hash**. A real traditional bcrypt string is typically exactly **60 ASCII characters** long. `$2b$` indicates the variant, `12` is the cost parameter, and the rest holds the salt and verification data in bcrypt's custom encoding.

**Implication:** a `CHAR(60)` or `VARCHAR(60)` column may have worked for bcrypt records, yet 60 must not be treated as a permanent standard for the entire lifecycle of the system.

### 3.2. Argon2id: PHC strings have variable length

A **PHC string format** output looks like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

`<...>` markers are only placeholders in the example; real generation produces the corresponding encoded values. The string typically contains:

| Part | Content |
| --- | --- |
| `$argon2id` | Algorithm variant identifier |
| `$v=19` | Algorithm version in the representation |
| `$m=65536,t=3,p=1` | Memory, pass count, and parallelism parameters |
| `$salt-base64` | Salt encoded as unpadded Base64 per the library's format |
| `$hash-base64` | Encoded derived output |

With a **16-byte salt** and a **32-byte raw hash**:

- Unpadded Base64 salt is **22 characters** long.
- Unpadded Base64 hash is **43 characters** long.
- With the exact parameter string `m=65536,t=3,p=1`, the complete string totals **97 ASCII characters**.

The number 97 is a **calculation for one specific configuration**, not a fixed length for Argon2id. If salt/hash lengths change, parameters gain more digits, a library uses a different encoding variant, or metadata is added, the size changes.

A formula to estimate unpadded Base64 length for an `n`-byte sequence is:

\[
L_{\text{b64-no-padding}}(n)=\left\lceil\frac{4n}{3}\right\rceil.
\]

For the Argon2id structure above:

\[
L_{\text{stored}}=L_{\text{prefix-and-parameters}}
+L_{\text{salt-base64}}+L_{\text{hash-base64}}.
\]

In this calculation, **you must count delimiters and parameter fields**, not only the bytes returned by the KDF.

### 3.3. scrypt and PBKDF2: depends on the application's chosen format

There is no basis for assuming **every** scrypt or PBKDF2 library emits the same fixed-length string. For example:

~~~text
scrypt:   algorithm/version + N,r,p + salt + output
PBKDF2:   PRF + iterations + salt + output
~~~

One library may use a modular `$`-delimited string, while another stores JSON or separate binary columns. Hex and Base64 produce different lengths:

| Raw data | Hex | Padded Base64 | Unpadded Base64 |
| --- | ---: | ---: | ---: |
| 16-byte salt | 32 chars | 24 chars | 22 chars |
| 32-byte hash | 64 chars | 44 chars | 43 chars |
| 64-byte hash | 128 chars | 88 chars | 86 chars |

These numbers reflect only **binary data encoding length**, excluding prefixes, parameters, or metadata. Before defining a schema, confirm what **actual format** the target library returns.

## 4. Which column type and length should you choose?

There is no single mandatory length threshold across all algorithms. The right approach is to **list the formats the system supports**, compute the maximum valid length, add headroom for upgrades, and set a verifiable defensive cap.

For applications storing self-describing ASCII strings (bcrypt, Argon2id PHC, versioned scrypt/PBKDF2 formats), practical choices include:

- **`VARCHAR(512)` or `VARCHAR(1024)`**: sets a clear explicit limit when one column holds the entire verifier string. These are **design examples**, not mandatory sizes.
- **`TEXT` with a reasonable length constraint** in databases supporting `TEXT` and `CHECK` constraints: more flexible for future expansion while still blocking abnormally huge strings.
- **Splitting metadata into separate columns** for complex data needs; in that case, the binary hash column can use `BYTEA` or `VARBINARY`, storing salt/algorithm/cost separately. All verification data must be preserved.

| Database engine | Illustrative approach | Things to watch |
| --- | --- | --- |
| **PostgreSQL** | `TEXT` + `CHECK (octet_length(password_hash) <= 1024)` | Ensure non-empty strings, store verbatim; check byte length explicitly when needed |
| **MySQL** | `VARCHAR(512)`/`VARCHAR(1024)` with strict SQL mode enabled | Avoid truncation in non-strict mode; store ASCII hashes intact |
| **SQL Server** | `VARCHAR(512)`/`VARCHAR(1024)` | Avoid fixed `VARCHAR(60)` if algorithm migration is needed; check collation and `DATALENGTH` |
| **SQLite** | `TEXT` + `CHECK` length constraint | SQLite does not enforce `VARCHAR(n)` limits like many DBs; enforce in application/constraints |

**Note:** Not every database supports the same types, syntax, or counting semantics. The table options are **design patterns** to adapt to your DB version and organizational policy. Do not blindly change columns to unbounded `TEXT` without input validation or a plan for handling anomalous data.

### Why not just use `VARCHAR(255)`?

`VARCHAR(255)` may suffice for **many** common bcrypt and Argon2id formats, yet it is no long-term guarantee. A new verifier format, larger salt/hash, extra parameter fields, or different packaging can exceed 255 characters.

Calculate the **maximum across supported algorithms** rather than relying on “today's hash is only ~100 characters”. Conversely, there is no need to allocate megabytes per column if the application accepts verifiers of at most a few hundred bytes. **Bounded headroom** is sensible.

## 5. One storage model: self-describing strings

A convenient option is a single `password_hash` column holding the **exact string returned by the library**, paired with separate columns managing account state.

~~~sql
-- Example for PostgreSQL.
CREATE TABLE user_password_credentials (
    user_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_state TEXT NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT password_hash_size_ok
        CHECK (octet_length(password_hash) BETWEEN 1 AND 1024)
);
~~~

In this example:

- `password_hash` holds the intact Argon2id PHC string, or a bcrypt string while migrating.
- `credential_version` enables conditional updates during concurrent hash upgrades or password changes.
- `password_state` tracks business status; the hash itself should not determine whether a credential is disabled.
- The `octet_length` check sets a **byte** threshold, preventing malformed oversized verifiers from being saved. The 1024 cap is an **example data budget**.

This is only the schema layer. The server must still **identify the algorithm from permitted formats**, validate syntax, and cap costs before running the KDF; a DB length `CHECK` **does not prove** a hash is valid or sufficiently strong.

### Why avoid `CHAR(60)`?

`CHAR(60)` implies **fixed-length** semantics and may pad with spaces. When moving from bcrypt to Argon2id, the column becomes too short. Accidentally storing padded/truncated strings or stripping whitespace “for cleanliness” corrupts data integrity. For variable-length hash strings, use variable-length types and store the exact bytes emitted by the library.

## 6. Another model: separating algorithm, salt, cost, and hash

An application can also use multiple columns:

~~~sql
-- Illustrative PostgreSQL design for a KDF with a custom format.
CREATE TABLE password_verifier_parts (
    user_id BIGINT PRIMARY KEY,
    algorithm_id TEXT NOT NULL,
    format_version SMALLINT NOT NULL,
    salt BYTEA NOT NULL,
    derived_hash BYTEA NOT NULL,
    parameters_json JSONB NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    CONSTRAINT salt_size_ok CHECK (octet_length(salt) BETWEEN 16 AND 64),
    CONSTRAINT hash_size_ok CHECK (
        octet_length(derived_hash) BETWEEN 16 AND 128
    )
);
~~~

**This is an illustrative schema, not a universal standard for all KDFs.** Binary length limits depend on the algorithms and formats your application actually supports.

Advantage of split storage: you can manage algorithms/versions and run certain operational metadata queries without parsing strings. Drawbacks:

- Easy to omit a parameter or accidentally apply current costs instead of the record's stored cost.
- Requires exact mapping between library and schema during format upgrades.
- `parameters_json` must never be passed straight through to request unbounded memory allocations: enforce an **allowlist and cost thresholds**.
- Custom format normalization/serialization increases maintenance burden compared to storing library-supported formats verbatim.

If using a `pepper`, the **secret pepper value must live outside the DB** (e.g., secret manager/HSM); the DB may store a **pepper ID/version** so the application selects the right key. Never store unpeppered intermediate outputs if doing so allows an attacker to test candidate passwords without the key.

## 7. Practical Python illustration: creating, storing, and reading back hashes

This example uses `argon2-cffi` and an **in-memory** SQLite database, writing no files. It demonstrates a vital rule: validate **actual string length**, store verbatim, and call `verify()` on the exact value read back.

~~~python
# Install: python -m pip install argon2-cffi
import sqlite3
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MAX_VERIFIER_BYTES = 1024  # Illustrative policy.
hasher = PasswordHasher()


def validate_storable_hash(encoded_hash: str) -> None:
    # Common PHC/bcrypt formats are ASCII-encoded.
    encoded = encoded_hash.encode("ascii")
    if not (1 <= len(encoded) <= MAX_VERIFIER_BYTES):
        raise ValueError("Verifier does not fit storage bounds")
    if "\x00" in encoded_hash:
        raise ValueError("Verifier contains unexpected NUL character")


connection = sqlite3.connect(":memory:")
connection.execute("""
    CREATE TABLE credentials (
        user_id INTEGER PRIMARY KEY,
        password_hash TEXT NOT NULL,
        CHECK(length(password_hash) BETWEEN 1 AND 1024)
    )
""")

# Password for illustration only; never log secrets in production.
demo_password = "day-la-passphrase-chi-dung-de-minh-hoa"
encoded_hash = hasher.hash(demo_password)
validate_storable_hash(encoded_hash)

connection.execute(
    "INSERT INTO credentials(user_id, password_hash) VALUES (?, ?)",
    (101, encoded_hash),
)
stored_hash = connection.execute(
    "SELECT password_hash FROM credentials WHERE user_id = ?",
    (101,),
).fetchone()[0]

# Verify intact storage/readback, then verify with the library API.
assert stored_hash == encoded_hash
assert len(stored_hash.encode("ascii")) <= MAX_VERIFIER_BYTES
try:
    assert hasher.verify(stored_hash, demo_password)
except (VerificationError, InvalidHashError) as exc:
    raise AssertionError("Hash read from DB failed verification") from exc

print("roundtrip_ok=True")
print("verifier_length_bytes=", len(stored_hash.encode("ascii")))
connection.close()
~~~

**Note on SQLite:** `length(password_hash)` counts text string length; in this example, the validated data is **ASCII**, so character count equals byte count. If the DB or storage format does not guarantee ASCII, use an explicit byte-length check instead of assuming `length` measures bytes.

This is a storage example, not a complete login API. Production deployments require TLS, rate limiting, input size controls, credential status checks, MFA handling, session management, and safe hash updates.

### Never confuse password length with hash length

A Vietnamese password can exceed 72 **UTF-8 bytes** even when under 72 characters; that is a crucial historical limit in many **bcrypt** implementations. It is **completely unrelated** to the fact that bcrypt hash strings stored in the DB are typically 60 **ASCII characters** long. Never use 72 to define the password hash column length, and never use 60 as the user's password length limit.

## 8. Why can truncating or altering a hash break verification?

A password verifier is structured data. A single altered character in the salt, cost, algorithm name, or hash output can make the library report **invalid format** or **wrong password**.

| Storage bug | Example | Common consequence |
| --- | --- | --- |
| **Truncation** | ~97-char Argon2id written into `VARCHAR(60)` | Record rejected or cut off, failing verification |
| **Space padding** | Using `CHAR(n)` with inconsistent driver padding behavior | Read value may differ from the library-returned string |
| **Case folding** | Calling `lower()` on the hash, or comparing in a case-insensitive collation | Corrupts Base64 data and verifier meaning |
| **Stripping delimiters** | Removing `$` or `=` during sanitization | Destroys algorithm/metadata structure |
| **Wrong encoding** | Converting bytes to Unicode with the wrong codec | Stored and read values fail to match |
| **Missing cost/salt** | Saving only 32 raw Argon2id hash bytes | Insufficient metadata for proper verification and upgrades |
| **Format mismatch** | Trying to verify a bcrypt string with Argon2id | Verification failure or unsafe fallback |

In **non-strict** MySQL configurations, some writes may emit only a warning rather than an error for oversized values, silently truncating data. Other engines may error immediately. **Never rely on untested default behavior**: enable strict checks, monitor write errors, and test readback.

### Does collation matter?

Yes, because Base64 and password hash formats can be **case-sensitive**. If an SQL query compares strings under a case-insensitive collation, the result may fail to reflect whether **two byte sequences are truly identical**.

Normally, **never verify passwords using SQL `WHERE password_hash = ...`**. Fetch the record by account ID, then invoke the **library's `verify()` API** on the server. When exact string equality is needed (e.g., readback tests), use byte-level comparison or an appropriate collation; avoid normalizing, trimming, altering case, or reformatting hashes.

**Do not create a unique index on `password_hash`** as if two accounts could never share a verifier. Unique salts make hashes differ even for identical passwords; such an index provides no security benefit and can cause misunderstandings about password policies.

## 9. Strategy for migrating away from a too-short column

Suppose a system previously stored only bcrypt in `VARCHAR(60)` and the team wants to adopt Argon2id. **You cannot simply change the algorithm in code and hope the DB expands automatically.**

### Step 1: Survey metadata and lengths without reading plaintext passwords

Inspect the actual schema, column types, legacy data, and current lengths. Example PostgreSQL summary query:

~~~sql
SELECT
    count(*) AS total_credentials,
    max(octet_length(password_hash)) AS max_stored_bytes,
    min(octet_length(password_hash)) AS min_stored_bytes
FROM user_password_credentials;
~~~

This query outputs only **aggregate statistics**. Never export real password hashes into reports or analytics logs. Also inspect algorithms/versions via trusted application metadata to distinguish bcrypt, Argon2id, or records needing repair.

### Step 2: Widen the schema before writing new hashes

Illustrative PostgreSQL example once column types and the migration plan are reviewed:

~~~sql
ALTER TABLE user_password_credentials
    ALTER COLUMN password_hash TYPE TEXT;

ALTER TABLE user_password_credentials
    ADD CONSTRAINT password_hash_size_ok
    CHECK (octet_length(password_hash) BETWEEN 1 AND 1024);
~~~

This is syntax illustration; on live systems, evaluate **table locks, transactions, backfills, rollbacks, and DB-version-specific migration impact**. If a constraint with the same name exists or records exceed limits, resolve those first. With `CHAR(60)` columns that may have trailing space padding, **never blindly trim all rows**—understand how the column/driver stores and verifies legacy records.

High-load systems may use an **expand-and-contract** pattern: add a new wide column, update the application to read both, write to the new column while gradually backfilling, then drop the old column once complete. The choice depends on uptime requirements and the database engine.

### Step 3: Deploy in compatibility order

1. **Expand the schema**, testing long-verifier writes/reads with the real application and DB driver.
2. Deploy code capable of **verifying both legacy and new formats**, clearly dispatched by scheme.
3. Switch new password creation to Argon2id (or the chosen KDF) with appropriate salt/cost.
4. For legacy records, **verify with the legacy algorithm**; upon success, compute a new hash from the **newly entered password**.
5. Perform **conditional updates** keyed on version to avoid overwriting a concurrent password change.
6. Monitor remaining legacy account counts, verification/DB write errors, and p95/p99 login latency; plan for inactive accounts.
7. Remove legacy code paths and contract the schema only after all data and application versions are ready.

### Step 4: Guard against race-condition updates

~~~sql
-- Conditional update illustration; column names depend on the application.
UPDATE user_password_credentials
SET password_hash = :new_hash,
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND credential_version = :observed_version
  AND password_hash = :observed_hash
  AND password_state = 'ACTIVE';
~~~

The application must check **affected row count**. If 0 rows were updated, the record may have changed or been revoked: never force-overwrite or issue a session based on stale state. Checking `password_hash = :observed_hash` in the DB depends on collation; prefer an **atomic version column**, and whenever comparing hashes in SQL, ensure exact/binary comparison semantics for that DB engine.

**Never take an old hash string and hash it again** to pretend you migrated to a new password hash of the same password. For users with legacy passwords, generate a new verifier only from a **re-supplied valid password** or via a secure reset workflow.

## 10. Relating field length to work factor and schema longevity

A self-describing password hash format stores **per-record cost**. Raising parameters may make new hashes slightly longer due to extra digits or metadata. However, increasing cost **does not mean** hashes suddenly grow to thousands of characters.

| Changing factor | Can it alter length? | How to handle |
| --- | --- | --- |
| bcrypt cost raised from 11 to 12 | Traditional format stays ~**60 ASCII** | Verify with old cost; rehash when appropriate |
| Argon2id raises `m` or `t` | Digit count in parameters can change | Ensure column fits prefixes/metadata |
| Argon2id changes salt/hash output length | **Yes** | Calculate from format and byte lengths, then benchmark/test saving |
| Switching to another PBKDF2/scrypt format | **Yes** | Budget based on the actual library's format |
| Adding `pepper_id`/scheme info | Yes if packed into the verifier | Leave headroom and manage versions |
| Increasing user password length | **Does not directly dictate** verifier length | Handle input policy/KDF limits separately |

A **sustainable design** neither sizes the field around a single hash example nor lets unbounded strings into the verifier. Maintain two independent controls: a **storage budget with headroom** and an **algorithm/cost allowlist during verification** to prevent corrupted or malicious data from exhausting RAM/CPU.

## 11. Testing the schema before release

A test suite should generate real password verifiers using the **exact target library and configuration**, write them to the DB, read them back, assert **exact byte equality**, and call `verify()`. Test cases should cover:

| Test case | Expected outcome |
| --- | --- |
| 60-character bcrypt | Written/read intact; verifies properly |
| Argon2id with 16-byte salt, 32-byte hash, multiple cost sets | Full PHC string preserved; verifies via record metadata |
| Supported versioned scrypt/PBKDF2 formats | Salt and parameters intact; verifier passes after readback |
| Strings at the column size boundary | Values within limit handled per policy; oversized values **explicitly rejected** |
| Migration from `VARCHAR(60)` | No loss of legacy hashes; new column stores longer verifiers |
| Library/driver/ORM serialization and deserialization | No unintended lowercasing, trimming, escaping, or Base64 alteration |
| Case-insensitive DB collation | Application-level verifier handling stays exact; no SQL equality used as password verify |
| Data containing out-of-allowlist algorithm/cost | No unbounded KDF allocation; errors handled and monitored |
| Valid login triggering rehash concurrently with password change | Newer credential not overwritten; no session issued from revoked state |
| Unicode password inputs | Consistent normalization across creation and verification; password bytes not confused with hash column length |
| DB write error from too-short field | Transaction fails cleanly without leaving truncated records in a half-authenticated state |

**Never log real hashes** just to prove readback. In automated tests, use dummy accounts and report lengths, verification status, and schema versions; in production, report aggregate metrics and secret-free error codes.

## 12. Common misconceptions

**“SHA-256 is 256 bits, so `VARCHAR(32)` is enough.”** False. 32 is the binary digest byte count; hex requires 64 characters, and dedicated password verifiers are typically longer because they hold salt and cost. Raw SHA-256 is also unsuitable for password storage.

**“bcrypt returns 60 characters, so every other algorithm does too.”** False. Argon2id PHC, scrypt, and PBKDF2 have different formats and metadata.

**“Argon2id returns 32 bytes, so a 32-byte column suffices.”** False if the column stores the full PHC string. If storing 32 raw bytes, you must store salt, cost, version, and algorithm separately and know how to verify.

**“Choose `CHAR(60)` because it saves space.”** Unsuitable if you plan to change algorithms; fixed-width types can also introduce padding. Choose column types for the verifier's full lifecycle.

**“`VARCHAR(255)` is guaranteed to fit every password hash.”** There is no such guarantee. It fits many common configurations, yet schemas should be sized from actually supported formats and planned expansion.

**“Truncating a longer hash to 60 characters can still verify with bcrypt.”** False. A truncated Argon2id hash does not become a valid bcrypt hash; losing metadata or output breaks verification.

**“To save space, omit the salt from the PHC string since salt is not secret.”** False. Salts are public yet **essential for recomputation and verification**; without the salt originally used, old hashes normally cannot be verified.

**“With a TEXT column, the DB can accept any verifier string.”** False. You must validate format, version, size limits, and cost to prevent bugs and DoS.

**“A 1024-character DB column means users can enter at most 1024-character passwords.”** False. The two limits are independent: password is KDF input; verifier is KDF output plus metadata.

**“Simply altering the schema upgrades legacy hashes automatically.”** False. You must verify using the old algorithm and rehash from a valid password or require a reset.

## 13. Password hash field design checklist

- [ ] Inventory all current and planned algorithms and versions: Argon2id, bcrypt, scrypt, PBKDF2, and legacy.
- [ ] Confirm the exact string or binary format produced by the library; never guess from digest bit width.
- [ ] Calculate total length including prefix, salt, cost, hash, and metadata; distinguish ASCII/UTF-8, hex, and Base64.
- [ ] Pick a variable-length type with sensible **headroom**, such as `VARCHAR(512)`, `VARCHAR(1024)`, or bounded `TEXT`.
- [ ] Prevent the DB, driver, or ORM from truncating/lowercasing/trimming/reformatting hashes.
- [ ] Store full salt, algorithm, version, and parameters; verify with the library's cryptographic API.
- [ ] On DBs with special collations, guarantee exact readback and never use SQL equality as password verification.
- [ ] Allow only in-policy algorithms/costs; bound verification resources, especially for Argon2id/scrypt.
- [ ] Test INSERT/SELECT round-trips and verification across multiple algorithms and configs, including boundary sizes.
- [ ] Expand the schema **before** writing longer verifiers; ensure migration compatibility with legacy hashes.
- [ ] Rehash after successful verification and update conditionally to avoid overwriting password changes.
- [ ] Never write passwords or password hashes to logs; protect DBs and backups under least privilege.
- [ ] Following a hash leak incident, evaluate password/session revocation and resets—do not just widen the column.

## 14. Self-check questions

1. **Why is `VARCHAR(60)` unsuitable for a system adopting Argon2id?** Because bcrypt typically produces 60-character strings, whereas Argon2id PHC strings embed multiple fields and are usually longer.
2. **With a 16-byte salt and 32-byte hash, how long is unpadded Base64?** 22 and 43 characters respectively, excluding metadata.
3. **Why can Argon2id be ~97 characters long despite a 32-byte output?** Because it must also store the algorithm name, version, parameters, encoded salt, and delimiters.
4. **How do `CHAR(60)` and `VARCHAR(1024)` differ in design intent?** The former is a fixed-length column tailored to one specific format; the latter is a variable-length column with headroom for multiple verifiers.
5. **Can the salt be omitted because it is not secret?** No. The salt is required to verify the same password and differentiate records.
6. **When storing a 32-byte raw scrypt hash in `VARBINARY`, what else must be stored?** At minimum the algorithm, version, salt, `N/r/p`, and any required verification metadata.
7. **Why does exact byte checking matter more than case-insensitive SQL collation queries?** Because encoded hash characters are case-sensitive; matching must preserve the real string and rely on the verify API.
8. **When migrating from bcrypt to Argon2id, is widening the DB schema alone enough?** No. You also need legacy verification paths, rehash creation from verified passwords, conditional updates, and login protections.

**Key takeaway:** Database field length must fit the **entire password verifier format**, not the password length or raw digest byte count. bcrypt typically uses 60 characters; Argon2id PHC strings and scrypt/PBKDF2 formats vary in size with parameters and encoding. Choose a schema with reasonable headroom, preserve salt/cost/version intact, test readback, and prepare migrations before upgrading algorithms.
