# Offline breached-password checking: local lookup without exposing passwords

When a user sets a new password, a key control is checking whether that password **has already appeared in breached-password datasets or is overly common**. A password known to many adversaries may be tried among the very first candidates in an attack. Even **Argon2id**, scrypt, bcrypt, or PBKDF2 with unique salts and high work factors cannot turn an exposed password back into a fresh secret.

**Offline checking** in this lesson means **the application checks passwords against reference data stored and queried inside infrastructure it controls**, without sending passwords or per-request lookup values to external providers. This is an implementation of *compromised-password screening*. It **does not mean** trying to crack users' password hashes, scanning passwords out of the database, or conducting offline guessing attacks.

Offline checking reduces dependency on external networks, provides tighter control over data paths, and can meet strict privacy requirements. In return, the system takes responsibility for **acquiring lawful data sources, verifying releases, building indexes, updating snapshots, controlling resources, and handling failures**. This lesson walks through designing that full pipeline while distinguishing **digests used for breached-list lookup** from **password verifiers stored in account databases**.

## 1. Goals and limitations of offline checking

Suppose someone registers an account and enters the password `password`. The application can check this value against a **local blocklist**; if found, the user must pick another password. If absent, the application checks remaining policies before generating a password hash with a dedicated algorithm.

Key points to understand:

| Question | What can offline checking answer? | What cannot be concluded |
| --- | --- | --- |
| Is this password in the breached snapshot? | **Yes/no match against the current snapshot version** | Does not mean the password has definitely never leaked anywhere in the world |
| Must the app send passwords to an external service during registration? | Potentially **no**, if using a true local index | Does not eliminate leakage risks via logs, RAM, or backups |
| Can offline data re-check old passwords in the DB? | Only when the system holds a **valid candidate password entered by the user** or an appropriate flow | Cannot reverse Argon2id/scrypt/bcrypt/PBKDF2 to recover original passwords |
| Does a match prove this specific account was breached? | No; only indicates the password belongs to the disallowed set | Cannot identify the breach, user, or account origin from a generic lookup match |
| Is a non-match sufficient to issue a login session? | No; this is a **password-selection** step | Does not replace password verification, MFA, session management, or rate limiting |

**Blocking breached passwords** and **defending against hash DB theft** are complementary layers. When hashes are stolen, adversaries can guess offline. Passwords already on common lists are likely prioritized even when the server uses an expensive KDF. Local checking helps block such passwords from being set in the first place.

## 2. Where screening should run

Screen passwords **before accepting a new password**:

1. **Account registration:** check the password before creating the verifier and completing registration.
2. **Password change:** check the **new** value; if rejected, do not overwrite the old verifier.
3. **Password reset:** check the new value after confirming recovery authority; the reset token must not be consumed simply because the new password failed policy.
4. **Setting a password after risk detection:** apply the same standard; never let recovery paths bypass the blocklist.
5. **Valid login on legacy accounts, if a specific policy exists:** after password verification succeeds, you may evaluate the just-entered password and prompt rotation if breached, while protecting this signal from unauthenticated callers.

There is no need to screen every **wrong login password** against the breached list: login paths must prioritize verifying the stored verifier, throttling guesses, and avoiding turning the endpoint into a public password-checking oracle. Checking at login requires an explicitly designed privacy, performance, and feedback model.

**Do not force unconditional periodic password rotations** just to run checks more often. Focus on actual risk signals, breached passwords, suspicious behavior, and account recovery events.

## 3. Typical offline architecture

A sound implementation decouples **background data updates** from **registration/password-change request paths**:

```mermaid
flowchart TD
    A[Licensed and trusted data source] --> B[Snapshot download job in controlled infra]
    B --> C[Verify source, integrity, format, size]
    C --> D[Normalize digests and build candidate index]
    D --> E[Test candidate and record version]
    E --> F[Atomic switch of active index]
    F --> G[(Active offline snapshot)]
    H[User sets a new password] --> I[Unicode and input policy]
    I --> J[Compute lookup digest in memory]
    G --> K[Local lookup]
    J --> K
    K --> L{Result}
    L -->|Present in blocklist| M[Reject password]
    L -->|Not found| N[Apply remaining policies]
    L -->|Index error / unavailable| O[Controlled error handling]
    N --> P[Create Argon2id password verifier with fresh salt]
    P --> Q[(Store verifier in account DB)]
```

The two paths have distinct responsibilities:

- **Snapshot update path:** may connect to data sources, download large files, verify releases, and build indexes. It should not run inside registration requests.
- **Password checking path:** uses only approved snapshots ready in internal infrastructure; generates zero external network calls per password.

If using only a **tiny blocklist** packaged with the application, dynamic snapshot downloads can be omitted entirely. However, you still need a versioning and redeployment plan when the list changes.

## 4. Choosing data sources and safe representations

Data sources may supply breached passwords as **original strings** or **digests**. In production systems, **minimize ingesting and storing plaintext breached passwords**. A digest dataset enables lookups without building an archive of millions of readable passwords.

Criteria before ingesting data:

| Criterion | Questions to answer |
| --- | --- |
| **Provenance and usage rights** | Is the data lawfully licensed/published? Do terms allow internal storage and updates? |
| **Trustworthiness** | Are format specs, release versions, checksums, or signatures provided via a trusted channel? |
| **Coverage** | Which password types, languages, and timeframes does the dataset cover? |
| **Updates** | Are there new versions, change notices, and an appropriate refresh cadence? |
| **Sensitivity** | Does the data contain plaintext, emails, identifiers, or unnecessary personal data? |
| **Digest format** | SHA-1 hex, SHA-256, or another scheme? Are occurrence counts or metadata present? |
| **Operations** | File size, RAM/disk index footprint, load time, rollback, and cleanup mechanisms? |

**Do not collect stolen data from illegal sources or build a store of victims' plaintext passwords.** Use public/licensed defensive data and comply with organizational privacy and retention policies.

### Fast digests in a blocklist still require protection

A corpus holding **unsalted SHA-1 digests of weak passwords** is not plaintext, yet an adversary can recompute digests of common candidates very rapidly. Thus, **do not treat such a corpus as “securely encrypted.”** Restrict read access, protect backups, control exports, and never expose the index via unnecessary APIs.

Never mix existing user account data, emails, or passwords into the lookup corpus to “enrich” it without justification and dedicated safeguards.

## 5. Why can offline lookups use SHA-1 while password storage must not?

Some breached-password datasets support lookups using the **40 hex characters of SHA-1(password bytes)**. In that case, the application must compute the SHA-1 of the candidate password to produce a lookup key matching the corpus format.

Example flow:

```text
Password being set
    |
    +--> normalize input per application policy
    |
    +--> encode as UTF-8 bytes
    |
    +--> SHA-1(bytes) -> 40 hex chars -> lookup offline index
    |
    +--> MATCH? Reject.  NOT_FOUND? Continue policy checks.
    |
    +--> if accepted:
           Argon2id.hash(password) -> fresh salt + work factor + verifier
           store verifier in DB, DO NOT store SHA-1 lookup
```

Core distinction:

| Task | Purpose | Suitable algorithm or data |
| --- | --- | --- |
| **Lookup in a SHA-1 corpus** | Check whether candidate shares a digest with a listed entry | SHA-1 **only because corpus format requires it**; never for login |
| **Storing login passwords** | Resist offline guessing if hash database leaks | Argon2id/scrypt/bcrypt/PBKDF2 with unique salt and work factor |
| **Verifying stored passwords** | Compare candidate password against that account's verifier | `verify` function using the record's algorithm, parameters, and salt |
| **Storing/verifying high-entropy tokens** | Look up server-generated random tokens | Appropriate fast digests can fit when tokens truly have high entropy; do not equate with passwords |

SHA-1 has well-known cryptographic limitations, notably collision resistance; here it serves as an **index compatible with a specific dataset**, not a new security standard for password storage. For other corpora, use the **exact algorithm and byte rules of that corpus**; never convert every list to SHA-1 without a format requirement.

**Never store `sha1(password)` in the users table**, send that digest over the network unnecessarily, or write it to logs. An unsalted digest of a human-chosen password can be guessed rapidly.

## 6. Unicode normalization: look up the exact password that will be stored

In systems supporting passphrases with Vietnamese diacritics and Unicode characters, **the same visible string** can be represented by different codepoint sequences. Offline checking is only effective if it queries **the exact password value the system uses to create/verify the password hash**.

Pick one input policy and enforce it consistently:

- **Verbatim UTF-8:** preserve the user-entered string and encode as UTF-8; do not silently trim or normalize.
- **NFC then UTF-8:** if the application normalizes to NFC, screening, verifier creation, and login verification must all apply the same versioned rule.
- **Explicit byte limits:** check UTF-8 byte length; never silently truncate lest two distinct passwords collapse into one.
- **Do not arbitrarily casefold, lowercase, strip diacritics, or alter whitespace** just to raise match rates; that mutates the secret and shrinks the distinct value space.

For legacy accounts, input rules at registration may differ from current policies. Do not break verification of legacy hashes by applying a new normalization rule to all records without versioning.

### A digest is not a guarantee of a “good” password

A negative lookup can stem from a corpus **lacking coverage** of that password, differing normalization, or a stale snapshot. It does not prove the password has never been breached. Conversely, if a corpus holds only digests, a match cannot tell the application which user account was breached.

Never display “This password is completely safe” after a negative result; treat it as **one blocking gate** among multiple control layers.

## 7. Which offline data structures make searching efficient?

For a few dozen blocklist entries, an in-memory `set` suffices. For millions or hundreds of millions of digests, design must account for RAM, disk, build time, and updatability.

| Index structure | Lookup | Memory and updates | Best fit |
| --- | --- | --- | --- |
| **In-memory `set` of digests** | Near O(1) average | Per-element overhead can be large in Python or similar runtimes; reloads may temporarily double memory | Small/medium corpora with ample RAM |
| **Sorted digest list** | Binary search O(log n) | Can be stored in files read via memory mapping; updated in batches | Large corpora favoring disk and read-only loading |
| **Local key-value store** | Key lookup via engineered index | Manage files, compaction, snapshots, and backups | Large corpora, multiple replicas, or versioned queries |
| **Bloom filter** | Fast, compact existence check | Has **false positives**; must not be assumed an exact match by default | Pre-filter before exact lookup |
| **Sharding by digest prefix** | Narrows partition to read | Adds mapping logic and multi-shard management | Very large corpora or on-demand loading |

### Estimating size without confusing it with actual RAM

A SHA-1 digest takes **40 hex characters**. Stored as text with one digest per line plus a 1-byte newline, **one million lines** require roughly **41 million bytes ≈ 39.1 MiB** of raw data, excluding counts, indexes, metadata, allocator overhead, and runtime memory.

A **Python `set` holding one million strings** can consume dramatically more RAM than a 39.1 MiB file due to object and hash-table overhead. Never divide file size by container RAM to assume the whole set fits in memory.

With `SHA1_HEX:COUNT` format, each line is even longer. For large corpora, benchmark index building and peak RSS, including version-switch moments when **old and new snapshots may coexist**.

### Bloom filter: fast, yet not the final verdict

A Bloom filter is designed to answer **“definitely not present”** or **“possibly present.”** When built properly from a complete dataset:

- If it returns **not present**, the item is not in the loaded set.
- If it returns **possibly present**, the result **may be a false positive**.
- The application can confirm against an exact index inside internal infrastructure.

Do not reject a password solely on a Bloom filter “possibly present” without evaluating the false-positive UX impact under policy. An indexing bug, incomplete snapshot update, or corrupted file can also cause **operational false negatives**; Bloom filter theory does not protect against broken pipelines.

## 8. Python: building a test index from valid digests

The example below illustrates an **in-memory index for unit tests and small prototypes**. It accepts only `SHA1_HEX:COUNT` lines, caps row count to avoid excessive RAM usage, validates formatting, and **keeps plaintext passwords out of the index**.

Sample passwords are used solely to generate **synthetic fixtures**; this is not an actual breach dataset. In production, load lawful snapshots via an update pipeline and optimized storage rather than embedding a giant Python list as a data source.

```python
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class SnapshotError(Exception):
    """Offline data source is corrupted or not ready."""


class ScreeningStatus(str, Enum):
    BREACHED = "breached"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"


HEX_LINE = re.compile(r"([0-9A-Fa-f]{40}):([0-9]{1,12})\Z")
MAX_EXAMPLE_ROWS = 10_000
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class OfflineSnapshot:
    version: str
    sha1_hexes: frozenset[str]


def parse_snapshot(
    rows: Iterable[str], version: str
) -> OfflineSnapshot:
    if not version or len(version) > 100:
        raise SnapshotError("Invalid snapshot version")

    digests: set[str] = set()
    total_rows = 0
    for raw_line in rows:
        total_rows += 1
        if total_rows > MAX_EXAMPLE_ROWS:
            raise SnapshotError("Example row limit exceeded")

        # Only strip line endings from input file; DO NOT alter password.
        line = raw_line.rstrip("\r\n")
        match = HEX_LINE.fullmatch(line)
        if match is None:
            raise SnapshotError("Malformed snapshot entry")

        digest_hex, count_text = match.groups()
        count = int(count_text)
        if count > 0:
            digests.add(digest_hex.upper())

    if total_rows == 0 or not digests:
        raise SnapshotError("Empty or unusable snapshot")

    return OfflineSnapshot(version, frozenset(digests))


def prepare_password(raw_password: str) -> str:
    if not isinstance(raw_password, str):
        raise TypeError("Expected Unicode password")

    # Example picks NFC; must apply the same policy during hash/verify.
    prepared = unicodedata.normalize("NFC", raw_password)
    if len(prepared.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds byte limit")
    return prepared


def sha1_lookup_hex(prepared_password: str) -> str:
    # ONLY for checking compatible corpora; DO NOT store
    # this digest as a password verifier.
    return hashlib.sha1(
        prepared_password.encode("utf-8")
    ).hexdigest().upper()


def check_offline(
    prepared_password: str,
    snapshot: OfflineSnapshot | None,
) -> ScreeningStatus:
    if snapshot is None:
        return ScreeningStatus.UNAVAILABLE
    digest_hex = sha1_lookup_hex(prepared_password)
    if digest_hex in snapshot.sha1_hexes:
        return ScreeningStatus.BREACHED
    return ScreeningStatus.NOT_FOUND


def fixture_line(password: str, occurrence_count: int = 1) -> str:
    # For TESTS only, to generate digests from synthetic data.
    digest = sha1_lookup_hex(prepare_password(password))
    return f"{digest}:{occurrence_count}"


test_snapshot = parse_snapshot(
    [
        fixture_line("password"),
        fixture_line("qwerty123", 12),
        fixture_line("unused-example", 0),
    ],
    version="synthetic-fixture-v1",
)
assert check_offline(
    prepare_password("password"), test_snapshot
) == ScreeningStatus.BREACHED
assert check_offline(
    prepare_password("Một passphrase thử nghiệm"), test_snapshot
) == ScreeningStatus.NOT_FOUND
assert check_offline(
    prepare_password("Một passphrase thử nghiệm"), None
) == ScreeningStatus.UNAVAILABLE
```

### Which parts of the example are security decisions?

- **`parse_snapshot()` rejects malformed lines** and empty snapshots; never silently treat an empty file as “no breached passwords.”
- **`COUNT > 0`** puts the digest into the blocklist. Counts may help analyze datasets, yet need not be stored in the index solely for membership checks.
- **`prepare_password()`** and the real password hashing function must share the exact same NFC/UTF-8 rule; never silently lowercase or trim password strings.
- **`check_offline()` returns three states**. `UNAVAILABLE` must never be handled like `NOT_FOUND`.
- **`MAX_EXAMPLE_ROWS`** is a safety cap for **small examples**, not the maximum size a production corpus should support.
- During testing, never print passwords, digests, salts, or verifiers to logs, and never use real customer data.

In production, a parser may also need to detect duplicate rows, abnormal counts, bad checksums, version mismatches, invalid encodings, and size limits before building the index. Approved indexes must be published as **immutable** snapshots instead of letting registration requests read partially written files.

## 9. Python: connecting offline screening to Argon2id password hashing

Assuming the service holds a valid `OfflineSnapshot`, the flow can be written as follows. This is **illustrative policy logic**, omitting the DB, identity verification, HTTP API, and rate limiting.

```python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type


class PasswordRejected(Exception):
    """Password rejected by policy."""


class ScreeningUnavailable(Exception):
    """Unable to confirm password status."""


@dataclass(frozen=True)
class NewPasswordVerifier:
    encoded_hash: str
    input_policy: str
    screening_version: str


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, illustrative only; must benchmark
    time_cost=3,
    parallelism=1,
)


def create_verifier(
    raw_password: str,
    snapshot: OfflineSnapshot | None,
) -> NewPasswordVerifier:
    prepared = prepare_password(raw_password)
    result = check_offline(prepared, snapshot)

    if result is ScreeningStatus.UNAVAILABLE:
        # Fail-closed for mandatory screening policy.
        raise ScreeningUnavailable("Password screening unavailable")
    if result is ScreeningStatus.BREACHED:
        raise PasswordRejected("Choose a different password")

    # Other rules like minimum length and common passwords
    # must still run per product policy.
    assert snapshot is not None
    encoded = hasher.hash(prepared)

    return NewPasswordVerifier(
        encoded_hash=encoded,
        input_policy="nfc-utf8-v1",
        screening_version=snapshot.version,
    )


record = create_verifier(
    "Ví dụ passphrase do người dùng chọn",
    test_snapshot,
)
assert hasher.verify(
    record.encoded_hash,
    prepare_password("Ví dụ passphrase do người dùng chọn"),
)
assert record.screening_version == "synthetic-fixture-v1"
```

**Clear distinction:** SHA-1 only produces the lookup key `digest_hex` for the offline snapshot; **the password column in the DB must store the Argon2id `encoded_hash`** containing a random salt and cost parameters. Never write `digest_hex` onto the user record “for convenient re-checking later,” since it is a fast digest easily exploited to crack weak passwords if the DB leaks.

`screening_version` can be useful for audits when designed carefully, yet it is neither proof that the password is **guaranteed safe** nor sufficient to re-screen later without the original password. Avoid turning screening versions and statuses into publicly exposed info about an account's password.

### Practical execution notes

- A **short blocklist** (very common passwords and context-specific values) can be checked before looking up a huge corpus.
- If any check fails, do not write a new verifier and consider mandatory screening complete.
- On **password change**, keep the old verifier if screening rejects the password or is unavailable.
- On **reset**, verify the recovery token is valid and consume it only after the password change commits successfully; never treat passing screening as proof of authorization to reset.
- On **registration**, DB and account-activation flows must ensure no account ends up with an unscreened password if other operations fail.
- In Python, passwords can persist transiently in runtime memory; avoid copying, logging, or putting them into durable queues. Never claim a Python program can reliably scrub all password copies from RAM.

## 10. Snapshot lifecycle: download, validate, publish, and rollback

An offline index is only useful when it is **expectedly complete, properly formatted, and sufficiently fresh**. The update pipeline is part of security, not merely a data job.

### Recommended update workflow

1. **Select an approved source:** review usage scope, licensing, provenance, and release-publication mechanisms.
2. **Download in a separate job:** use restricted network egress, TLS, and outbound policies. Never download entire snapshots inside registration requests.
3. **Validate the artifact:** check checksums/signatures from a trusted source per publisher procedure, expected size, encoding, line count, digest syntax, and version metadata.
4. **Build candidate index:** write new files/indexes in a staging area without touching the live index serving requests.
5. **Test candidate:** query a synthetic fixture suite, verify match/non-match results, non-emptiness, and resource bounds.
6. **Atomic publish:** switch a pointer/manifest/symlink or version key to the new index **after** completion; in-flight requests can finish using the already-loaded old snapshot.
7. **Monitor:** record version, publish timestamp, parse errors, snapshot age, record count, and lookup latency; never log request digests or passwords.
8. **Controlled rollback:** if the new index is corrupted or causes overload, revert to the **most recent valid snapshot** per policy.
9. **Clean up old data:** bound release retention, remove unneeded temp/raw files, and protect backups.

### Invariants to uphold

```text
ACTIVE_INDEX must always point to a validated snapshot.

Never read a file that is half-imported.

Never report "not found" when the index failed to load.

Version switches are atomic or follow a consistent protocol across replicas.

Never write user passwords/digests into the update index.
```

If the service runs across multiple pods, decide **which index each pod holds**, how artifacts are distributed, when versions switch, and how to detect pods still running stale data. One pod reading v1 while another reads v2 can reject the same password inconsistently; during brief rollouts, provide observability, and for strict policies enforce centralized version governance and consistency checks.

## 11. Benchmarks and operational capacity

Offline checking cuts external network calls but is not free. Loading corpora, keeping indexes in RAM, reading disk, and hashing all carry costs.

Metrics to measure:

| Metric | Helps answer |
| --- | --- |
| **Lookup p50/p95/p99** | How long do users wait during screening? |
| **Peak RSS and index load time** | Does a pod/container have enough RAM, especially during snapshot swaps? |
| **Disk footprint and I/O** | Do the corpus and index fit storage tiers, startup, and autoscaling? |
| **Snapshot age/version** | Is active data too stale relative to policy? |
| **Aggregate hit rate** | How many new passwords are rejected for matching? |
| **Unavailable/parse error rate** | Are controls being bypassed due to broken or missing data? |
| **Throughput under reg/change/reset load** | Do lookups and Argon2id hashing contend for CPU/RAM past budget? |

Never log **passwords, full SHA-1 digests, salts, Argon2id verifiers, or reset tokens** in metrics to calculate hit rates. Only count aggregate outcomes by time bucket and version with appropriate access controls.

### Separating screening cost from password-hashing cost

Hypothetical example of a single registration request:

| Step | Illustrative time |
| --- | ---: |
| Input validation, UTF-8 normalization | 1 ms |
| Loaded offline index lookup | 2 ms |
| Additional policy checks | 3 ms |
| Argon2id verifier generation | 145 ms |
| DB write and completion | 20 ms |
| **Illustrative total** | **171 ms** |

**These numbers are purely hypothetical**, not measured results or SLO targets. In practice, snapshot loading on startup, cache misses, I/O, or disk errors can make lookups unusually slow. Use tracing and real infrastructure benchmarks to pinpoint bottlenecks.

Do not blame every slow registration on screening: Argon2id has deliberate computational cost. If the system caps concurrent KDF executions to keep RAM safe, queue waits can also raise p99; measure lookup time, KDF time, and slot wait time separately.

## 12. Policy when offline data is unavailable

Even a local index can fail: corrupted files, pod still starting up, unreadable disk, snapshot staler than policy permits, or failed deployments.

Distinguish **three outcomes**:

| Status | Meaning | Typical handling |
| --- | --- | --- |
| `BREACHED` | Digest matched a record in an accepted snapshot | Reject password; require choosing another value |
| `NOT_FOUND` | Valid snapshot does not contain that digest | Continue remaining controls; never claim the password is guaranteed safe |
| `UNAVAILABLE` | No reliable conclusion due to snapshot/lookup error | Use an **approved** fallback; never silently convert to `NOT_FOUND` |

Under a **mandatory screening** policy, the simplest and most auditable option is **not completing password setup while data is unavailable**, informing the user of a temporary issue and asking them to retry.

If the business designs a fallback, it can use a **previous snapshot still within age bounds** or a **minimal local blocklist** where policy allows. Record clearly which dataset was used, how coverage degraded, and what retroactive check applies. Never silently treat stale snapshot results as equivalent to fresh sources.

Appropriate message:

> Unable to check password right now. Please try again later.

Avoid saying “This password is not breached” when the index fails, and never expose digests, file paths, library names, or stack traces to end users.

## 13. Privacy and data protection inside internal infrastructure

**Offline** does not automatically mean **leak-proof**. Data still flows through request bodies, web server logs, APM, crash dumps, memory snapshots, disk caches, and ETL pipelines.

Rules to enforce:

- **Never write new passwords, normalized passwords, or lookup digests** to logs, analytics, traces, or event queues.
- Do not expose a public endpoint allowing unlimited candidate password probes against the index; enforce rate limiting and anti-abuse.
- Never send passwords to metrics tools, third-party services, or client-side session replay.
- **Restrict corpus read permissions** to operational need; the auth service needs read-only index lookup access, not write privileges.
- Only the update job should have permission to publish snapshots; never let registration requests write into the index.
- Protect corpus files and backups with access controls, encryption at rest where appropriate, lifecycle controls, and auditing.
- Do not store a **plaintext corpus** if an approved digest format meets requirements.
- Avoid putting emails, usernames, or identifying information into digest lookup tables unnecessarily.

A SHA-1-hashed corpus can still contain easily guessed passwords. While not a high-tier secret like a pepper, it remains **sensitive defensive data** requiring governance to prevent distribution, misuse, or source leakage.

### Server-side or client-side offline lookup?

Checking inside the browser or mobile app without network calls can reduce latency or help offline UX, yet **cannot act as the sole trusted policy enforcement layer**: clients can be modified, bypass checks, or use stale snapshots.

If the server needs assurance that new passwords meet criteria, the server must perform the **authoritative check** before saving the verifier. Client-side checks can give early warnings, not replace backend validation.

## 14. Checking legacy account passwords without knowing plaintext

The system stores salted, cost-configured Argon2id password verifiers. An administrator wants to scan the entire DB to see whose password appears in a new breached snapshot.

**You cannot directly use a SHA-1 corpus lookup to do that.** An Argon2id verifier is not the SHA-1 of the original password and does not decrypt back to it. Per-record salts and parameters make direct comparison with the corpus invalid as well.

Valid options:

1. When a user **changes or resets** their password, check the new value before saving.
2. When a user **logs in successfully**, if policy permits, screen the password they just entered and require a password change if breached—only after valid verification and within an anti-enumeration flow.
3. When concrete incident evidence implicates a group of accounts, execute an appropriate **incident response and password reset workflow**.
4. Combine MFA, anomalous-login controls, and DB/backup protection; never treat snapshots as the only risk-management tool.

**Rehashing a breached password does not turn it into a new password.** If a secret is already known to multiple parties, raising the work factor increases guessing cost, yet the user should still pick a **different password unique to the service**.

Never propose temporarily storing plaintext passwords or keeping a `sha1(password)` column alongside verifiers just to simplify future background scans: doing so opens a new leak surface that undermines part of password hashing's protection.

## 15. Common implementation mistakes

| Mistake | Impact | Proper approach |
| --- | --- | --- |
| Interpreting “offline” as running password guessing lists to crack user hashes | Wrong defense scope and elevated sensitive-data risk | Screen only candidate passwords currently being set by users |
| Downloading the whole corpus over the network per request | High latency, external dependency, and overload risk | Update snapshots via a separate job; query locally |
| Storing breached-password lists in plaintext unnecessarily | Creates a new sensitive data store | Use valid digest corpora with restricted permissions and lifecycles |
| Using `SHA1(password)` as the password verifier after lookup | If DB leaks, adversaries test candidates at extreme speed | Use digests only for lookup; store Argon2id/scrypt/bcrypt/PBKDF2 |
| Storing `SHA1(password)` alongside accounts “to re-scan later” | Creates a fast password-guessing index tied to every user | Never store lookup digests next to accounts |
| Returning `NOT_FOUND` when the corpus fails | Bypasses policy and lets potentially breached passwords through | Use a separate `UNAVAILABLE` status |
| Treating absence as “definitely safe” | Data has limits and may be incomplete or stale | State result scope clearly and pair with other policies |
| Lowercasing/`trim`ming passwords only for lookup | Mismatches the password actually hashed and verified | Apply consistent byte and Unicode policies |
| Loading massive datasets into a Python `set` without measuring RAM | OOM crashes on startup or reload | Benchmark RSS; use disk indexes/appropriate snapshots |
| Treating Bloom filter positives as definitive matches | False rejections due to false positives | Confirm with exact lookup or design transparent policy |
| Reading snapshot files while the ETL job is writing | Incomplete results, false negatives, parser crashes | Publish immutable/atomic versioned indexes |
| Using datasets without signatures/checksums/validation | Vulnerable to tampering, broken imports, or missing records | Verify sources and artifacts via an approved process |
| Logging passwords/digests in telemetry | Leaks the very secrets being screened | Log only aggregate outcomes and snapshot version |
| Relying purely on client-side checks | Clients can skip or tamper with results | Backend enforces checks before saving verifiers |
| Blocking passwords on registration while letting reset skip checks | Leaves a weaker password-setting path | Unify policy across registration, change, and reset |

## 16. End-to-end testing

### Test scenario matrix

| Test case | Expectation |
| --- | --- |
| Password whose digest is in snapshot | `BREACHED`; no new verifier created |
| Password whose digest is absent from snapshot | `NOT_FOUND`; continue policy and KDF |
| No active snapshot | `UNAVAILABLE`; never treated as passing |
| Empty, malformed, bad-checksum, or truncated snapshot | Not published; retain prior valid snapshot per policy |
| Snapshot with `COUNT=0` on padding/synthetic entry | Not treated as breached if source schema defines it so |
| Precomposed/decomposed Unicode under NFC policy | Screening and Argon2id hash the same normalized bytes |
| Password with leading or trailing spaces | Not trimmed unless policy dictates |
| Oversized password | Rejected before heavy allocations or hashing |
| Password change with blocked new password | Old verifier is not overwritten |
| Valid reset token when screening is unavailable | Password change not committed under mandatory policy |
| Two accounts with same unblocked password in test | Distinct Argon2id hashes via unique salts |
| Snapshot updated while requests are active | Each request sees one valid version, never a half-written index |
| Broken new index rolls back | Empty index never lets every password pass |
| Using a Bloom filter | False positives resolved properly by exact lookup |
| Heavy load with concurrent hash generations | p95/p99, RAM/CPU, and queues remain monitored |
| Logs/metrics inspection | No passwords, SHA-1 digests, or verifiers tied to users |
| Legacy accounts with PBKDF2/bcrypt verifiers | Never attempt to derive original passwords from hashes for offline checks |

### Controlled performance testing

Benchmark index load time, peak RAM, warm lookup latency, and throughput under rising load. Then test the **Argon2id verifier creation path** to understand full API cost. Test several synthetic passwords present in and absent from fixtures; never use plaintext from real leaks or customer passwords.

For multi-replica systems, rehearse rolling out new snapshot versions, losing a shard file, rolling back, pod restarts, and out-of-memory conditions during index loading. These failures can render offline data **unavailable** even when the network works normally.

## 17. Self-assessment exercises

### Scenario A — Misunderstanding “offline”

A team plans to download the users' Argon2id database, test millions of candidates to identify passwords on a breached list, and call that “offline password screening.”

**Question:** Is this approach suitable for password registration?

**Suggested answer:** No. In this lesson, offline means **checking user-entered password candidates against local data**, not cracking account password hashes. Hashes are designed not to be reversed; to rotate risky passwords, use valid authentication or password reset flows.

### Scenario B — Negative result treated as absolute safety

Someone chooses a weak password absent from snapshot v1. The UI displays “Password is definitely never breached.”

**Question:** Is this message accurate?

**Suggested answer:** No. The result only shows it was **not found in snapshot v1**. Other breach sources or unrecorded guessable passwords may exist. Enforce additional policies and avoid absolute guarantees.

### Scenario C — Large index exhausts RAM

A service loads 10 million digest lines into a Python `set`; during snapshot updates, it loads the new version alongside the old one and the container gets OOM-killed.

**Question:** What needs to change?

**Suggested answer:** Measure peak RSS during reloads, including overhead and dual copies. Consider disk-backed indexes, memory mapping, key-value stores, or rolling node updates; build snapshots off the request path and switch versions atomically.

### Scenario D — Misusing SHA-1

An app uses SHA-1 to query the corpus and then saves that same SHA-1 digest into `users.password_hash` because “it is already a hash.”

**Question:** Why is this a vulnerability?

**Suggested answer:** SHA-1 is a fast hash lacking dedicated salts and work factors to protect weak passwords from offline guessing. Corpus lookup digests must never be stored as verifiers; generate Argon2id or an appropriate password KDF with a fresh salt.

### Scenario E — Corrupted snapshot slips through

An update job stalls midway; the new digest file has only half the lines, yet the application keeps returning `NOT_FOUND` for passwords missing from the partial download.

**Question:** How do you prevent operational false negatives?

**Suggested answer:** Build candidates, verify integrity/format/record counts, run fixture tests, and publish only complete snapshots. If served data is untrustworthy, return `UNAVAILABLE` or retain the prior valid version per policy; never falsely pass it.

### Scenario F — Bloom filter false rejection

A new password is absent from the corpus, yet the Bloom filter returns “possibly present.” The service immediately rejects it without confirmation.

**Question:** What is the risk?

**Suggested answer:** Bloom filters have false positives; users may be wrongly rejected. Confirm via exact lookup or account for UX/defensive policy trade-offs with documented, tested error bounds.

### Scenario G — Inconsistent Unicode policy

The frontend uses NFC for offline checks while the backend hashes raw unnormalized Unicode strings.

**Question:** What can go wrong?

**Suggested answer:** Different byte sequences are checked and stored; users may fail to log in from other devices, or corpus variants may be missed. Define one input policy, enforce it on the backend, and apply it consistently across screening/hashing/verification.

## 18. Offline checking implementation checklist

1. **Define scope:** check candidate passwords against local snapshots; never crack account hashes.
2. **Valid data sources:** approved sources, clear usage terms, integrity verification, and update processes.
3. **Avoid keeping plaintext corpora:** favor appropriate digests/indexes with restricted read rights and retention limits.
4. **Consistent lookup format:** SHA-1 or other algorithm solely matching the corpus, plus versioned Unicode/UTF-8 rules.
5. **Protect secrets:** never send lookup passwords/digests over the network unnecessarily or log them in request traces/analytics.
6. **Efficient indexing:** choose structures suited to dataset size and RAM/disk; measure peak RSS, especially on reload.
7. **Immutable snapshots:** test candidates, switch active versions atomically, and maintain rollback and replica lifecycles.
8. **Three explicit states:** `BREACHED`, `NOT_FOUND`, and `UNAVAILABLE`; never equate source errors with clean results.
9. **Protect password-setting paths:** screen during registration/change/reset alongside common-password blocklists.
10. **Standard verifier storage:** Argon2id/scrypt/bcrypt/PBKDF2 with unique salts, benchmarked costs, and verification/rehash metadata; never store lookup SHA-1 digests.
11. **Avoid over-promising:** absence from a snapshot is limited evidence, not a guarantee the password was never breached.
12. **Control concurrency:** measure throughput, KDF cost, p95/p99 latency, RAM, and guard against DoS.
13. **Operations and auditing:** monitor version/age, import failures, unavailability, and aggregate block rates without logging specific passwords.
14. **Failure testing:** empty/incomplete snapshots, parser errors, stale caches, rollbacks, multi-replica consistency, Unicode, and Bloom false positives.
15. **Handling legacy accounts:** never reverse hashes; screen when users enter valid secrets or run resets when risks warrant.

**Offline checking controls where password data travels and reduces the chance users reuse known high-risk secrets.** Yet it is only trustworthy when the corpus comes from valid sources, indexes are validated and updated atomically, failure outcomes are never treated as negative matches, and passwords are never logged unintentionally. Most importantly, **a local lookup digest is not a password verifier**: once a password passes policy, the application must still generate an Argon2id or other dedicated password hash with a unique random salt, appropriate cost parameters, and independent login defenses.
