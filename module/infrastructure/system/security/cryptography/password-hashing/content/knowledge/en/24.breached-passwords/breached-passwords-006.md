# Updating breach sources: maintaining breached-password data safely and reliably

## 1. What does “updating breach sources” mean?

A **breach source** in this lesson is a data source used to identify **passwords that have appeared in breached datasets, or overly common/guessable passwords that policy must block**. The source may be a breached-password lookup service or a processed, downloaded, and verified dataset used for internal matching (*offline blocklist*).

**Updating breach sources** is more than downloading a new file. It is a full lifecycle comprising **selecting trustworthy sources, verifying provenance and integrity, ingesting/normalizing data, testing, publishing versions, monitoring, rolling back to older versions, and adjusting policy** when sources are unavailable.

The **“Updating breach sources”** lesson belongs to the **Breached Passwords** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module teaches how to store and verify passwords safely against offline guessing; distinguish password hashing from general encryption; compare Argon2id, bcrypt, scrypt, and PBKDF2; practice salting, work-factor tuning, hash upgrades, and login-flow protections. Checking breached passwords is a **blocking layer for weak/known passwords** complementing password KDFs and login defenses, not replacing them.

After this lesson, you will be able to:

- Distinguish **breached-password** lists from **compromised-account** lists and from the application's own **password hash** store.
- Choose update patterns using a **lookup service** or an **internal dataset copy** based on privacy and operational constraints.
- Explain **SHA-1 prefix/range** lookups without sending full passwords to providers, along with their privacy limits.
- Design an ingestion pipeline featuring provenance validation, integrity/format/quality checks, and atomic updates.
- Manage active source state, freshness, caching, update failures, rollbacks, and policies for registration/password change.
- Test data quality without turning logs or update pipelines into a store of user passwords.

## 2. Distinguishing three critical datasets

| Dataset | What does it contain? | Purpose | Can it replace the others? |
| --- | --- | --- | --- |
| **Breached-password corpus** | Previously leaked passwords or lookup hashes for them, optionally with occurrence counts. | Block known password candidates during password creation/change. | **Not** a list of the application's own users. |
| **Breached-account intelligence** | Information about email addresses/accounts appearing in a breach, subject to source and usage rights. | Assess account risk and support incident response. | **Does not** prove the account's current password was leaked. |
| **Application: password hash records** | User Argon2id/bcrypt/scrypt/PBKDF2 records with salts, costs, and digests. | Verify passwords without storing plaintext. | **Cannot** be compared directly against a breached-password corpus's SHA-1 store. |

For example, someone's email appearing in a security incident **does not automatically prove** their current password is in the corpus. Conversely, a common password on the list can be blocked at registration without knowing anything about the user's email.

**Do not download raw plaintext password dumps from illegal sources or without processing rights** to build lists yourself. Favor processed services and datasets with clear provenance, terms, and usage rights. Even public datasets require reviewing legal, privacy, and redistribution conditions.

## 3. Why are periodic updates necessary?

A once-useful list can miss passwords emerging from recent incidents. Furthermore:

- Sources may add newly verified password sets or expand coverage.
- Providers may alter **formats, API protocols, rate limits, or distribution methods**.
- Security teams may adjust blocking rules (e.g., expanding contextually common passwords).
- Deployment models evolve: shifting from online lookups to cached/range or offline copies for privacy or latency needs.
- An update run can fail, download partially, contain duplicate rows, or introduce malformed entries.

**No single update schedule fits every organization.** Appropriate cadence depends on sensitivity, delivery mechanics, source release speed, licensing, budget, and risk tolerance. More important than writing “daily” is establishing **freshness targets, clear ownership, failure signals, and recovery paths**.

### When should breach sources be checked?

| Point in password lifecycle | How breach data is used | Notes |
| --- | --- | --- |
| **Registration** | Check user's chosen password; require another choice if blocked. | Never log plaintext or per-user lookup values. |
| **Password change** | Check new candidate before creating a new hash. | Never mutate passwords arbitrarily just to “catch more matches.” |
| **Password reset** | Check newly chosen password within an authenticated recovery flow. | Breach checking does not replace verifying recovery factors/tokens. |
| **Login** | Optionally check while briefly holding the **password the user just entered correctly**, per policy and budget. | Avoid unnecessary latency/exposure; never log passwords. |
| **Reviewing existing accounts** | Apply incident signals and force rotation when justified by evidence. | **Cannot recover plaintext from stored hashes** to query a SHA-1 list directly. |

A system storing Argon2id/bcrypt/scrypt/PBKDF2 hashes **cannot take a stored hash and “convert” it into the original password's SHA-1** to probe a corpus without having the password. To re-check active passwords when sources update, design legitimate checkpoints (such as post-verified logins) or evidence-backed response workflows—never store extra plaintext or per-user fast digests solely to “scan periodically.”

## 4. Two common update architectures

### 4.1. Online lookups via an evaluated service

The application queries a service providing breached-password data. With a **range API**, the app computes a lookup value locally and sends only a fixed-length portion; the service returns candidates matching that portion.

**Advantages:** source updated by the provider, no full-dataset operations, suits low-to-medium volume. **Risks:** network dependency, availability, licensing terms, IP/metadata exposure; requires managing caching, API failures, and password leakage prevention.

### 4.2. Offline corpus

An internal pipeline downloads a processed dataset from an authorized source, validates it, and publishes new releases to verification services. Applications perform lookups **locally** without sending requests whenever users set passwords.

**Advantages:** predictable latency, reduced external dependency on registration/change paths, suitable when data cannot leave the environment. **Risks:** storage capacity, distribution, integrity, access control, versioning, and atomic updates.

| Criterion | Online lookup | Offline corpus |
| --- | --- | --- |
| Freshness | Governed by provider updates and cache TTL. | Governed by last successful download/validation/rollout. |
| Resilience during external network outages | Can use approved cache or degraded-mode policy. | Continues serving current snapshot if within policy. |
| Outbound data | May transmit hash prefixes and IP/metadata per protocol. | No password candidates leave at lookup time. |
| Operations | Manage APIs, timeouts, caching, network security. | Manage ingestion, indexing, storage, distribution, rollback. |
| Data integrity | Relies on protocol and provider authentication. | Must verify artifacts and sources, and test before publishing. |
| Auditability | Logs API/cache versions and usage policy. | Tracks snapshot ID, checksum, publish timestamp, and rollback history. |

Both options can coexist: e.g., an internal corpus for fast baseline checks supplemented by an approved online source. **Never** send plaintext externally merely because another API is easier to integrate.

## 5. SHA-1 range lookup and k-anonymity: understanding the limits

A protocol commonly used with Have I Been Pwned (HIBP) **Pwned Passwords** computes the **candidate password's SHA-1 at the client/app server**, formats it as 40 uppercase hex characters, and splits it:

```text
candidate_password (held only during processing)
         |
         v
  SHA-1(UTF-8 candidate) -> 40 hexadecimal characters
         |
         +-- first 5 chars (prefix) -> sent to range endpoint
         |
         +-- last 35 chars (suffix) -> kept at application
                                      |
Range response: suffix:count pairs for prefix
                                      |
                         Match suffix locally
```

Structural illustration (not a real hash):

```text
SHA1_HEX = ABCDE0123456789ABCDEF0123456789ABCDEF012
PREFIX   = ABCDE       (5 chars)
SUFFIX   = 0123456789ABCDEF0123456789ABCDEF012  (35 chars)

GET /range/ABCDE
Response body:
  <35-hex-suffix-A>:123
  <35-hex-suffix-B>:5
  ...
```

Lines with `<...>` are placeholders. In real responses, suffixes are **35 hex characters**; `count` typically indicates source-aggregated occurrences, not an entropy score or individual account compromise probability.

### What is protected?

- The service **receives neither the raw password nor the full SHA-1 digest** in standard range requests; it receives a 5-character prefix.
- Suffix matching happens **at the application**, so the provider never receives the final match result from the range request alone.
- When provider **padding** is enabled, responses may include `count = 0` dummy lines to mask bucket sizes; applications must understand `count = 0` **is not a breach match**.

### What is not guaranteed?

- This is an **exposure-reduction measure**, not proof the provider learns nothing: the prefix discloses part of SHA-1, while IP, timing, and network metadata remain observable.
- It does not provide **perfect k-anonymity** at all traffic levels or stronger guarantees like private set intersection. If higher privacy is required, consider an offline corpus or another evaluated protocol.
- **SHA-1 must not be used as stored password hashes.** Here SHA-1 serves strictly as a **lookup tag for a published corpus**, not a substitute for salted, cost-configured Argon2id/bcrypt/scrypt/PBKDF2.
- Absence from the corpus **does not prove a password has never been breached**; it only means the active source/version **recorded no match**.

## 6. Python example: handling range responses without sending passwords

This snippet illustrates **prefix calculation and parsing an already-received response**. It makes no network calls, logs no passwords, writes no SHA-1 digests to user profiles, and does not implement a full HTTP client.

```python
import hashlib
import re

HEX_SUFFIX = re.compile(r"\A[0-9A-F]{35}\Z")


def sha1_range_parts(password: str) -> tuple[str, str]:
    if type(password) is not str:
        raise TypeError("invalid_password_type")
    # Never strip(), lowercase, or silently normalize Unicode of passwords.
    digest = hashlib.sha1(password.encode("utf-8", "strict")).hexdigest().upper()
    return digest[:5], digest[5:]


class InvalidBreachResponse(ValueError):
    pass


def parse_range_body(body: str) -> dict[str, int]:
    if type(body) is not str or len(body) > 2_000_000:
        raise InvalidBreachResponse("invalid_response_size")

    results: dict[str, int] = {}
    for line in body.splitlines():
        parts = line.strip().split(":", 1)
        if len(parts) != 2:
            raise InvalidBreachResponse("invalid_line_format")
        suffix, count_text = parts
        suffix = suffix.upper()
        if HEX_SUFFIX.fullmatch(suffix) is None:
            raise InvalidBreachResponse("invalid_suffix")
        if not count_text.isascii() or not count_text.isdecimal():
            raise InvalidBreachResponse("invalid_count")
        count = int(count_text)
        if count < 0 or count > 10**12 or suffix in results:
            raise InvalidBreachResponse("invalid_count_or_duplicate")
        results[suffix] = count

    return results


def is_breached_in_range(password: str, body: str) -> bool:
    # Caller must fetch body for the exact prefix over trusted HTTPS.
    _prefix, suffix = sha1_range_parts(password)
    counts = parse_range_body(body)
    return counts.get(suffix, 0) > 0
```

**Production requirements omitted from this snippet:**

1. Query the range endpoint with the **exact computed prefix**; never confuse responses across prefixes. Use TLS, timeouts, size/connection caps, and anomaly guards.
2. Inspect HTTP status codes and provider protocol rules; **never** treat 429, 5xx, truncated bodies, or parse errors as “not breached.”
3. Bound body/line counts and parse cost appropriately for the service; `2_000_000` in the example is an **illustrative limit**, not a universal endpoint standard.
4. Configure clients, proxies, APM, and logs never to record candidate passwords, full user-linked suffixes, or responses containing user lookup traces.
5. Cache **responses by prefix only** for a policy-approved TTL; never cache `email -> SHA1(password)` mappings.
6. Use the weak/breached list to **make policy decisions**, then store password hashes exclusively with Argon2id/scrypt/bcrypt/PBKDF2 when candidates pass.

In the snippet, `count = 0` rows (when padding is active) parse as non-breached without marking the whole corpus “empty.” If a response is abnormally empty, do not assume full coverage blindly; HTTP clients and data-quality checks must enforce bounds.

## 7. Selecting and evaluating data sources before updating

Not every file advertised or published online is valid for system ingestion. Before adopting a source:

| Criterion | Verification questions | Action |
| --- | --- | --- |
| **Provenance** | Who publishes it? Are generation methods and scope documented? | Prefer sources with clear publishers and transparent processes. |
| **Usage rights** | Do we have rights to download, store, process, and redistribute? | Comply with license terms and personal-data laws. |
| **Format** | SHA-1 hex, SHA-256, plaintext, or aggregated data? Counts/versions included? | Choose processed formats; avoid ingesting raw plaintext dumps carelessly. |
| **Publisher authentication** | Are TLS, artifact signatures, or trusted verification channels available? | Never rely merely on plausible filenames or URLs. |
| **Integrity** | Are SHA-256 checksums delivered from a **trusted source** with anti-tamper manifests? | Verify artifacts before use; evaluate signatures/authentication separately. |
| **Freshness** | Release date and latest update timestamp? | Store `source_version`, `published_at`, `imported_at`; monitor lag. |
| **Coverage** | Which password patterns are covered? Any duplicates, gaps, or abnormal counts? | Inspect statistics and representative test vectors. |
| **Operational reliability** | APIs, quotas, distribution, SLAs, data retractions? | Design bounded fallbacks and rollbacks. |

### Integrity is not authenticity

Checking `SHA256(downloaded_file) == expected_checksum` only proves the file matches **that checksum**. If an attacker can modify **both the file and checksum on an unauthenticated source**, checksum verification adds little value.

Obtain checksums/manifests through authenticated channels or verify publisher digital signatures, safeguard trusted keys, and block unintended version rollbacks. **TLS protects transport**, yet does not prove content from a compromised publisher is sound. Pair it with semantic checks, testing, and anomaly monitoring.

## 8. Controlled offline corpus update pipeline

A pipeline can separate stages as follows:

```mermaid
flowchart TD
    A["Approved breach source"] --> B["Download to isolated staging area"]
    B --> C["Authenticate source/manifest, verify checksum"]
    C --> D{"Valid source and intact artifact?"}
    D -- "No" --> X["Quarantine, alert, do not publish"]
    D -- "Yes" --> E["Parse, check schema, normalize format"]
    E --> F["Deduplicate, count, checksum, and test vectors"]
    F --> G{"Meets quality criteria?"}
    G -- "No" --> X
    G -- "Yes" --> H["Build new version index/snapshot"]
    H --> I["Canary / load test / compatibility checks"]
    I --> J{"Passes release gate?"}
    J -- "No" --> X
    J -- "Yes" --> K["Atomic switch of active version"]
    K --> L["Monitor metrics, roll back if needed"]
```

### Stage 1 — Staging ingestion

- Download only from approved endpoints/artifacts; never crawl leak forums or download unvetted plaintext dumps.
- Stage files in restricted-access locations without touching the live production index.
- Enforce file size, file count, bandwidth, and timeout limits; lock down redirects/hostnames against unexpected sources.
- Record source metadata and timestamps at the **dataset level**; never log candidate user passwords.

### Stage 2 — Authentication and format validation

- Verify signatures/manifests if supported; compare SHA-256 checksums against authenticated expectations.
- Enforce exact format: for **SHA-1 hex** sources, every valid digest is 40 `0-9A-F` characters. Some add `:count`; parse non-negative integers within reasonable bounds.
- Guard against BOM, CRLF, blank lines, corrupted rows, encoding errors, truncation, and duplicates. Never silently drop massive numbers of invalid lines so an update “succeeds” with most data missing.
- If a publisher changes schemas before parsers update, **quarantine** rather than guessing column meanings.

### Stage 3 — Normalization and deduplication

Normalize **digest representation** (uppercase hex, field splitting, ordering) **without altering user passwords** via trimming/lowercasing at lookup time. Different Unicode encodings of a password yield different digests; encoding rules must align with the source and hashing policy.

If multiple sources share digests, define count aggregation rules:

- For **block-if-present** policies, set membership suffices; counts need not be summed for blocking decisions.
- If retaining counts for statistics, never sum overlapping sources and claim that sum represents unique compromised passwords/accounts—providers may aggregate overlapping leaks.
- Log batch-level count/duplicate/quality stats to spot source anomalies.

### Stage 4 — Testing and publishing

Build an **immutable snapshot** tagged with internal ID, source version, checksum, valid record count, and publish date. Verify with test vectors and controlled registration/change flows. Then switch the `active_version` pointer atomically; **never overwrite data actively read by concurrent requests**.

Retain known-good snapshots for a bounded window to **roll back** if a new release fails. Never automatically roll back to an older source known to be untrustworthy if publisher/artifact compromise is detected; invoke dedicated incident procedures instead.

## 9. Python example: validating an offline SHA-1 release

This example handles **synthetic, already-downloaded, authorized digest lists**. It makes no network requests, touches no dump plaintext, accesses no user data, and does not replace verifying **publisher signatures**.

```python
import hashlib
import re

SHA1_HEX = re.compile(r"\A[0-9A-F]{40}\Z")


class CorpusFormatError(ValueError):
    pass


def parse_corpus_lines(lines: list[str]) -> dict[str, int]:
    if type(lines) is not list or len(lines) > 100_000:
        raise CorpusFormatError("batch_too_large_for_demo")

    result: dict[str, int] = {}
    for raw in lines:
        if type(raw) is not str or len(raw) > 80:
            raise CorpusFormatError("invalid_line_size")
        parts = raw.strip().split(":", 1)
        if len(parts) not in (1, 2):
            raise CorpusFormatError("invalid_line")

        digest = parts[0].upper()
        if SHA1_HEX.fullmatch(digest) is None:
            raise CorpusFormatError("invalid_digest")

        count = 1
        if len(parts) == 2:
            text = parts[1]
            if not text.isascii() or not text.isdecimal():
                raise CorpusFormatError("invalid_count")
            count = int(text)
            if not 0 <= count <= 10**12:
                raise CorpusFormatError("invalid_count_range")

        if digest in result:
            raise CorpusFormatError("duplicate_digest")
        result[digest] = count
    return result


def candidate_in_offline_corpus(password: str, index: dict[str, int]) -> bool:
    if type(password) is not str:
        raise TypeError("invalid_password_type")
    # Never store SHA-1(candidate) per user; transient lookup only.
    key = hashlib.sha1(password.encode("utf-8", "strict")).hexdigest().upper()
    return index.get(key, 0) > 0


# Use synthetic tokens for tests, never customer passwords.
known_demo = "not-a-real-user-password-for-testing"
known_digest = hashlib.sha1(known_demo.encode("utf-8")).hexdigest().upper()
snapshot = parse_corpus_lines([f"{known_digest}:2"])
assert candidate_in_offline_corpus(known_demo, snapshot)
assert not candidate_in_offline_corpus("another-demo-only-input", snapshot)
```

**Important limitation:** `list[str]` and `dict` here fit **small learning batches** only. Real corpora are huge and require streaming parsers, external sorting/indexing/databases, or benchmarked data structures. Never allocate unbounded datasets inside registration requests. For Bloom filters, account for **false positives** and exact-index confirmation policies before rejecting candidates.

This parser allows `count=0` for padded/special-format rows; membership checks treat only `count > 0` as a match. For real offline sources, `count=0`/duplicate rules must obey the **publisher's format contract**; never assume every file follows identical conventions.

### Artifact checksum verification

This snippet demonstrates the technical step **after authenticating the source supplying the expected digest**. Never pull an expected digest from an unprotected file sitting beside an artifact and treat that as source authentication:

```python
import hashlib


def artifact_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_staged_artifact(path: str, trusted_sha256_hex: str) -> None:
    actual = artifact_sha256(path)
    if actual.lower() != trusted_sha256_hex.lower():
        raise ValueError("artifact_integrity_mismatch")
```

**Do not use this example to download arbitrary URLs or validate digital signatures.** Source/URL/download controls and manifest/signature verification are separate responsibilities executed beforehand. Real implementations must also validate `trusted_sha256_hex` length/hex format, file size bounds, path traversal defenses, and staging directory permissions.

## 10. Snapshots, distribution, and atomic version switching

When multiple instances serve registration, an update must not leave one instance querying corpus v1 while another reads a half-written v2. **Different snapshot versions may temporarily coexist during rollouts**, provided each request reads **one consistent snapshot**.

Illustrative SQL design using an active-version control table:

```sql
-- Illustrative metadata tables; corpus entries live in a separate index.
CREATE TABLE breach_corpus_versions (
    version_id       TEXT PRIMARY KEY,
    source_id        TEXT NOT NULL,
    artifact_sha256  TEXT NOT NULL,
    record_count     BIGINT NOT NULL,
    imported_at      TIMESTAMPTZ NOT NULL,
    state            TEXT NOT NULL
);

CREATE TABLE breach_corpus_control (
    singleton_id   INTEGER PRIMARY KEY,
    active_version TEXT NOT NULL
);
```

Target sequence:

1. Load v2 into a **new versioned** table/index without altering v1 in place.
2. Verify v2 is complete, record counts and indexes are ready, and tests pass.
3. Run a transaction switching `active_version` from v1 to v2 using CAS or proper locking.
4. Each request reads active version **once** and queries against that version; never mix v1 and v2 mid-request.
5. Monitor mismatch rates, lookup errors, latency, and lagging instances.
6. When needed, flip the pointer back to a known-good version per rollback procedure; delete old versions only after rollback/retention windows expire.

```sql
-- Pseudocode: only after v2 is verified READY.
BEGIN;

UPDATE breach_corpus_control
SET active_version = :new_version
WHERE singleton_id = 1
  AND active_version = :expected_old_version;

-- Application must verify UPDATE affected exactly 1 row before COMMIT.
-- 0 rows: ROLLBACK and re-evaluate; never force.
COMMIT;
```

**Updating the pointer alone is insufficient** if v2 indexes are not yet loaded on worker nodes. Design readiness probes, replication, cache invalidation, and graceful old-version serving during node startups. For memory-mapped files, version filenames and swap handles atomically via synchronization rather than overwriting files actively read by other requests.

## 11. Policy when sources fail or go stale

A common bug looks like:

```text
try:
    breached = check_source(candidate)
except Exception:
    breached = False  # WRONG: "unable to check" is not "unbreached".
```

A lookup outcome should distinguish at least three states:

| Status | Meaning | Considered behavior |
| --- | --- | --- |
| **MATCH** | Password exists in current approved source. | Reject new candidate; give generic explanation and ask for another password. |
| **NO_MATCH** | Checked successfully and absent from active dataset. | Continue other policy checks; **never claim password is guaranteed safe**. |
| **UNAVAILABLE / INDETERMINATE** | Network failure, quota exhaustion, corrupted data, stale snapshot, timeout, or parser error. | Per policy, reject temporarily or fall back to approved snapshot/mechanism; log internal error. |

### Deciding between fail-closed, fail-open, and degraded mode

- **Creating/changing new passwords:** high-assurance policies can **temporarily reject** when sources cannot be queried. High-availability products may use the **most recent offline snapshot still meeting minimum freshness**. Never coerce source errors into `NO_MATCH` in code.
- **Logging in with an existing password:** if optional breach checking fails, do not unnecessarily lock out all legitimate users. Continue authenticating via password verifier/MFA, flag the check incomplete, and handle risk per policy.
- **When source compromise is evidenced:** halt rollout of suspected versions, run controlled rollbacks, preserve forensic trails, and review decisions made with that data.

Policies must be **approved prior to incidents**, especially in high-availability environments. Never introduce undocumented fallbacks or let API errors turn into silent bypasses.

## 12. Monitoring source freshness and quality

Never write candidate passwords to logs to “debug” a lookup. Useful dataset-level metrics:

| Metric / event | Purpose | Notes |
| --- | --- | --- |
| `breach_source_last_success_at` | Track most recent successful update. | Compare against approved staleness thresholds. |
| `source_published_at` / `active_version` | Identify which version is currently served. | Separate **publisher release date** from **system ingestion date**. |
| `artifact_checksum_verified` | Confirm integrity validation passed. | Does not replace signatures/source authentication. |
| `records_ingested`, `invalid_lines`, `duplicate_count` | Spot bad imports, missing data, or schema drift. | Never include passwords/plaintext in these events. |
| Aggregate `lookup_match_rate` | Detect sudden shifts after releases. | Never attach labels with candidate passwords, emails, or SHA-1s. |
| `lookup_error_rate`, `timeout_rate`, `latency_p95` | Monitor API/index health. | Back with SLOs, alerts, and fallbacks. |
| `corpus_rollout_version_by_instance` | Spot nodes serving stale snapshots. | Avoid unbounded cardinality in version tags. |

**Recommended operational practices:** assign owners, maintain runbooks, set staleness alerts, audit update schedules, investigate spikes in invalid lines, and rehearse rollbacks. Emit `update_succeeded` only **after the active version switch and readiness check**, not merely when a download returns HTTP 200.

### Human accountability and auditing

- Require review for changes to publishers, artifact sources, parsers, or verification keys.
- Document version and rationale for updates to blocking or retention policies.
- Maintain audit logs for **source administration actions**, excluding user passwords and full corpora.
- Periodically review access permissions across staging, caches, snapshots, and backups; limit third-party sharing.
- Maintain runbooks to revoke source keys, quarantine bad artifacts, and re-publish good versions without disabling authentication.

## 13. Common mistakes

| Mistake | Problem | Remedy |
| --- | --- | --- |
| Treating HTTP 200 or completed download as ready-to-use data. | File may be truncated, misformatted, stale, or unauthenticated. | Validate source, checksum/signature, parser, and quality before release. |
| Downloading plaintext from dumps without usage rights. | Creates a new sensitive secret store plus legal/security risk. | Use processed, licensed sources with clear provenance. |
| Relying solely on a checksum hosted beside the file on a compromised server. | Attacker can replace both. | Authenticate publisher/manifest; verify signatures via trusted channels. |
| Using SHA-1 to store user passwords because range APIs use SHA-1. | Weak passwords can be cracked offline extremely fast. | Use SHA-1 only for transient lookup; store passwords via salted password KDFs. |
| Comparing stored Argon2id hashes against a SHA-1 corpus. | Algorithms/salts/costs differ; cannot detect original passwords. | Check plaintext candidates **when validly supplied by users**. |
| Sending passwords or full SHA-1 digests externally instead of prefixes. | Leaks additional secret info. | Use privacy-reviewed APIs or an offline corpus. |
| Logging/caching `email -> sha1(password)`. | Builds an exploitable fast-fingerprint store. | Cache responses by prefix, never tied to accounts or passwords. |
| Defaulting parse errors to `NO_MATCH`. | Disables blocklist protection during source failures. | Return `INDETERMINATE` and enforce explicit fallback policies. |
| Updating the production index in place while loading data. | Requests can observe incomplete datasets. | Use staging, immutable snapshots, atomic switches, and rollbacks. |
| Checking only line counts without format/dedup validation. | Corrupt rows, duplicates, or missing buckets slip past. | Use test vectors, statistical distributions, parse error checks, and diffs against prior releases. |
| Treating breach occurrence counts as per-account compromise odds. | Aggregate counts carry no individual account meaning. | Interpret counts per source docs; block per policy. |
| Sending tokens or passwords to error trackers on API failures. | Opens new leak surfaces. | Log safe error codes, source/version, and request IDs. |
| Raising update cadence without staleness alerts. | Pipelines can silently stay broken for months. | Enforce freshness SLOs, metrics, and accountable owners. |

## 14. Practice scenarios

**Scenario A — Range API returns no response.** The endpoint times out and the function returns `False`; a user registers a password previously flagged as breached.

*Analysis:* `False` conflates `NO_MATCH` with `UNAVAILABLE`. Return a three-way status. On registration/password change, fall back to a backup snapshot or defer per policy; never silently treat unverified passwords as safe.

**Scenario B — Updated file has far fewer lines than usual.** Release v2 has only 20% of v1's line count, yet the checksum on the same download page matches and the job auto-publishes.

*Analysis:* Checksums alone do not prove data completeness or publisher health. Compare sizes, total records, parse error rates, test vectors, and provenance; quarantine anomalies and investigate before switching active versions.

**Scenario C — Migrating from API to offline corpus.** Ops uses published SHA-1 digests for internal lookups, yet also stores each user's password SHA-1 “for periodic reviews.”

*Analysis:* Storing unsalted per-user SHA-1 creates a fast verifier store increasing offline cracking risk if leaked. Screen candidates at registration/change or approved verification points; never store per-user SHA-1 digests.

**Scenario D — Multi-instance rollout.** One node serves v1 while another serves v2; some requests hit partially imported data.

*Analysis:* Each request must read a completed snapshot pinned to a clear version. Use staging, readiness checks, atomic active pointers, cache invalidation, and rollbacks when errors spike; never overwrite live indexes.

**Scenario E — New breach data contains a very common password.** Users set that password before the update; afterward, the system wants to scan all Argon2id hashes for matches.

*Analysis:* Salted Argon2id hashes cannot be turned into plaintext SHA-1s for comparison. Apply screening when candidates are validly supplied, act on account-compromise evidence, enforce MFA and other controls—never store plaintext for scanning.

**Scenario F — Source changes count format.** The parser expects `40-hex:count`, while the source switches to CSV with extra columns; the old parser silently skips every invalid row.

*Analysis:* Version schemas and reject structurally invalid imports while alerting on format changes; never treat an empty dataset as a successful update.

**Scenario G — Range provider fails while login succeeds.** The password verifier validates Argon2id, yet login-time breach lookup is unavailable.

*Analysis:* Do not break all legitimate logins by default if breach checking is supplemental; apply approved risk policies, mark the check uncompleted, and follow up appropriately. Never replace MFA/rate limits with breach API results.

### Pre-release testing matrix

| Test case | Desired outcome |
| --- | --- |
| Valid artifact from authenticated source with matching checksum | Passes integrity check to proceed to format/quality checks. |
| Artifact with bad checksum or invalid signature | Quarantined, previous active version retained, alert fired. |
| Digest line with wrong hex length/chars or unexpected BOM/CRLF | Detected by schema parser; data not silently dropped. |
| Excessive duplicates or sharp drop in record count | Quality check flags; blocked from auto-publishing outside thresholds. |
| `Count 0` in padded response | Not treated as a breached match. |
| Candidate with Unicode/whitespace | Consistent byte representation; no arbitrary mutation. |
| API timeout/429/5xx/response parse error | `UNAVAILABLE`, never returns `NO_MATCH`. |
| Prefix response cache past TTL | Controlled fetch/refresh or degraded policy applies. |
| Two concurrent update runs | CAS/locking ensures only one valid active version wins. |
| Node lacking the new index yet | Node does not serve partial snapshots; readiness/version pinning holds. |
| Rollback after v2 causes failures | Reverts to good snapshot per policy with full audit trail. |
| Logs/tracing/analytics | Free of plaintext passwords, full user lookup digests, or secrets. |
| Registration/change password match | Rejected per policy with guidance to pick another password. |
| Login with old hash after source updates | Does not pretend to recover plaintext from stored password hashes. |

## 15. Breach-source operations checklist

- [ ] Define the goal of **blocking breached passwords** and distinguish it from compromised-account intelligence.
- [ ] Select providers/datasets with clear provenance, lawful usage rights, and documented formats.
- [ ] Never ingest arbitrary plaintext leak dumps or build a user password archive for lookups.
- [ ] For range APIs, send only the specified prefix; never transmit raw passwords or full SHA-1s.
- [ ] Recognize that SHA-1 in **lookups** is not a password KDF for storing passwords.
- [ ] Store user passwords with salted, cost-configured Argon2id/scrypt/bcrypt/PBKDF2; never store extra per-account fast digests.
- [ ] Authenticate sources/manifests, verify signatures/checksums, and block unintended tampering/rollbacks.
- [ ] Validate formatting, duplicates, record counts, `count=0`, encoding, and completeness prior to publishing.
- [ ] Use staging, versioned indexes, canaries, atomic switches, and rollbacks.
- [ ] Define explicit cache TTLs, minimum freshness targets, retry/backoff, quotas, and timeouts.
- [ ] Distinguish `MATCH`, `NO_MATCH`, and `UNAVAILABLE` across code and product decisions.
- [ ] Monitor `last_success`, active version, parse errors, lookup latency, and stale-source alerts.
- [ ] Never log candidate passwords, request bodies, or user-linked full digests; restrict access to snapshots/caches.
- [ ] Test registration/password change/recovery/login, Unicode, API failures, and rollbacks with synthetic data.
- [ ] Conduct periodic policy reviews covering source retractions and publisher/artifact compromise response plans.

## 16. Summary

**Updating breach sources** is a **security data management process**, not simply downloading a new password list. You must know where the data comes from, whether you have rights to process it, whether integrity and authenticity are verified, whether parsers enforce formatting, whether new snapshots pass quality gates, and whether rollout/rollback keeps the system consistent.

When checking passwords, **not found** differs from **unable to check**, and **not found** never guarantees a password is safe. SHA-1 range lookup is strictly for **breach data matching**, never a substitute for Argon2id, bcrypt, scrypt, or PBKDF2 when storing passwords. A secure system combines **updated blocklists, properly salted and costed password KDFs, login protections, MFA, rate limiting, and incident management**.

### References

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — checking chosen passwords against lists of common/compromised values.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — credential-stuffing defenses, authentication protection, and password policies.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, Argon2id, bcrypt, scrypt, PBKDF2.
- Have I Been Pwned, [Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords) — range API, SHA-1 prefixes, suffix/count responses, and padding options.
- OWASP, [Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — cryptographic primitive usage and data management principles.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — preventing passwords and sensitive data from entering logs.
