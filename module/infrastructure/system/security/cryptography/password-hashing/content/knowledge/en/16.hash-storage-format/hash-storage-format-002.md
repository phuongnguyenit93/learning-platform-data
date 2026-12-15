# Algorithm identifier

A database can hold millions of password hashes created at different points in time. Some accounts still use bcrypt, newer accounts use Argon2id, or the system previously used PBKDF2-HMAC-SHA-256. When a user logs in, **how does the system know which algorithm to use to check the password**? The answer is the **algorithm identifier**: the marker identifying the algorithm attached to a password verification record (*password verifier*).

An **algorithm identifier** is not a password, salt, hash, or secret key. It is **metadata** indicating how to interpret and process the remaining components of the verifier. Without storing or interpreting this information correctly, the application may fail to verify legacy hashes, be unable to upgrade safely, or mistakenly accept a weak out-of-policy algorithm.

This lesson belongs to the **Hash Storage Format** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module scope covers storing and verifying passwords against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, tuning costs, upgrading hashes, and protecting the login flow. In this lesson, the focus is on **the algorithm name/identifier inside a record**, how to parse it, its security constraints, and how to migrate between algorithms.

## 1. What problem does the algorithm identifier solve?

Suppose a user enters the password `correct-horse-example`. To verify it, the server needs to know the computation used when the old hash was created:

```text
password_input + algorithm + version + salt + cost
                             │
                             ▼
                     recompute output
                             │
                   compare with stored hash
```

If only a `hash_value` byte sequence remains without the accompanying algorithm, version, and parameters, the system cannot tell which API to call or how to use the data. For instance, PBKDF2-HMAC-SHA-256 with 500,000 iterations, bcrypt cost 12, and Argon2id with `m,t,p` cannot be verified using the same default hash function.

The **algorithm identifier** is part of the storage contract: it allows the application to route a record to the **appropriate approved verifier**. For long-lived systems, it is also a prerequisite for multiple generations of password verifiers to coexist during a transition period.

### Metadata that must accompany the algorithm identifier

| Field | Illustrative example | Meaning |
| --- | --- | --- |
| **Algorithm identifier** | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` | Selects the algorithm family and verification mechanism |
| **Algorithm/format version** | `v=19` in Argon2id; `2b` in bcrypt | Indicates how to interpret or compatible variant |
| **Cost parameters** | `m=65536,t=3,p=1`; bcrypt `12`; PBKDF2 `iterations` | Supplies the amount of work used to create the hash |
| **Salt** | Per-record random value | Keeps verifiers independent and hinders precomputed hash tables |
| **Hash / derived output** | Encoded output bytes for storage | Serves as the password verification value |
| **Format/schema version** (if using a custom schema) | `format_version=1` | Indicates how to read the application-defined data structure |

**Do not conflate concepts:** algorithm name, algorithm version, format version, and cost parameters are distinct pieces of information. Increasing Argon2id's `t` does not mean changing the algorithm; switching from `argon2i` to `argon2id` changes the algorithm/variant; changing packaging from JSON v1 to JSON v2 changes the **schema**, not necessarily the cryptographic function.

## 2. Where does the algorithm identifier usually live?

There are two common storage styles:

1. **Self-describing verifier string:** a single column holding a library-generated format that embeds the algorithm identifier, parameters, salt, and hash.
2. **Structured fields:** an `algorithm` or `algorithm_id` field alongside `version`, `parameters`, `salt`, and `hash` fields in the same record.

```mermaid
flowchart TB
    A[Password verifier in DB] --> B{Storage format?}
    B -->|Self-describing string| C[Read prefix / identifier per library format]
    B -->|Structured record| D[Read algorithm_id and schema_version]
    C --> E[Check allowlist and parameters]
    D --> E
    E --> F[Corresponding verifier]
    F --> G[Match/mismatch, then evaluate rehash]
```

Typically, **using the raw verifier string returned by the password hashing library** reduces mistakes involving mismatched salts, costs, and algorithms. If the system must store across multiple columns, update the entire tuple within a single transaction and maintain clear data encoding rules.

### No need to keep the algorithm identifier secret

The algorithm identifier, salt, and cost are generally **not secrets**. A secure design must assume an attacker obtains all three alongside the password hash and still has to pay the corresponding guessing cost. However, **the entire verifier remains sensitive data**: do not automatically expose it in APIs, logs, reports, or analytics merely because its metadata is public.

## 3. Reading the identifier in an Argon2id PHC string

A common format for Argon2id is the PHC string (*Password Hashing Competition string format*):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
  │        │    │                 │                │
  │        │    │                 │                └─ Encoded hash for storage
  │        │    │                 └─ Encoded salt for storage
  │        │    └─ Memory/time/parallelism parameters
  │        └─ Argon2 algorithm version
  └─ Algorithm identifier
```

The `<...>` parts are **documentation placeholders**, not a valid verifier. Actual libraries generate salts and format hashes according to the exact specification they support.

In this example:

- `argon2id` is the **algorithm identifier**, denoting the Argon2id variant.
- `v=19` is the **Argon2 version**, not the cost and not an application version.
- `m=65536` typically denotes 65,536 KiB of memory, or about **64 MiB**.
- `t=3` and `p=1` are Argon2id's work parameters.
- The last two parts are the encoded salt and hash output for storage; they are **not a decryptable password**.

**Important:** `argon2id`, `argon2i`, and `argon2d` are not interchangeable arbitrary labels. They denote different variants. If a system approves only Argon2id for password storage, it must not automatically accept Argon2i or Argon2d simply because they share a similar prefix.

Do not manually edit the `$argon2i$` prefix to `$argon2id$` and expect the library to verify the old hash. Changing the identifier does not recompute the hash. To migrate, you must **verify using the permitted legacy algorithm**, then **create a new verifier with the current algorithm** from the successfully verified password.

## 4. Reading the identifier in bcrypt format

Bcrypt verifiers commonly use a *modular crypt format* variant. Shape example:

```text
$2b$12$<22-char-salt><31-char-hash>
 │  │   └─────────────────────────
 │  └─ cost = 12
 └─ bcrypt variant prefix: 2b
```

A real bcrypt string is typically **60 ASCII characters** long with a layout defined by the library. The `<...>` section here is not a real string and cannot be passed directly to a verify function.

Avoid confusion:

- `2b` is a **bcrypt variant/format marker**; it does not mean “hash twice”.
- `12` is the **cost factor**, where core work scales roughly with `2^cost`.
- The salt and hash sit in the remainder using bcrypt's own encoding.

Historical prefixes such as `$2a$` or `$2y$` may also appear in legacy data, but support and compatibility semantics depend on the library and how the data was originally created. **Do not use string replacement** to change `2a` or `2y` into `2b`. Support only variants tested for compatibility with an explicit migration policy.

Another detail to account for during migration is that bcrypt typically has a **72-byte password input limit** (not 72 Unicode characters); handling of longer inputs differs across libraries and versions. The algorithm identifier alone does not capture the full policy for UTF-8 conversion, Unicode normalization, or input truncation/rejection behavior: those rules must also be managed.

## 5. PBKDF2 and scrypt: do not assume one shared string across all libraries

For **PBKDF2** and **scrypt**, be especially careful not to confuse the *KDF name* with the *verifier format*. Not every library emits a self-describing string like Argon2id PHC or bcrypt.

| Algorithm family | Suggested identifier | Parameters to retain | Things to check |
| --- | --- | --- | --- |
| **PBKDF2-HMAC-SHA-256** | `pbkdf2-hmac-sha256` or `algorithm=pbkdf2` with `prf=hmac-sha256` | Iterations, salt, output length, hash, format | Are the PRF and input encoding rules fully specified? |
| **PBKDF2-HMAC-SHA-512** | `pbkdf2-hmac-sha512` or an equivalent algorithm/PRF pair | Iterations, salt, output length, hash, format | Do not confuse with the HMAC-SHA-256 variant |
| **scrypt** | `scrypt` | `N`, `r`, `p`, salt, output length, hash, format | Does the library emit a self-describing verifier or only raw key bytes? |
| **Argon2id** | `argon2id` in PHC | `v`, `m`, `t`, `p`, salt, and hash | Does the library understand and validate the version? |
| **bcrypt** | E.g. `2b` in modular crypt | Variant, cost, salt, and hash | Does the library properly support historical variants? |

**PBKDF2-HMAC-SHA-256 and PBKDF2-HMAC-SHA-512 are not two ways of writing the same computation.** If a record stores only `pbkdf2` without specifying the PRF, the system may lack the metadata needed to verify correctly after a library default changes.

Similarly, Python's `hashlib.scrypt` API returns only **derived key bytes** and does not automatically package all metadata into a universal standard password verifier. If you choose that low-level API, the application must design and test its own storage format or prefer a high-level library that supports verifiers.

### Example of a structured schema

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2-hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

This is an **illustrative JSON model**, not a universal PBKDF2 standard and not a real verifier. `400000` is an example number, **not a production recommendation**. You must define byte encoding, salt/hash representation (such as Base64 with fixed rules), size limits, data types, and schema validation before deployment.

In a schema that separates `algorithm` and `prf`, the following example expresses the same idea:

```json
{
  "format_version": 1,
  "algorithm": "pbkdf2",
  "prf": "hmac-sha256",
  "iterations": 400000,
  "dklen": 32,
  "salt": "<encoded-salt>",
  "hash": "<encoded-hash>"
}
```

Both styles are interpretable as long as the **format contract** is clear and consistent. Conversely, storing only `algorithm=pbkdf2` and implicitly relying on “today's default PRF” makes library upgrades or system migrations hazardous.

## 6. How does the identifier differ from version, cost, salt, and password?

To avoid mistakes during verification and migration, distinguish four types of versions/parameters:

| Information type | Example | Can it be changed alone in an existing record? |
| --- | --- | --- |
| **Algorithm identifier** | `argon2id` replacing `bcrypt` | **No**: must compute a new hash with the new algorithm |
| **Algorithm version / variant** | Argon2 `v=19`, bcrypt `2b` | **No**: changing metadata can invalidate the old value |
| **Work factor / cost** | Argon2id `m,t,p`, bcrypt `cost`, PBKDF2 `iterations` | **No**: must rehash from a valid password |
| **Format/schema version** | `format_version=1` to `2` | Only convertible via vetted representation rules; must not alter hash meaning |
| **Salt / hash bytes** | Random salt and output | Cannot replace the salt alone; must recompute the corresponding hash |

A verifier is not a bag of fields that can be edited arbitrarily. It describes **a specific historical computation**. Those parameters must be restored accurately every time a password is verified.

Invalid example:

```text
Before upgrade:
$argon2id$v=19$m=32768,t=2,p=1$<salt-old>$<hash-old>

Wrong: only editing metadata to m=65536,t=3,p=1
$argon2id$v=19$m=65536,t=3,p=1$<salt-old>$<hash-old>
```

Editing metadata without recomputing the hash can prevent users who enter the right password from logging in. The right approach is to **verify with the old data**, then generate a new verifier using the newly verified password.

## 7. The algorithm identifier is data that must be validated before use

Although the algorithm identifier is not secret, the parser must treat verifier strings stored in the DB or received from external sources as **untrusted by default**. An attacker who modified a record, a sync bug, or an unchecked import can introduce anomalous values.

A safe design requires two layers:

1. **Allow only approved algorithms/variants** (*allowlist*), rather than automatically accepting every identifier a library happens to support.
2. **Validate resource bounds and format before executing** the KDF, especially for parameters that could demand huge amounts of CPU/RAM.

Policy table example:

| Case | Safe behavior |
| --- | --- |
| Valid identifier, current algorithm | Verify with the proper API and evaluate rehash if needed |
| Valid identifier, **legacy algorithm still allowed for reading** | Verify to support migration, then rehash per new policy |
| Unknown identifier or malformed structure | Fail closed, do not guess the algorithm |
| Identifier pointing to single-round SHA-256 outside policy | Do not accept as a new verifier; handle only via a controlled legacy migration workflow if genuinely present |
| Cost/`m,t,p`/iterations exceed limits | Do not run a hash operation capable of exhausting resources; handle errors/recovery per policy |
| Client requests “verify using `algorithm=none`” | Never trust client-chosen algorithms; decide from the server record and allowlist |

**Algorithm confusion/downgrade bug:** if an application automatically chooses the “algorithm” from a client parameter, accepts a name like `none`, or defaults to a fast hash when parsing fails, it can create an authentication bypass or standard-downgrade path. This is an **application bug**, not an inherent property of PHC or bcrypt.

Do not assume that merely changing the identifier of a properly constructed verifier suffices to bypass authentication. Normally **the hash will not match** if only the algorithm name is altered. The real risk lies in buggy parsers, unsafe fallbacks, picking the wrong API, or overly broad write permissions on verifiers. If an attacker already has arbitrary write access to the entire verifier for an account, that is a critical incident even when the algorithm identifier is checked properly.

### Fail-closed principle

```text
Unknown / malformed / out-of-bounds verifier
    -> Do not verify password
    -> Do not fall back to a default fast hash
    -> Do not rewrite the verifier from unvalidated data
    -> Log a technical event with sensitive data scrubbed
    -> Handle via recovery/investigation workflow
```

Never log the full verifier, input password, or derived key bytes. You may log error codes, software versions, or normalized error categories if monitoring policy allows.

## 8. Verification flow when multiple algorithms coexist in the DB

A system migrating from bcrypt to Argon2id may temporarily hold two verifier types. **The identifier is read from the server-side record**, then checked against the supported algorithm list:

```mermaid
flowchart TD
    A[User enters password] --> B[Read verifier by account from DB]
    B --> C[Parse identifier and check limits]
    C --> D{Algorithm in allowlist?}
    D -->|No| E[Fail closed and record technical error]
    D -->|Yes| F{Verifier type}
    F -->|Argon2id| G[Verify with Argon2id library]
    F -->|bcrypt legacy| H[Verify with bcrypt library]
    G --> I{Match?}
    H --> I
    I -->|No| J[Login fails with generic error]
    I -->|Yes| K{Needs rehash?}
    K -->|Yes| L[Hash anew with current Argon2id and new salt]
    L --> M[Conditional update]
    K -->|No| N[Proceed to MFA and establish session]
    M --> N
```

Parsing, algorithm selection, and verification must execute on the **server** or a trusted authentication component. The client must not supply an algorithm name to force the server down an arbitrary branch. For non-existent accounts or malformed verifiers, the application should handle messages and response timing to limit leaking account status.

### Creation policy and legacy-read policy are two separate things

Not every algorithm permitted to **verify** should be permitted to **create new hashes**. A sound transition policy:

| Handling branch | Algorithm used |
| --- | --- |
| **Create**: registration and password change | Only Argon2id with current configuration |
| **Verify**: Argon2id accounts | Argon2id with supported version/cost |
| **Verify legacy**: old bcrypt accounts | Bcrypt only with allowed legacy variant and cost |
| **Rehash**: successfully verified password | Create new Argon2id verifier, new random salt |
| **Unknown identifier** | Reject or route through valid recovery, no fallback |

In other words, keeping **bcrypt in the legacy-read allowlist** does not mean new systems may generate more bcrypt passwords. This is an important step toward retiring technical debt instead of keeping legacy algorithms alive indefinitely.

## 9. Python example: identifying verifiers and migrating bcrypt to Argon2id

The following example uses `argon2-cffi` and the `bcrypt` package to illustrate routing based on the **identifier stored in the DB**. The validator rejects overly long verifiers, accepts only known formats, and caps costs before handing off to cryptographic APIs. The thresholds used are **illustrative bounds for a test system**, not production recommendations or a replacement for full library checks.

```python
import re
import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

# Policy for creating NEW hashes. Benchmark and tune on real infrastructure.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, approx. 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Use fullmatch so valid prefixes with trailing garbage are rejected.
ARGON2ID = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]+\$[A-Za-z0-9+/]+"
)
BCRYPT_2B = re.compile(r"\$2b\$(\d{2})\$[./A-Za-z0-9]{53}")


def classify_stored_verifier(value: str) -> str | None:
    if not isinstance(value, str) or len(value) > 512:
        return None

    a = ARGON2ID.fullmatch(value)
    if a:
        m, t, p = map(int, a.groups())
        # Illustrative resource bounds only. Real policy must check
        # both stored legacy data and server capacity.
        if 16384 <= m <= 262144 and 1 <= t <= 10 and 1 <= p <= 4:
            return "argon2id"
        return None

    b = BCRYPT_2B.fullmatch(value)
    if b:
        cost = int(b.group(1))
        if 10 <= cost <= 16:
            return "bcrypt_2b_legacy"
    return None


def verify_and_maybe_rehash(
    password: str, saved_verifier: str
) -> tuple[bool, str | None]:
    kind = classify_stored_verifier(saved_verifier)
    if kind is None:
        return False, None  # Do not fall back to SHA-256/none.

    if kind == "argon2id":
        try:
            hasher.verify(saved_verifier, password)
        except (InvalidHashError, VerificationError):
            return False, None
        needs_rehash = hasher.check_needs_rehash(saved_verifier)
    else:
        password_bytes = password.encode("utf-8")
        # Illustrative policy: reject inputs exceeding traditional limit
        # instead of silently truncating. Historical data migration needs separate evaluation.
        if len(password_bytes) > 72:
            return False, None
        try:
            matched = bcrypt.checkpw(
                password_bytes, saved_verifier.encode("ascii")
            )
        except ValueError:
            return False, None
        if not matched:
            return False, None
        needs_rehash = True  # Do not generate new bcrypt hashes.

    fresh = hasher.hash(password) if needs_rehash else None
    return True, fresh


# Record fetched from DB; DO NOT read identifier from client:
# old = database.get_password_verifier(user_id)
# ok, fresh = verify_and_maybe_rehash(password_input, old)
# if ok and fresh is not None:
#     database.update_if_unchanged(user_id, old=old, new=fresh)
# if ok:
#     continue_mfa_and_establish_session()
```

**Limitations and operational notes:**

- Regex is only a **preliminary screening layer** for routing, not a replacement for standard parsers and verify APIs. Libraries may support other valid formats; in the example, those formats are intentionally rejected by the allowlist.
- The `m,t,p` and bcrypt `cost` bounds only illustrate how to block resource-heavy requests or unapproved versions. Systems with legacy data outside these ranges must have a compatibility/reset process, **never silently locking out users due to a policy change**.
- Bcrypt libraries/versions may differ in handling inputs over 72 bytes. Especially when migrating from implementations that silently truncated, evaluate the legacy verification rule and design the transition accurately rather than altering historical data under an arbitrary new rule.
- Do not use this example as a complete production login system: you still need handling for non-existent usernames, timing-observation defenses, request throttling, safe logging, benchmark-based cost settings, MFA, and session management.
- Updating the new hash with a **conditional compare-and-swap** avoids overwriting a password just changed in a concurrent request. Deploy Argon2id verification capability across all nodes before creating new verifiers.

If you use a high-level password hashing library capable of safely identifying and verifying multiple algorithms, prefer those maintained APIs. **Do not write custom cryptographic parsers or complex regexes in production merely because a table holds multiple algorithm names.**

## 10. Security bugs related to identifiers

| Bug | Consequence | Remediation |
| --- | --- | --- |
| Not storing an algorithm identifier and relying on current config | Old hashes fail to verify after changing algorithms | Store metadata per verifier |
| Taking `algorithm` from the client request to decide verification | Easy to trigger out-of-policy algorithm branches or algorithm confusion | Decide from the server verifier and allowlist |
| Trying SHA-256 or a fast hash when the parser fails | Creates a downgrade path or unintended logic | **Fail closed**, no weak fallback |
| Accepting `argon2i` as if it were `argon2id` | Picks the wrong variant, misreads policy | Distinguish full algorithm/variant names |
| Accepting any string starting with `$argon2id$` | Can overlook garbage structures/fields or invalid costs | Parse completely, validate version, parameters, and limits |
| Storing only `pbkdf2` without the PRF | Cannot tell HMAC-SHA-256 from HMAC-SHA-512 | Store a full identifier or explicit `prf` field |
| Not capping `iterations` or `m,t,p` from the verifier | Can cause CPU/RAM exhaustion | Validate parameters before invoking the KDF |
| Changing bcrypt prefix `$2a$` to `$2b$` via string replacement | Risk of compatibility mismatch or failed verification | Verify with tested legacy implementation/variant, then rehash |
| Changing `algorithm_id` in DB while keeping salt/hash unchanged | Verifier no longer describes the computation that produced the hash | Compute a new hash from a verified password |
| Returning the full verifier because “the identifier is not secret” | Leaks data usable for offline guessing | Allow only the auth system to read verifiers; protect backups/logs |
| Creating new hashes with a legacy algorithm during transition | Prolongs technical debt and slows migration | Separate legacy verify allowlist from new creation policy |

### Note on access permissions

The algorithm identifier is not a secret key, but **the ability to modify verifiers** must be strictly controlled. If a person or service can directly write `algorithm`, salt, and hash, they can break authentication or replace an entire verifier with a hash of a password they know. Apply DB permissions, credential change auditing, backup protection, and controlled password change/reset flows.

## 11. Algorithm migration and multi-version rollout

Suppose a system currently stores:

```text
Account A: $2b$12$...          (legacy bcrypt)
Account B: $argon2id$v=19$...  (current Argon2id)
Account C: PBKDF2 record with explicit PRF/iterations
```

This describes **three record types**, not three full verifier strings. When an organization decides to generate only Argon2id:

1. **Inventory existing identifiers** supported by the system and determine which legacy variants genuinely need verification support.
2. **Ensure every node can verify the new format** before enabling the new hash-creation policy; avoid having one node write hashes another node cannot read.
3. **Create new verifiers using only Argon2id** per current policy, with random salts and benchmarked parameters.
4. **For legacy records**, verify using the permitted legacy algorithm/cost; if the password is correct, generate an Argon2id verifier and safely update the entire record.
5. **Track the remaining legacy ratio**, and handle dormant accounts with an appropriate recovery/reset policy before retiring support.
6. **Keep change logs at a safe metadata level**, without writing passwords or raw verifiers to monitoring systems.

```mermaid
flowchart LR
    A[Legacy verifier with old algorithm id] --> B[Verify using permitted legacy algorithm]
    B --> C{Password correct?}
    C -->|No| D[Reject]
    C -->|Yes| E[Create new Argon2id verifier]
    E --> F[Save new salt/cost/identifier/hash together]
    F --> G[Stop generating legacy verifiers]
```

**Rehashing** is different from “editing the algorithm label” in the database: it is a fresh cryptographic computation from a verified password. Without the original password or a way to safely verify the old hash, an appropriately authenticated recovery flow is required.

## 12. Scenario exercises

**Scenario A — Only `hash` and `salt` stored.** A system switched from PBKDF2-HMAC-SHA-256 to Argon2id without recording the algorithm name in old records. **Assessment:** you cannot reliably auto-detect how to verify each record without a data contract or trusted metadata source. Determine provenance before migrating; do not try all algorithms arbitrarily.

**Scenario B — Client sends `algorithm=sha256` with the password.** Developers want the API to accept the algorithm name per request for flexibility. **Assessment:** inappropriate. The client provides only authentication credentials; the server retrieves the account's verifier and chooses the algorithm from a server-side allowlist.

**Scenario C — PBKDF2 records `algorithm=pbkdf2` but omits `prf`.** After upgrading the library, the default PRF changes. **Assessment:** old hashes may no longer verify. Store the specific PRF or an identifier encoding the PRF, along with iterations, salt, and length.

**Scenario D — Replacing `$2b$12$` with `$argon2id$...` in the DB.** An administrator expects this to migrate bcrypt to Argon2id. **Assessment:** invalid; they are different algorithms. Verify the legacy bcrypt hash first, then generate a new Argon2id hash from the verified password.

**Scenario E — Malformed record contains `m=1000000000`.** If the server immediately runs Argon2id with unvalidated parameters, resources may be exhausted. **Assessment:** a valid identifier is not enough; validate cost limits, version, data types, and record size before calling the library.

**Scenario F — A few nodes do not yet recognize Argon2id.** The system enables Argon2id hash creation while one node supports only bcrypt. **Assessment:** users may succeed logging into a new node and then get rejected on an old node. Roll out read/verify capability first, then enable writing the new format.

**Scenario G — Legacy Argon2i hashes remain in the DB.** The current system wants only Argon2id. **Assessment:** do not rename the Argon2i identifier to Argon2id. If an approved legacy path exists, verify with Argon2i and rehash with Argon2id; if legacy verification cannot be maintained, handle through a controlled password reset flow.

## 13. Pre-deployment checklist

| Question | Expected outcome |
| --- | --- |
| Is the algorithm identified for every verifier? | Explicit identifier in a standard string or structured field |
| Are algorithm, PRF, variant, version, and cost distinguished? | Never confuse `argon2id` with `v=19` or `pbkdf2` with `hmac-sha256` |
| Are identifiers managed by the server? | Never trust an algorithm name requested by the client |
| Is there a policy-based allowlist of algorithms/variants? | Unknown/unsupported values fail closed |
| Does the parser require a full format match? | No prefix-only checks, no ignoring trailing garbage |
| Are parameters bounded before running the KDF? | Cost, iterations, `m/t/p`, and salt/hash lengths are all checked |
| Are salts and full legacy verification metadata preserved? | Every hash generation can be verified by its own metadata |
| Is **create** policy separated from **verify legacy** policy? | No new legacy hashes created simply because verification is still supported |
| Is the entire verifier tuple updated atomically on rehash? | Salt, algorithm, version, cost, and hash are updated consistently |
| Is there a multi-node rollout strategy? | All nodes can verify the new format before writing new hashes |
| Are verifiers protected in DB, backups, logs, and APIs? | Least privilege; never expose data enabling offline cracking |
| Are malformed/unknown/extreme-cost cases tested? | Fail closed, no fallback, no resource exhaustion |

## 14. Key takeaways

- **The algorithm identifier tells the system which algorithm to use to verify a stored verifier.** It is critical metadata in the hash storage format, not a password or secret.
- **Argon2id typically carries `argon2id` in a PHC string; bcrypt uses prefixes like `$2b$`.** Those parts are distinct from version, salt, and cost; never use string replacement to “change algorithms”.
- **PBKDF2 and scrypt must be stored under an explicit format contract.** For PBKDF2, specify the exact PRF; for scrypt, retain `N,r,p`. Never assume every library shares the same verifier format.
- **Route only to approved algorithms on the server side.** The parser must validate structure, version, cost limits, and identifier before calling the library; unknown values must fail closed.
- **You can verify legacy hashes without creating new legacy hashes.** Verify the old hash with its stored metadata, then rehash into the new format from the verified password.
- **Identifiers are not secret, but the entire verifier must be access-controlled.** If hashes and salts are stolen, attackers can guess passwords offline; combine properly configured Argon2id/bcrypt/scrypt/PBKDF2 with MFA, rate limiting, and secure account management.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hash formats, algorithm migration, work factors, salt, pepper, and verifier upgrades.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, algorithm versions, and `m,t,p` parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt `N,r,p` parameters.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, iterations, and salt.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/): verifier format, `verify`, and `check_needs_rehash`.
- [pyca/bcrypt — Python bcrypt](https://github.com/pyca/bcrypt): bcrypt prefixes, `hashpw` and `checkpw` APIs, and library compatibility changes.
