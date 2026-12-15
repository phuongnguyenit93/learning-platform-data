# Multi-Format Fallback

**Multi-format fallback** in password hashing algorithm migration is the ability of an application to **continue verifying password records created by different schemes, versions, parameters, and input encoding rules**, while **creating new passwords exclusively under the current policy**. For instance, a database might simultaneously hold bcrypt from an older application release, PBKDF2-HMAC-SHA-256 from an imported system, scrypt from another service, and Argon2id for new accounts.

This lesson belongs to the **Algorithm Migration** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Within the module's scope, password hashing is a **one-way** derivation—not reversible encryption; **Argon2id, bcrypt, scrypt, and PBKDF2** raise offline guessing costs when hashes leak. Systems need unique salts, appropriate cost parameters, lifecycle hash upgrades, and protected login flows. **Proper fallback** solves algorithm-transition compatibility **without letting attackers pick the weakest verifier**.

> **Core rule:** *one valid password record determines one permitted verifier*, based on **stored and validated metadata**. Never sequentially try every algorithm/normalization on each login; never auto-switch to a fast hash when a verifier errors out; never store plaintext passwords to "switch algorithms later." After successful verification, if eligible, compute a **new hash from the accepted candidate password** with a **fresh CSPRNG salt** and update conditionally.

## 1. Why Is Fallback Needed During Migration?

A mature application can hold multiple generations of password records:

```text
Account U1 -> bcrypt $2b$...   (library A format)
Account U2 -> PBKDF2-SHA256... (self-managed legacy record)
Account U3 -> scrypt ...       (imported service)
Account U4 -> argon2id $argon2id$v=19$... (current)
```

Upgrading current creation config from bcrypt to Argon2id **does not transform** old hashes. Password hashes contain no decryptable password; the server lacks plaintext inputs to rehash millions of arbitrary users. Dropping bcrypt verifiers immediately can lock out accounts that haven't logged in since migration despite entering right passwords.

**Fallback** lets the server keep verifying old records when users submit passwords, transitioning incrementally when warranted. Yet fallback also expands the **attack surface**: multiple parsers, multiple KDFs, multiple Unicode/pepper profiles, and varying cost bounds.

| Approach | Benefit | Risk / Limitation |
| --- | --- | --- |
| Accept only new algorithm; force global reset | Immediately drops legacy verifiers | User lockouts, higher support and recovery load |
| Support legacy with explicit allowlist and metadata | Seamless login, gradual upgrade post-verify | Must control parsers, costs, rollout, and legacy retirement |
| Try every algorithm on the candidate until one matches | Looks easy to "auto-detect" formats | Burns CPU/RAM, widens acceptance, creates oracles and ambiguity |
| Wrap old hash inside new hash without plaintext | Can preserve a storage-protection layer in custom schemes | **Not equivalent** to creating a new password KDF from password; complicates verify/rotation |
| Force new password via verified recovery | Clean secret replacement under new policy | Must protect reset tokens, MFA, email, rate limits, and support |

The sound choice is typically **supporting a finite legacy list**, with an end date and per-cohort handling strategies.

## 2. How Does Proper Fallback Differ from "Try Everything"?

**Proper fallback:** from the server-stored password record, select **one** permitted scheme/profile; use that record's exact algorithm, salt, cost, and Unicode pipeline to check the candidate.

**Unsafe fallback:** call Argon2id; on failure try bcrypt; on failure try PBKDF2; on failure try SHA-256, then try UTF-8/NFC/NFKC/Latin-1... and accept whenever **any branch** matches.

```mermaid
flowchart TD
    A["Receive candidate and look up record"] --> B{"Record has identified scheme/profile?"}
    B -->|No or invalid| C["Fail closed / controlled recovery"]
    B -->|Yes| D["Check allowlist, type, cost, size"]
    D -->|Invalid| C
    D -->|Valid| E["Dispatch exactly ONE verifier for record"]
    E --> F{"Verify matches?"}
    F -->|No| G["Generic public auth error"]
    F -->|Technical error| H["Fail closed + audit error code"]
    F -->|Yes| I{"Eligible for migration?"}
    I -->|No| J["Continue MFA/session or require reset"]
    I -->|Yes| K["Create new hash + fresh salt per policy"]
    K --> L["CAS update; never overwrite newer credential"]
    L --> J
```

### Why Does "Try Everything" Go Wrong?

1. **Amplified work:** a single wrong login can trigger multiple Argon2id/scrypt/bcrypt/PBKDF2 runs, letting attackers burn CPU/RAM.
2. **Widened password acceptance:** trying multiple `trim`, `lower`, NFC/NFKC/Latin-1 rules can collapse distinct secrets into matches.
3. **Loss of determinism:** the same request might match an unintended branch, making format usage hard to trace.
4. **Timing variations:** early vs. late branch matches leak signals about scheme/profile or account existence.
5. **Downgrades:** a parser or metadata flaw can trigger a weak legacy hash branch instead of erroring.
6. **Missed guards:** a legacy branch might omit iteration caps, salt sizes, peppers, normalization, or input lengths.

Hence, **fallback** does **not** mean "try another hash if the password fails." It means **record-driven compatibility dispatch** and conditional upgrading—not blind guessing.

## 3. Password Record Models Must Carry Controlled Metadata

A clean storage format lets the server choose the **exact verifier**, even as current policies evolve over time.

| Metadata Field | Meaning | Examples |
| --- | --- | --- |
| `scheme` | Verification algorithm | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` |
| `scheme_version` | Variant and version where needed | Argon2 `v=19`, valid bcrypt prefix |
| `parameters` | Cost applied at record creation | Argon2 `m/t/p`, bcrypt rounds, scrypt `N/r/p`, PBKDF2 iterations |
| `salt` | Per-record unique salt | Often inside PHC/bcrypt string, or separate field |
| `derived_tag` | Output to compare | Length/encoding per scheme |
| `text_profile` | How Unicode password maps to bytes | `raw-utf8-v1`, `nfc-utf8-v1` |
| `pepper_key_id`, if any | References right secret pepper version | Non-secret ID, never containing key material |
| `hash_policy_version` | Creation policy and upgrade evaluation | `argon2id-v3` |
| `password_record_version` | CAS guard against overwriting updates | Server-managed integer or revision token |

**Metadata must be validated**, even when fetched from the DB: bad imports, buggy migrations, tampered records, or inconsistent parsers can trigger DoS or misrouting. Never let HTTP requests supply `scheme="weak_hash"`, `iterations=1`, or `text_profile="latin1"` to alter verifier selection.

### Self-Contained Encoded Hashes

Illustrative strings—**not valid records for direct use**:

```text
argon2id:
  $argon2id$v=19$m=65536,t=3,p=1$<salt>$<tag>

bcrypt:
  $2b$12$<salt-and-hash-encoded>

scrypt / PBKDF2 custom:
  JSON record containing scheme, params, salt, digest, text_profile
```

For Argon2id, `argon2-cffi` can verify PHC strings carrying salt/cost. For bcrypt, libraries use encoded hashes embedding prefix/cost/salt. Conversely, `hashlib.scrypt()` and `hashlib.pbkdf2_hmac()` are low-level derivation APIs: systems must design and verify their own **record format** rather than assuming universal PHC output.

**Never directly edit cost substrings** in encoded hashes to raise policy: changing `m=32768` to `m=65536` or `$2b$12` to `$2b$14` does not recompute the KDF and breaks verification.

## 4. Selecting Verifiers from Format: Explicit Scheme Beats Sequential Guessing

There are two ways to determine format:

1. **Explicit metadata:** DB has `scheme` and `text_profile` inside a checked schema. Usually the easiest to audit and migrate.
2. **Self-describing format:** an Argon2id PHC string or encoded bcrypt has stable prefixes readable by a vetted parser. Still requires prefix/format/cost validation rather than treating prefixes as arbitrary commands.

**Never use "first match wins" if formats can be confused.** For legacy records lacking metadata, establish **unambiguous rules** from inventoried provenance; if still unknown, require a **password reset** instead of unbounded probing.

| Situation | Appropriate Action | Avoid Doing |
| --- | --- | --- |
| Record has `scheme=argon2id`, valid PHC | Verify with Argon2id and stored parameters | Trying bcrypt when Argon2id mismatches |
| Record has `scheme=bcrypt`, permitted prefix | Verify bcrypt with matching legacy library/profile | Swapping prefixes to another variant |
| Record has `scheme=pbkdf2` with explicit PRF/iterations/salt | Verify PBKDF2 per record | Substituting current default iterations |
| Imported data of unknown format | Inventory offline, tag metadata once proven | Running all KDFs on user login requests |
| Corrupt record or prefix conflicts with metadata | Fail closed, audit error, trigger recovery | Ignoring mismatch and trying "similar" hashes |
| Record uses retired scheme | Require reset/rehabilitation per policy | Re-enabling SHA-1/MD5 just so users log in |

**A `scheme` column is not "proof" of a trustworthy record if attackers gain DB write access.** Protect DB write permissions, migration tools, audits, and record integrity architecturally. Allowlists/cost bounds limit damage from bad metadata, though they cannot block every tampering path when an attacker can forge hashes.

## 5. Four Algorithms, Four Parameter Sets, One Common Principle

| Scheme | Cost / Record Metadata | Verification Characteristics | Fallback Risks |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost` (KiB), `time_cost`, `parallelism`, salt, tag/version | Memory-hard; verifier reads cost from PHC | Excessive m/t/p causing allocation spikes; wrong variant |
| **bcrypt** | Prefix like `$2b$`, rounds/cost, salt/encoded hash | CPU cost scales roughly as `2^cost` | **72-byte** limit, legacy prefix/Unicode quirks, lowered cost |
| **scrypt** | `N`, `r`, `p`, `dklen`, salt | Memory-hard; primary budget roughly `128*N*r` bytes | Unbounded `N/r/p`, OOM, `maxmem` errors |
| **PBKDF2-HMAC** | PRF, iterations, `dklen`, salt | Iterated HMAC; not memory-hard like Argon2id | Wrong iterations, wrong PRF, unsafe comparison |

Every scheme needs a **fresh random salt from a CSPRNG** on creation and must **reuse the record's salt on verification**. Salts are not secret, yet password hashes can be cracked offline if leaked; restrict DB/log access.

**Argon2id is typically best suited for new hashes** when supported and benchmarked; an organization may keep bcrypt, scrypt, or PBKDF2 for legacy, compatibility, or compliance reasons. Never equate "Argon2 t=3" with "PBKDF2 600000" by comparing iteration counts: their CPU/RAM models differ.

### Cost Thresholds Are Not Universal Rules

An illustrative policy might use Argon2id `m=65536 KiB, t=3, p=1`, bcrypt `cost=12`, scrypt `N=2^15,r=8,p=1`, and PBKDF2-HMAC-SHA-256 `iterations=600000`. **These figures are solely for learning configuration and benchmarking**, not universal minimums or production defaults. Measure verification latency, RAM, concurrent load, container caps, and offline attack risk before shipping.

## 6. Policy Config Example: "Accepted to Verify" ≠ "Allowed to Create"

Splitting the two lists prevents legacy branches from slipping into signup/reset:

```yaml
password_hash:
  current_creation_policy:
    id: "argon2id-v3"
    scheme: "argon2id"
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32
    text_profile: "nfc-utf8-v1"

  legacy_verifiers:
    - policy_id: "bcrypt-v1"
      scheme: "bcrypt"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"
    - policy_id: "scrypt-v1"
      scheme: "scrypt"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"
    - policy_id: "pbkdf2-sha256-v1"
      scheme: "pbkdf2-hmac-sha256"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"

  verify_guards:
    max_password_utf8_bytes: 2048
    max_record_bytes: 4096
    max_kdf_inflight_per_instance: 6
    max_waiting_requests: 24
```

Numbers and fields in this YAML are **conceptual examples**, not a library schema or drop-in production config. Real deployments require **per-scheme bounds** (Argon2 m/t/p, bcrypt rounds, scrypt N/r/p, PBKDF2 iterations), PRF allowlists, rate-limiter TTL/error policies, and total RAM caps.

**Invariant:** the current creation policy may evolve over time, yet the verifier always reads the **stored record's profile**, never guessing from the "current default hash algorithm."

## 7. Single-Dispatch Verifier from an Allowlist

A clean architecture consists of three explicit steps:

1. **Classify record:** reliably identify scheme/profile from checked metadata, never from client requests.
2. **Preflight guard:** validate types, formats, sizes, costs, Unicode profiles, and max resources **before running heavy KDFs**.
3. **Verify exactly one branch:** invoke the dedicated verifier; return internal **match / mismatch / technical-error**, where every error branch **grants no access**.

```python
from dataclasses import dataclass
from enum import Enum


class VerifyOutcome(Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    ERROR = "technical_error"


@dataclass(frozen=True)
class PasswordRecord:
    scheme: str
    text_profile: str
    encoded: object             # PHC/bcrypt or scheme-specific structure.
    password_record_version: int


# These functions are HYPOTHETICAL INTERFACES of vetted libraries/adapters.
# They must enforce cost/size bounds, return VerifyOutcome, and never log passwords.
VERIFIERS = {
    "argon2id": verify_argon2id_record,
    "bcrypt": verify_bcrypt_record,
    "scrypt": verify_scrypt_record,
    "pbkdf2-hmac-sha256": verify_pbkdf2_record,
}


def dispatch_one(candidate: str, record: PasswordRecord) -> VerifyOutcome:
    verifier = VERIFIERS.get(record.scheme)
    if verifier is None:
        return VerifyOutcome.ERROR   # Never fall back to a fast hash.

    if not validate_record_against_allowlist(record):
        return VerifyOutcome.ERROR   # Block bad size/cost before KDF.

    try:
        password_bytes = encode_by_record_profile(
            candidate, record.text_profile
        )
        return verifier(password_bytes, record)
    except (TypeError, ValueError, ResourceLimitError):
        return VerifyOutcome.ERROR
```

**This is architectural pseudocode, not a standalone Python program.** Functions `verify_*`, `validate_record_against_allowlist`, `encode_by_record_profile`, and `ResourceLimitError` must be implemented via chosen libraries/adapters. Never let an adapter "return True" on exceptions. Real systems need clear policies separating **wrong password** from **system error** in internal audits while public responses hide the account's scheme.

### Why Not Catch Exceptions and Try the Next Verifier?

An Argon2id exception might signal a **corrupted record, insufficient memory, out-of-budget parameters, or verifier outage**—not just a password mismatch. Falling back to bcrypt here opens a **downgrade** vector or turns an infrastructure outage into altered auth behavior. Technical error paths must **fail closed** with event codes and operational handling, never looping down to weaker algorithms.

## 8. Input and Cost Guards Before Every Fallback Branch

Not only user-submitted passwords need limits. **Metadata read from the DB must also be treated as untrusted input**, even if stored long ago.

| Component | Minimum Guard |
| --- | --- |
| HTTP body/Unicode password | Request size cap, strict UTF-8 parse, byte length per text profile |
| Scheme/record version | Fixed deployed allowlist; never client-selectable |
| Argon2id `m/t/p` | Policy bounds, real memory cap, and total KDF concurrency |
| bcrypt prefix/cost | Valid prefix, bounded cost range, input length per legacy profile |
| scrypt `N/r/p/dklen` | Valid ranges, power-of-two N, estimated RAM, API `maxmem` |
| PBKDF2 PRF/iterations | PRF allowlist, capped iterations, exact salt and tag sizes |
| Salt, digest/tag, PHC | Valid encoding, max size, parser rejecting trailing junk outside schema |
| Pepper key ID | Valid key version in controlled secret store |
| Concurrent KDF count | Bounded semaphore/queue + timeout + pre-KDF rate limit |

### Two Distinct DoS Vectors to Guard Against

**Request-volume DoS:** bots flood failed logins. Defend with distributed rate limiting per source/identifier, in-flight KDF caps, and alerting.

**Record-parameter DoS:** a record declares huge `memory_cost` or astronomical `iterations`. A handful of requests could tie up vast CPU/RAM if verifiers trust unchecked metadata. Enforce guards **before allocation**, per-scheme caps, and corrupt-record rejection.

**Never assume libraries always validate before allocating.** Some libraries parse and allocate immediately inside `verify`. For strict protection, inspect exact API/version behavior, limit concurrent KDFs, and run controlled parsers/validators upfront.

## 9. Fallback and Unicode: Same Visual Text Does Not Guarantee Same Bytes

Password KDFs take **bytes**, so fallback schemes must bind to the exact **way user strings map to bytes**:

```text
Legacy record A: raw UTF-8 -> bcrypt
Legacy record B: NFC -> UTF-8 -> PBKDF2
Current record:  NFC -> UTF-8 -> Argon2id
```

For example, `café` with precomposed `é` and `cafe\u0301` with `e` plus combining acute look identical yet differ in UTF-8 unless normalized with NFC. When moving to Argon2id, the app must not apply the new NFC policy **before verifying with the old verifier** if the legacy record used raw UTF-8.

| Text Profile | Meaning | Migration Note |
| --- | --- | --- |
| `raw-utf8-v1` | No normalization; encode UTF-8 directly | Same grapheme may yield different bytes |
| `nfc-utf8-v1` | Normalize NFC then encode UTF-8 | Unifies canonical equivalent forms |
| `nfkc-utf8-v1` | Compatibility normalize NFKC then UTF-8 | Collapses distinct visual forms; assess carefully |
| `legacy-latin1-v1` | Historical code page | Only for known records; cannot represent full Unicode |
| `legacy-utf16le-v1` | Historical UTF-16LE bytes | Cannot switch to UTF-8 and still verify old hashes |

**Never auto-`trim`, `lower`, strip accents, casefold, or try all normalizations** to "rescue" logins. That widens accepted passwords and wastes heavy KDF calls. Version the pipeline and apply only the record's profile.

### bcrypt Length Is Measured in Bytes

Many historical bcrypt implementations process only the **first 72 input bytes**, or newer library versions **error** past 72 bytes. Passwords containing Vietnamese diacritics or emoji exceed 72 bytes before reaching 72 characters. If legacy bcrypt fallback **silently truncated**, a successful match on a long candidate **does not prove bytes past 72 were verified**.

Therefore, never silently rehash the entire long candidate into Argon2id and claim it represents the exact previously verified password. Consider requiring a **new password setup** through a secure workflow instead of turning an ambiguous legacy case into a semantically different hash.

## 10. Fallback Cannot Convert Old Hashes Into New Hashes Without Plaintext

Things you **cannot** do with only a stored password hash:

- Decrypt bcrypt/PBKDF2/scrypt/Argon2id to recover the original password.
- Swap salt and parameters in a record and expect the old hash tag to remain valid.
- Hash `old_encoded_hash` with Argon2id and treat it as Argon2id of the **user's password**.
- Run a batch DB dump migration to regenerate genuine **new password KDFs** for all users without passwords.

Reviewed designs exist that **wrap** legacy hashes with an extra KDF or server-side HMAC, yet that is a **bespoke layered format**, not equivalent to rehashing from original passwords. It requires dedicated verifiers and metadata, threat analysis for leaked inner hashes, verification cost accounting, pepper rotation, rollback planning, and an exit path off the legacy layer—never treat it as a default shortcut.

### Two Clear Migration Paths

1. **Login-driven rehash:** user submits password, old record verifies, app computes new hash from the accepted candidate using current salt and cost.
2. **Authorized password reset:** user cannot verify under old profile or needs a fresh secret due to weak/ambiguous legacy; use high-entropy reset tokens, TTL, single-use, verified channels, and MFA/session policies.

**Never store plaintext in caches, logs, or queues "for weekend batch rehashing."** If rehashing post-login, run it inside controlled request lifetimes or workflows that do not persist plaintext, wiping controllable buffers after final use.

## 11. After the Old Verifier Matches: How to Upgrade the Hash

A **login-driven rehash** flow keeps two decisions separate:

1. **Authentication decision:** did the **current record's** verifier confirm the candidate password matches?
2. **Migration decision:** after matching, are conditions safely met to build a new-policy record and persist it to DB?

```mermaid
flowchart TD
    A["Read old record scheme/profile"] --> B["Guard cost + format + text profile"]
    B --> C["Verify candidate under OLD RECORD"]
    C -->|Mismatch/error| D["No rehash, no session"]
    C -->|Match| E{"Old profile has ambiguity?\nE.g., bcrypt 72-byte truncation"}
    E -->|Yes| F["Flag for secure new password setup"]
    E -->|No| G{"Current policy stronger?\nText profile shift allowed?"}
    G -->|No| H["Keep record, continue auth"]
    G -->|Yes| I["Create new Argon2id hash from candidate, fresh CSPRNG salt"]
    I --> J["Compare-and-swap on record version"]
    J --> K["Continue MFA/session per policy"]
    F --> K
    H --> K
```

**Verification never uses a new salt.** For Argon2id/bcrypt, verifiers read salt and cost from the encoded record; for custom scrypt/PBKDF2, adapters read and validate stored salt/cost per schema, recompute the KDF, and compare digests with constant-time primitives like `hmac.compare_digest`.

**Rehashing always uses a fresh salt.** The new password KDF must run on **valid password input** (with an explicit text profile), never on the old hash string. New configs apply only to **newly generated records** and never "upgrade" old records until persisted.

### Practical Example: Verify Legacy PBKDF2 Then Generate Argon2id

The Python snippet below scopes to **one concrete legacy profile** to show data flow. It is not a full multi-KDF framework; repositories, transactions, session controls, and other adapters require separate integration.

```python
import base64
import binascii
import hashlib
import hmac
import unicodedata

from argon2 import PasswordHasher, Type

CURRENT = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # KiB, ILLUSTRATIVE value.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def candidate_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("password must be str")
    if profile == "raw-utf8-v1":
        text = password
    elif profile == "nfc-utf8-v1":
        text = unicodedata.normalize("NFC", password)
    else:
        raise ValueError("unsupported profile")
    data = text.encode("utf-8", "strict")
    if not (1 <= len(data) <= 2048):
        raise ValueError("invalid byte length")
    return data


def verify_one_legacy_pbkdf2(password: str, record: dict) -> bool:
    # Do not call for wrong scheme.
    if record.get("scheme") != "pbkdf2-hmac-sha256":
        return False
    if record.get("text_profile") != "raw-utf8-v1":
        return False

    rounds = record.get("iterations")
    if type(rounds) is not int or not (100_000 <= rounds <= 2_000_000):
        return False          # Illustrative policy cost bounds.
    salt_text, tag_text = record.get("salt"), record.get("tag")
    if not isinstance(salt_text, str) or not isinstance(tag_text, str):
        return False
    if len(salt_text) > 64 or len(tag_text) > 128:
        return False

    try:
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(tag_text, validate=True)
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", candidate_bytes(password, "raw-utf8-v1"),
            salt, rounds, dklen=32,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        return False


def prepare_upgrade_after_verified_password(
    password: str, legacy_record: dict
) -> dict | None:
    if not verify_one_legacy_pbkdf2(password, legacy_record):
        return None

    # Illustrates ONLY when migrating to NFC is permitted by policy.
    # If raw -> NFC alters secret semantics, keep old profile or
    # ask user to set a new password—do not blindly force every record.
    fresh_phc = CURRENT.hash(
        unicodedata.normalize("NFC", password)
    )  # argon2-cffi generates fresh CSPRNG salt.
    return {
        "scheme": "argon2id",
        "text_profile": "nfc-utf8-v1",
        "encoded": fresh_phc,
        "hash_policy_version": "argon2id-v3",
    }
```

This snippet **never turns record/infrastructure exceptions into access**. Real apps must separate `mismatch`, `invalid_record`, and `infrastructure_error` internally (returning safe public messages) and emit secret-free technical events. PBKDF2 bounds in code are **illustrative ranges** and don't automatically cover every legacy dataset: records outside bounds need controlled migration profiles or resets.

**Additions required for production:** pre-KDF rate limiting, KDF slots, schema/input validation, Argon2 verifier for current records, scrypt/bcrypt adapters, pepper handling, Unicode versioning, CAS updates, MFA, and session policy. Never read records or `text_profile` from client request bodies.

## 12. Conditional Replacement Writes: Prevent Old Rehashes from Overwriting New Passwords

Two requests can arrive concurrently:

```text
t0: record password = H_old
t1: Login A verifies H_old, begins rehash -> H_upgrade
t2: User resets password via valid token -> H_reset, COMMIT
t3: Login A runs unconditional UPDATE password_hash = H_upgrade
=> H_reset is overwritten: user's new password stops working.
```

**Solution:** conditional update (*compare-and-swap*, CAS) on revision/version or old hash. Illustrative SQL:

```sql
UPDATE users
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    password_text_profile = :new_text_profile,
    hash_policy_version = :new_policy_version,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :version_seen_at_verify
  AND password_hash = :hash_seen_at_verify;

-- Count as upgraded only when updated row count equals 1.
-- If 0: another flow may have changed password/record; never overwrite.
```

**Distinguish two version counters:**

- `password_record_version`: increments when hash metadata/record changes, enabling CAS for rehashing.
- `credential_version`: can invalidate sessions when **auth secrets or privilege states** change, such as password resets. Rehashing the same password to a new cost **does not necessarily** require invalidating every session.

Exact mechanics depend on DB schema, transaction isolation, and other credential-updating transactions. **Every password-changing path** must obey the same version/CAS rules; if a direct reset endpoint overwrites without incrementing revision, races still occur.

### Safe Processing Order

1. Verify password against the **record just read**.
2. Only on match, evaluate policy/legacy eligibility for rehash.
3. Generate new hash with **fresh CSPRNG salt**; avoid holding transaction locks during heavy KDF if design allows.
4. CAS update against old version/hash.
5. If CAS fails, **never retry overwriting with `H_upgrade`**; reload state if needed and apply policy.
6. Continue MFA, account state, and session evaluation; never assume "old password verified at t1" stays valid automatically after credential changes at t2.

**Never create background jobs carrying plaintext passwords** just to retry migration. If CAS fails, discard the temporary replacement hash and upgrade during a later valid authentication.

## 13. Rolling Deployment: Prevent Old Verifiers from Downgrading Hashes

A subtle risk when two app versions run concurrently:

```text
Node A: current policy argon2id m=65536, t=3, p=1
Node B: current policy argon2id m=32768, t=3, p=1

A verifies user, rehashes -> m=65536
B verifies user, sees hash differs from B's config -> rehashes -> m=32768
A upgrades again -> B downgrades again -> ...
```

Many libraries provide `check_needs_rehash`, which checks whether a record **differs from the running instance's configuration**. That function **does not know** organizational policy ordering, so Node B can cause **downgrades** if used blindly.

### "Read First, Write New Later" Deployment Plan

1. **Phase A — Read compatibility:** deploy new verifiers/parsers across the entire auth fleet. Continue writing new hashes under old policy until every node **can read the new format**.
2. **Phase B — Enable creation:** turn on the new creation policy under control (feature flag/canary), serving only compatible nodes.
3. **Phase C — Opportunistic rehash:** enable post-verify rehash with **anti-downgrade checks**, CAS, and resource guards.
4. **Phase D — Observe:** measure new/old record ratios, login failures, KDF load, rollback compatibility, and legacy account behavior.
5. **Phase E — Retire legacy:** disable old verifiers only after risks, remaining accounts, and reset paths are addressed.

**Non-downgrade rule:** rehash only when the target policy is **an authorized forward transition in a defined migration policy**, never simply because `record != local_hasher_defaults`. Policy ordering cannot be inferred by comparing single `iterations` numbers across Argon2id and PBKDF2; maintain an organization-managed **policy version/transition graph**.

### Rollback Plans Must Account for Already-Written Records

Rolling back binaries does not roll back password records. If the older version cannot parse the new format, users who got Argon2id hashes during the canary will be locked out upon rollback. Therefore:

- Ship **new-format reading capability** before enabling new writes.
- Use feature flags to halt only **new creation/rehash**, never removing needed verifiers.
- Never rewrite new hashes back to an old algorithm to "restore login."
- Monitor verification health post-rollback and keep safe recovery options ready.

## 14. Importing Old Data Without Schemes: How to Handle It?

Some legacy systems store:

```text
users.password_hash TEXT
  "a few dozen hex chars"    or
  "$2a$10$..."               or
  "an unprefixed string"
```

When metadata is missing, the worst reaction is letting clients "send the scheme," or sequentially trying every verifier until one matches. Instead, perform **controlled offline inventory and classification** using import provenance, generating software versions, structural formats, and historical documentation.

### Handling Steps

1. Identify **data sources** (app/version/import batch) and creation timeframes.
2. Using evidence, identify groups with **unambiguous prefixes/formats**; assign `scheme` and `text_profile` to these groups.
3. For **conflicting or ambiguous** records, never infer schemes from hex length alone (MD5 and other digests look identical, and shape isn't cryptographic proof).
4. List accounts needing **password resets** or safe recovery support if historical verifiers cannot be proven.
5. Track group counts without exporting plaintext or password hashes to dashboards; restrict migration tool privileges.
6. Once verified, deploy bounded, time-limited legacy adapters—never a generic "guess everything" parser.

Some formats like bcrypt have recognizable prefixes, yet still require checking **length, alphabet, version, cost, and library**. Notably, **a valid-looking format is not proof** of safe provenance if the DB was tampered with.

### Is It Ever Acceptable to Try Two Profiles for One Record?

Some legacy systems genuinely **failed to store differences between two encoding versions**, yet the historical cohort is known and needs a transition path. In rare exceptions, a tightly bounded adapter with a **fixed branch count, evidence-backed profiles, rate/CPU budgets, side-channel review, and retirement date** may be studied. Even so, this is a **risk-assessed exception**, never a default.

If both profiles could match or bcrypt truncation creates ambiguity, define explicit handling rather than arbitrarily picking "the first branch." When verified secret fidelity cannot be guaranteed, **requiring a new password setup** is clearer and safer.

## 15. Peppers, Key Rotation, and Secret Store Errors in Fallback

A migration may simultaneously transition:

- unpeppered bcrypt to Argon2id with new protections;
- old pepper version to a new KMS-managed secret;
- an `HMAC(password) -> KDF` pipeline to another profile;
- KDF algorithm and encoding profile together.

This requires each record or cohort to know its **pepper strategy/key ID** when peppers are used. Changing a pepper is not "picking a different salt"; secrets require dedicated key management.

| Situation | Proper Action |
| --- | --- |
| Old record uses pepper key version A | Select key A from validated server metadata |
| Current policy uses key version B | Create new record under scheme B after full verification |
| KMS unavailable or key A missing | Fail closed; operational monitoring/recovery |
| Pepper A compromised | Incident response; evaluate rotation/reset/rehash and DB impact |
| Client asks to skip pepper for "old device" | Reject; clients never dictate verifier policy |

**Never brute-try every pepper key just because the right one failed**, unless a legacy scheme has an explicitly reviewed exception. Each extra attempt multiplies work factors and leaks record-state signals. Never nest arbitrary pepper/HMAC layers mid-migration without defined record formats and rotation plans.

**Important:** losing a pepper can render protected records **unverifiable**. If the right secret cannot be recovered, use **secure password reset**—never "temporarily skip pepper" and compare against an unpeppered KDF path.

## 16. Account Enumeration, Timing, and Resources Across Multiple KDFs

With multiple algorithms in a database, failed logins can take different times per record type:

```text
Identifier has no record:       lookup -> fast error
Identifier has low-cost bcrypt: bcrypt -> error
Identifier has high-mem Argon2id: Argon2id -> slower error
Identifier has legacy PBKDF2:   PBKDF2 -> error with different latency
```

Attackers can measure repeatedly to infer **account existence, legacy cohorts, or migration status**. A realistic promise of "constant-time across the whole HTTP login" cannot be achieved merely via one constant-time comparison function.

### Risk-Reduction Layers

1. **Generic error messages:** never return `"this account uses bcrypt"`, `"PBKDF2 record expired"`, or `"username does not exist"` in bodies or status codes.
2. **Consistent rate-limit policies:** throttle pre-KDF by normalized source/identifier, avoiding 429 differences between real and fake accounts.
3. **Cap concurrent KDFs:** prevent a fallback request from chaining multiple hashes/verifications.
4. **Dummy verifiers when warranted:** can narrow gaps between existing/nonexistent accounts, but must pass the same admission control since dummy KDFs consume real CPU/RAM; still won't make all timings strictly identical.
5. **Limit audit/telemetry exposure:** internal events may log scheme or policy version as needed; public APIs disclose nothing.
6. **Separate mismatch and error:** distinguish internally for ops, while ensuring neither **ever becomes authentication success**.
7. **Never add `sleep()` and call it constant-time:** network jitter, queues, caches, and varying KDF times still leak signals.

For low-level custom PBKDF2/scrypt, use `hmac.compare_digest(actual, expected)` on type- and length-checked derived keys. For Argon2id/bcrypt, prefer **library verifiers**. Safe comparison alone never fixes branching across multiple KDFs or leaking account state via HTTP.

### Rate limiting does not reduce the risk of offline hash cracking

Distributed rate limiting, MFA/passkeys, and admission control help stop **online** abuse. If attackers steal a database containing low-cost bcrypt or legacy SHA-1 hashes, they can test candidates **on their own hardware**. Plan to shorten weak hashes' lifespan, choose appropriate KDFs/costs, and enforce unique, unguessable passwords; never treat an API limiter as a fix for already-exposed weak hashes.

## 17. Handling Overly Weak Formats and Fallback Retirement Plans

Not every format deserves preservation at all costs. Records storing `MD5(password)`, `SHA1(password)`, `SHA256(password)` with no KDF, or ad-hoc unsalted/costless schemes carry vastly higher offline risk than dedicated password hashing.

### Risk-Driven Decisions, Not Just Compatibility

| Legacy Type | Potential Handling | Conditions |
| --- | --- | --- |
| **Older-cost Argon2id still acceptable** | Bounded verify, opportunistic rehash | Verifies cleanly; valid cost/format |
| **Valid legacy bcrypt** | Rate-capped verify; migrate to new KDF when eligible | Check prefix, Unicode, byte cap, long passwords |
| **Old PBKDF2-HMAC iterations** | Retain bounded adapter to upgrade post-verify | Clear PRF, salt, cost, and profile metadata |
| **Old scrypt profile** | Verify with old N/r/p within RAM budget | Pre-allocation guards and benchmarks required |
| **Unsalted MD5/SHA-1/fast SHA-256** | Prioritize reset path / narrow support window | Assess DB leak risk, org policy, legacy data |
| **Ad-hoc format with unknown algorithm or byte profile** | Refuse guesswork; use verified recovery | No basis to trust a "match" |
| **Hash suspected exposed in incident** | Force reset / risk response, session handling | Never treat same-password rehash as erasing exposure |

**No single legacy retention window fits every system.** Account sensitivity, DB leak exposure, inactive user ratios, compliance duties, and recovery capability must be weighed together.

### Per-Profile Support Lifecycle Model

```text
ACTIVE_CREATE
    -> VERIFY_ONLY
    -> VERIFY_ONLY_WITH_MIGRATION
    -> RESET_REQUIRED
    -> RETIRED
```

These states are process concepts. A `VERIFY_ONLY` profile must never create new passwords in signup/reset. Once moved to `RESET_REQUIRED`, the server no longer accepts password verification under that scheme for full access; users go through an appropriate password reset flow.

### "Upgraded Hash" Does Not Erase Prior Dump Theft

Suppose an attacker stole SHA-1 or low-cost bcrypt hashes earlier. Later, the system moves stored records to Argon2id. The attacker **still possesses the stolen old hashes** and can crack them offline. If users keep the same password, upgrading today's record **does not invalidate passwords cracked from the old dump**.

When dump exposure is suspected, evaluate **mandatory password changes**, cross-service password reuse risks, MFA/passkeys, session revocation, notifications, and root-cause investigation. This is an incident-response decision, not identical to running a migration script.

## 18. Auditing, Metrics, and Operating Fallback

A migration system needs visibility into:

- How many records sit in each scheme/profile?
- How many verifications succeed, mismatch, fail format checks, or hit KDF resource limits?
- What are the rehash success and CAS conflict rates?
- Did any node **create old-policy records** after the new policy went live?
- Were any accounts blocked because an old text profile or pepper key became unavailable?
- How did CPU/RAM load, KDF queues, and login p95/p99 change?

### Suggested Events and Metrics

| Event / Metric | Goal | Must Never Contain |
| --- | --- | --- |
| `password_verify_attempt_total{scheme,outcome}` | Track errors and format distribution | Email, password, raw hash in labels |
| `password_kdf_duration_ms{scheme,profile}` | Observe verification latency | Per-user identifiers |
| `password_kdf_inflight`, `password_kdf_queue_depth` | Detect resource saturation | Passwords and tokens |
| `password_record_inventory{scheme,policy}` | Measure migration progress | Exporting full records to dashboards |
| `password_rehash_total{from_policy,to_policy,outcome}` | Measure upgrades and spot downgrades | Plaintext/full hashes |
| `password_migration_cas_conflict_total` | Track concurrent updates | Raw request bodies |
| `password_unsupported_format_total{reason_class}` | Spot corrupt/unsupported formats | Full hash strings in errors |
| `password_policy_downgrade_blocked_total` | Spot nodes attempting weaker hashes | Peppers, secret configs |

### Sample Audit Record

```json
{
  "event_type": "PASSWORD_HASH_MIGRATION_COMMITTED",
  "event_id": "evt_demo_942",
  "subject_ref": "internal_user_41",
  "from_policy": "bcrypt-v1",
  "to_policy": "argon2id-v3",
  "reason": "verified_login_rehash",
  "result": "committed",
  "source": "auth-service",
  "request_ref": "req_demo_512"
}
```

Values are **synthetic placeholders**. Audits may capture subject ref, policy ID, commit result, and timestamp, yet **must never log passwords, password bytes, encoded hashes, salts, peppers, reset tokens, OTPs, or cookies**. Depending on privacy policies, minimize identifiers/IPs in logs, restrict access, and enforce retention.

**Separate attempted from committed:** a matching verifier or successful `hash()` call **does not prove** the DB record upgraded. Emit `MIGRATION_COMMITTED` only after CAS/transaction commit; if row count = 0, log `skipped_conflict` rather than success.

### Essential Alerts

1. Login error rate spikes right after retiring a verifier.
2. New Argon2id records rejected by older-version nodes.
3. Rehashes moving to a weaker policy, or two node groups endlessly flipping a user's hash.
4. Redis/rate limiter in degraded mode causing KDF verification surges.
5. Parser/cost-bound error spikes indicating corrupt records or anomalous DB writes.
6. Legacy record count stalls while reset failures rise.
7. Old pepper/KMS key version becomes unavailable before dependent accounts migrate.

**Do not immediately blame attackers for every error spike.** An old mobile client using a different encoding, an out-of-order rolling deploy, or overly tight rate limits produces similar patterns. Analyze cohort, release, policy, and infrastructure load together.

## 19. Multi-Format Fallback Test Matrix

Do not test only "valid password" against current Argon2id. Simulate both **compatibility paths and rejection paths**:

| Test Case | Expected Result |
| --- | --- |
| Argon2id PHC right password | Verifies using stored salt/cost |
| Argon2id PHC wrong password | Mismatch; **never** invokes bcrypt/PBKDF2 afterward |
| Valid bcrypt prefix/cost | Dispatches matching bcrypt adapter once |
| bcrypt candidate >72 bytes on legacy record | Handled per historical profile; **never** auto-rehashes unverified tail |
| Valid scrypt record with old N/r/p | Verifies with old parameters within budget |
| Valid PBKDF2-HMAC record | Validates PRF, iterations, salt, digest, and compares bytes properly |
| Record altered to `scheme="unknown"` | Fails closed; never tries all verifiers |
| Huge Argon2 memory or huge PBKDF2 iterations | Rejected prior to heavy KDF work |
| Malformed or oversized Base64 salt/tag | Rejected; never logs raw record |
| DB scheme column conflicts with encoded prefix | Rejects mismatch; never "auto-fixes" |
| Nonexistent account | Response leaks no account-enumeration oracle per policy |
| Composed/decomposed Unicode password variants | Follows **record's text profile**, not new default |
| Legacy raw-UTF-8 lacking metadata | No unbounded probing; recovery if evidence missing |
| Record uses pepper key A, store holds only key B | Never drops pepper; fails closed / recovery |
| Verifier throws exception / OOM guard | Never falls back to weak verifier or issues session |
| Verify succeeds yet rehash hits CAS conflict | Never overwrites modified credential |
| Old-policy node reads record written by new node | Verifies cleanly without lowering cost |
| New-policy node post-rollout | Creates hashes solely under current creation policy |
| Rate limiter disconnected | Enforces defined degraded mode protecting KDFs |
| New hash committed yet notification/audit sink lags | Consistent DB state; outbox/retry where applicable |
| Password verified, MFA not yet satisfied | Never issues full session |
| Legacy scheme support retired | Safe reset path, notifications, and monitoring |

### Timing and Concurrency Testing

In a multi-scheme system, measure latency distributions for **valid, wrong, missing record, and corrupt record** cases during **normal traffic and high concurrency**. Test scenarios such as:

- One IP targeting many accounts (password spraying) and many IPs targeting one account.
- Several high-cost Argon2id records arriving alongside many old bcrypt/PBKDF2 records.
- A burst of malformed records arriving during peak hours.
- Redis timeouts, exhausted KDF worker pools, full queues, and containers near OOM.
- Canary enabling Argon2id creation on a subset of nodes while others run only old verifiers.

Never turn testing into real-account password guessing. Use **synthetic fixtures**, authorized test environments, dedicated test credentials, and traffic caps. Never capture real passwords in logs or heap dumps to "inspect migration."

### Key Assertions

```text
assert chosen_verifier_count == 1 for valid record
assert unknown_scheme_does_not_call_kdf
assert malformed_record_never_grants_session
assert cost_over_limit_is_rejected_before_KDF
assert verification_failure_does_not_rehash
assert CAS_conflict_does_not_replace_new_password
assert old_deployment_does_not_downgrade_new_hash
assert audit_events_never_include_plaintext_or_raw_hash
```

These `assert` statements are **prose specifications**, not verbatim runnable Python syntax; real tests should fake/stub verifiers, count calls, verify DB row counts, and inspect telemetry.

## 20. Practical Scenario: Four Hash Generations and One Bad Fallback

**Hypothetical context:** a company merges three authentication services. After importing accounts, the database contains:

- **40%** `$2b$` bcrypt records, some created by an older library truncating input at 72 bytes.
- **30%** PBKDF2-HMAC-SHA-256 records with iterations and salts in custom JSON.
- **20%** scrypt records from a legacy mobile app using a raw UTF-8 policy.
- **10%** PHC-formatted Argon2id records, chosen as the new creation policy.

To let users log in, developers write:

```python
# ANTI-PATTERN: never use in production.
def login(password, stored_value):
    for verifier in [
        try_argon2id,
        try_bcrypt,
        try_scrypt,
        try_pbkdf2,
        try_legacy_sha1,
    ]:
        try:
            if verifier(password, stored_value):
                return create_full_session()
        except Exception:
            pass  # "Try the next algorithm until one works."
    return generic_login_error()
```

After deployment, ops encounters:

1. Rising latency on failed logins and heavy memory pressure under concurrent bursts.
2. A Unicode bcrypt user with a password over 72 bytes locked out after a library upgrade.
3. A record had metadata altered to a weak algorithm, and the system still tried that branch.
4. During rolling deployment, an old node post-verify re-created a hash under a lower policy than new nodes.
5. When a user reset their password while an old login rehashed, the new hash was occasionally overwritten.
6. Dashboards were labeled by `username` and logged raw `stored_value` strings for analysis.

### Root-Cause Analysis

| Symptom | Architectural Flaw | Required Fix |
| --- | --- | --- |
| Every failed login runs multiple KDFs | "Try all" instead of single dispatch | Select verifier from record's scheme/profile |
| Handler swallows all exceptions | Fails to distinguish mismatch vs. ops error | Fail closed; record internal reason class |
| Long legacy bcrypt hashes fail | Changed 72-byte and text profile behavior | Bounded legacy verifier; reset path on ambiguity |
| Altered metadata routes to weak branch | Missing allowlist and record protection | Validation, DB permissions, minimal legacy scope |
| Old node rehashes downward in cost | Compares local defaults, lacks policy ordering | Deploy verifiers first; enforce anti-downgrade |
| Rehash overwrites password reset | UPDATE lacks CAS | Update conditioned on record version / old hash |
| Logs/metrics contain username/hash | Data leak and high cardinality | Event codes, policy IDs, controlled correlation IDs |

### Phased Remediation Plan

**Wave 1 — Halt unchecked paths:** drop `try_legacy_sha1` unless backed by an explicit migration policy; prevent Argon2id/scrypt exceptions from triggering weaker algorithms. Apply pre-KDF rate limits, in-flight KDF caps, and RAM caps.

**Wave 2 — Classify data:** from import provenance and record formats, attach `scheme`, `text_profile`, cost, and pepper key ID if used. Route records lacking reliable classification to recovery rather than guessing.

**Wave 3 — Build dedicated verifier adapters:** each adapter parses/validates one format, uses the record's salt/cost, checks input lengths, enforces time/resource caps, and never logs secrets. One record invokes **one adapter**.

**Wave 4 — Lock current policy:** all new records use Argon2id with unique CSPRNG salts and benchmarked parameters. Turn on new-write policy **after all nodes can read the new format**, with canaries, rollback plans, and policy versioning.

**Wave 5 — Upgrade incrementally after match:** if the password matches and the legacy profile is unambiguous, hash the valid candidate under current policy and CAS-update on record version; where bcrypt truncation or unknown profiles weaken verification certainty, require setting a new password securely.

**Wave 6 — Transition adjacent defenses:** password match alone never issues full sessions. Keep MFA, post-reset session revocation, anti-enumeration, recovery token protection, credential-change auditing, and notifications.

**Wave 7 — Retire legacy:** monitor record counts per format; set timelines for `VERIFY_ONLY`, `RESET_REQUIRED`, and `RETIRED`. Address long-inactive cohorts instead of keeping SHA-1/legacy branches open indefinitely.

### Discussion Questions

1. Why can adding a fifth algorithm to a `try all` loop make failed logins far more CPU-expensive?
2. When the app reads a bcrypt record and the password is wrong, is there any reason to try PBKDF2 with the same candidate?
3. If a record lacks metadata and its hex string resembles several digests, what should the team do?
4. Why isn't verifying legacy bcrypt over 72 bytes enough to be certain the full password was checked?
5. What update pattern prevents a post-login rehash from overwriting a concurrent password reset?
6. During a rolling deployment, when is it safe to enable creating records under the new Argon2id policy?
7. If an attacker stole weak password hashes before migration, does updating today's DB invalidate that dump?

## 21. Common Misconceptions

**"Fallback means trying every algorithm until one matches."** Wrong. Select a verifier **once from valid metadata** and reject unidentified records.

**"If Argon2id throws an exception, trying bcrypt improves availability."** No. Exceptions can signal corrupt records or resource exhaustion—not wrong passwords; retrying can cause downgrades or DoS.

**"Keeping a SHA-1 verifier has no impact if current policy is Argon2id."** It does. Every accepted legacy branch keeps an extra security state to manage; legacy fast hashes crack far faster offline and can be abused if misclassified.

**"A prefix in the hash means it can be trusted unconditionally."** No. Validate format, cost, and record provenance; DBs can suffer faulty imports or tampering.

**"Changing the default KDF upgrades all password hashes automatically."** Wrong. Existing records keep their old algorithm/salt/cost until replaced by a new hash post-verify or reset.

**"Rehashing a bcrypt hash string with Argon2id equals rehashing the password."** Wrong. Argon2id receives the old hash string as input, not the user's password.

**"After old bcrypt verifies a long candidate, all candidate bytes are proven."** Not necessarily. If the old library truncated at 72 bytes, the tail was never checked.

**"Old logins used raw UTF-8; normalizing NFC before checking is always friendlier."** No. Changing input bytes can break verification or widen the accepted password set.

**"A DB hash with an absurdly huge cost must still be verified for compatibility."** No. Malformed/malicious metadata can trigger DoS; enforce bounds and allowed profiles.

**"Letting clients send `scheme` saves the server from classifying."** No. Clients are never a trusted source of password verifier policy.

**"If pepper/KMS errors out, skip the pepper to let users log in."** No. That violates the verification scheme; fail closed and use proper availability/recovery handling.

**"`check_needs_rehash` always knows which hash is stronger."** No. It may compare only against the node's local parameters, causing downgrades in mixed-version rollouts.

**"CAS conflict means the earlier password verify was wrong."** No. The password may have matched validly while the record changed concurrently; never overwrite the newer record.

**"Constant-time comparison eliminates timing leaks across all fallback branches."** No. Differing KDF costs, lookups, parsers, and network/queue behavior still differ; evaluate the full flow.

**"API rate limits prevent leaked hash dumps from being cracked."** No. Offline cracking happens outside the system; proper password KDFs, salts, costs, and strong passwords directly raise attack costs.

**"Once hashes are migrated, previously leaked passwords no longer matter."** No. Attackers can keep cracking the old dump; run incident response and force resets if risk warrants.

## 22. Design Checklist and Self-Check Questions

### Multi-Format Fallback Checklist

- [ ] A single managed **current creation policy** exists alongside an explicit **verify-only** legacy list?
- [ ] Every password record carries scheme/version, salt, cost, tag, text profile, and needed metadata/pepper key ID?
- [ ] Verifier is **dispatched once** from valid metadata rather than sequentially trying every algorithm or normalization?
- [ ] Explicit allowlists and upper bounds exist for schema, prefix, cost, size, and encoding across Argon2id/bcrypt/scrypt/PBKDF2?
- [ ] Clients cannot supply `algorithm`, `iterations`, `memory_cost`, or text profile to steer verification?
- [ ] Corrupt records, unknown schemes, and KDF failures all **fail closed**, never switching to weak algorithms or issuing sessions?
- [ ] For Argon2id, `m/t/p` and total KDF RAM are bounded; for scrypt, `N/r/p` and `maxmem` are controlled?
- [ ] For bcrypt, legacy prefixes/versions and **72-byte limits** are understood, avoiding silent rehash of ambiguous long candidates?
- [ ] For PBKDF2, PRF/iterations/salt/dklen are explicit and `hmac.compare_digest` is used when comparing self-managed derived keys?
- [ ] Unicode/UTF-8/NFC/NFKC follow the **record's profile** without silent changes?
- [ ] New hashes get unique CSPRNG salts, while verification uses stored salts/costs?
- [ ] Pepper/KMS/secret versions (if used) are protected, never brute-trying all keys or skipping on error?
- [ ] No plaintext passwords/bytes are saved in queues, caches, logs, or files for batch rehashing?
- [ ] Rehash runs only **after valid match**, hashes the candidate, uses CAS, and never overwrites concurrent resets?
- [ ] An **anti-downgrade** policy prevents mixed-version nodes during rolling deploys from weakening records?
- [ ] New verifiers ship fleet-wide **before enabling creation** under the new policy?
- [ ] Compatible rollback plan, canary, monitoring, and **retirement** timeline exist per legacy verifier?
- [ ] Distributed rate limiting, KDF admission control, MFA/passkeys, anti-enumeration, and session management are in place?
- [ ] Audits/metrics capture only events, policies, outcomes, and correlation IDs—never passwords, raw hashes, or tokens?
- [ ] Tested corrupt formats, cost injection, pepper outages, Unicode, bcrypt truncation, CAS races, mixed rollouts, and recovery?
- [ ] For overly weak hashes or unidentified records, a secure **authorized password reset** flow exists?

### Self-Check Questions

1. What need does "multi-format fallback" address after a system switches its default from bcrypt to Argon2id?
2. Why should a valid record invoke **one verifier** rather than trying Argon2id, bcrypt, scrypt, and PBKDF2?
3. What metadata lets a verifier determine a record's exact KDF, salt, cost, and Unicode profile?
4. Why must `$2b$12` never be edited to `$2b$14` to "upgrade bcrypt"?
5. If a PBKDF2 record specifies huge iterations, why must guards run **before** invoking the KDF?
6. How should a record claiming Argon2id with a mismatched PHC prefix be handled?
7. Why can `raw-utf8-v1` and `nfc-utf8-v1` verify visually identical passwords differently?
8. For 72-byte-truncating legacy bcrypt, why can rehashing the entire long candidate into Argon2id create new password semantics?
9. Should post-login rehash take the candidate password or the old encoded hash as input?
10. If a password reset commits before an older rehash finishes, what must CAS check?
11. Why can an older node downgrade a new record's cost even when calling `check_needs_rehash` "by the API docs"?
12. For safe rolling deployments, should **reading** the new format ship first, or writing new hashes first?
13. Without metadata and unknown scheme, should you try every algorithm/pepper key or require controlled recovery?
14. If pepper key version A is lost, can you omit the pepper and compare the KDF alone?
15. When supporting multiple KDFs with differing latencies, what signals can leak account existence?
16. When should a legacy profile transition from `VERIFY_ONLY` to `RESET_REQUIRED` and `RETIRED`?
17. Does migrating from a weak hash to Argon2id strip value from weak hashes an attacker stole earlier?
18. Name three metrics that spot rollout bugs or policy downgrades without logging usernames or passwords to dashboards.
19. How do rate limiting and password KDFs defend against two distinct attack classes?
20. If a user passes password verification without completing MFA, may the system grant a full session simply because rehash succeeded?

**Remember:** multi-format fallback must be a **bounded compatibility table, not a "try everything" chain**. Select verifiers from validated record metadata, preserve each generation's salt/cost/encoding, block invalid parameters and system errors, rehash **only from verified passwords** with fresh CSPRNG salts, and commit via CAS to avoid races and downgrades. Plan verifier-first rollouts, secure resets for ambiguous/weak formats, observe progress, and gradually retire legacy. These layers complement properly configured **Argon2id/bcrypt/scrypt/PBKDF2**, rate limiting, MFA/passkeys, and session/recovery protections throughout the account lifecycle.
