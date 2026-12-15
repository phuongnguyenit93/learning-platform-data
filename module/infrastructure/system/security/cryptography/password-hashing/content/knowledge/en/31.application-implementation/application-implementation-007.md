# Dependency Update: Safely Upgrading Password Hashing Libraries in Applications

## 1. Why Are Dependency Updates Part of Password Security?

Suppose a learning platform stores passwords using Argon2id, with unique random salts per hash and a strong work factor. One day, the engineering team updates the password hashing library. Unit tests for new registrations stay green, yet many older accounts can no longer log in because the new release changed parameter validation, input length caps, or verification APIs. Operations rushes to roll back to the old version, even though that version has a security flaw.

This is not merely a "package upgrade glitch." **Cryptographic libraries are part of the password storage and verification protocol.** Changing a dependency can affect:

- Ability to **verify hashes stored years earlier**.
- Algorithms and parameters for **new hashes**: Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, encoding.
- Handling of **Unicode, overly long passwords**, corrupted hashes, and exceptions.
- **CPU/RAM cost**, performance under concurrent logins, and DoS exposure.
- **Supply-chain** safety: package origin, lockfiles, artifacts, native libraries, CVE patches.
- **Rolling deployment, rollback, and hash-upgrade** strategies across real accounts.

Within the **Application Implementation** chapter of **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, the **"Dependency update"** lesson focuses on changing these software components while upholding core security goals: storing and verifying passwords safely against offline guessing, distinguishing password hashing from reversible encryption, using salts properly, tuning computational cost, and maintaining secure login flows.

After this lesson, you will be able to:

1. Identify **direct and transitive dependencies** tied to password hashing and cryptographic providers.
2. Distinguish updating a **library**, updating **KDF parameters**, **migrating algorithms**, and **changing user passwords**.
3. Design **compatibility tests** against historical hashes, including Unicode, 72-byte bcrypt, and format versions.
4. Build a pipeline covering **provenance checks, lockfiles, SBOMs, advisories, load tests, and phased rollouts**.
5. Plan **rehash-on-login**, non-locking rollbacks, and post-release risk monitoring.

**Principle:** do not test only `hash(new_password)`. Deployment pipelines must preserve accurate **verification of legacy records** while protecting **new hashes** even across package, runtime, or provider changes.

## 2. Which Dependencies Affect Password Hashing?

Packages named `argon2`, `bcrypt`, or `password-hashing` are not the only ones that matter. Applications span multiple layers:

```mermaid
flowchart TD
    A["App registration / login / reset"] --> B["Password hashing adapter"]
    B --> C["Argon2id / bcrypt / scrypt / PBKDF2 library"]
    C --> D["Native crypto library or runtime provider"]
    D --> E["OS, CPU/RAM, and system libraries"]
    A --> F["HTTP framework, Unicode parser, session, rate limit"]
    A --> G["Database driver and verifier storage schema"]
    A --> H["KMS / pepper / secret manager (if used)"]
    A --> I["Build, package registry, lockfile, CI/CD"]
```

| Component | Examples | Risks when changed |
| --- | --- | --- |
| **Password hashing library** | `argon2-cffi`, `bcrypt`, scrypt/PBKDF2 libs | Changes in API, exceptions, default algorithm, input/parameter bounds |
| **Native bindings / bridge libraries** | `cffi`, `libargon2`, native code in wheels | ABI changes, CPU target differences, memory/error behavior |
| **Crypto provider / runtime** | OpenSSL, Python `hashlib`, Java JCE, Node `crypto` | Algorithm availability, FIPS mode, security policies, error codes |
| **Authentication framework** | Input converters, auth middleware | Ordering of normalization, lookup, verification, and MFA/step-up |
| **Database / ORM** | Column types, collations, migration tools | Truncated hash strings, mis-encoding, incompatible metadata reads |
| **KMS / pepper client** | Secret manager SDKs, HSM integration | Rotation, key caching, auth failures when provider is unavailable |
| **Build and artifacts** | Package managers, lockfiles, container images | Supply-chain compromise, dependency confusion, unreproducible builds |
| **Execution infrastructure** | Linux/Windows images, CPU arch, RAM limits | Throughput, OOMs, timeouts, and KDF concurrency caps |

**Direct dependencies** are libraries the app explicitly declares. **Transitive dependencies** are pulled in by other packages. **System dependencies** are libraries/providers installed in the runtime or OS image. An update that "never touches password code files" can still alter these layers.

### 2.1. Four Distinct Changes to Track Separately

| Change | Example | Requires user password? |
| --- | --- | --- |
| Library version update keeping algorithm and policy | Compatible `argon2-cffi` patch | Usually no password change; still requires verify tests |
| Raising **work factor** for new hashes | Raising Argon2id `m/t/p` or PBKDF2 iterations | Rehash requires a **verified candidate password**; never edit metadata alone |
| Migrating storage algorithm | bcrypt to Argon2id | Must verify via old algorithm, then hash anew from password or valid reset |
| Changing password due to breach or user choice | User sets a new passphrase | Must generate new hash with **fresh salt**; manage sessions/MFA per policy |

Running `pip install -U ...` does not upgrade existing stored hashes. **Hashes carry per-record work factors**; the new library must still verify historical records properly.

## 3. Detecting Update Needs and Scoping Risk

Updates may be triggered by CVEs, maintainer advisories, runtime compatibility bugs, FIPS mandates, end-of-life notices, or plans to raise Argon2id resource cost.

### 3.1. Triaging a Dependency Advisory

Not every "high severity" alert directly impacts password verification paths. Conversely, a medium CVSS flaw that permits bypassing verification can be a critical incident.

Ask:

1. Is the affected package **actually packaged in the production artifact**?
2. Does the affected version match the lockfile, container image, and running native library?
3. What are the exploitation prerequisites: arbitrary client input, database hash tampering, leaked secrets, local access, or an unused code path?
4. Is there a **patch, workaround, or temporary isolation control**?
5. Does the flaw affect **confidentiality/integrity**, **availability**, **verification correctness**, or **resource cost**?
6. Can the attack path be tested in staging using synthetic data without touching real accounts?
7. If native libraries or system OpenSSL are involved, does the Python/Node/Java package metadata reflect the actual binary executed at runtime?

**Never infer severity from package name alone.** Read official advisories and trace actual versions and code paths when planning. Also remember that **unmaintained/abandoned** packages can pose serious risks even without a published CVE.

### 3.2. Do Not Rely on a Single Advisory Feed

Useful sources include maintainer advisories, OSV/GitHub Security Advisories, CVE feeds, distro/runtime notices, and SCA tools. Scanners can yield false positives or miss undisclosed flaws. Combine **running software inventory, actual usage, and threat modeling**—never treat a "zero vulnerabilities" badge as complete security proof.

## 4. Protecting the Supply Chain During Upgrades

Upgrading is also when applications pull in new code. If a package is swapped or a build pipeline is hijacked, "patching a CVE" can inject malicious code directly onto the path receiving plaintext passwords.

### 4.1. Choosing the Right Package and Source

- Use the **official package name** from a trusted project/registry, watching for **typosquatting**.
- Verify repositories, maintainers, signatures/attestations where supported, and release history.
- Prefer maintained libraries with security policies, tests, and patches; never roll custom Argon2id/bcrypt implementations.
- Audit where dependencies download from at build time: public registries, internal mirrors, and **dependency confusion** exposure.
- Restrict CI/CD privileges; never let new install/build scripts read production peppers, tokens, secret managers, or environment credentials.

### 4.2. Version Pinning and Lockfiles

**Dependency manifests** state version constraints; **lockfiles** record exact resolved versions, dependency trees, and often artifact integrity hashes. When updating:

1. Edit the dependency manifest in a clearly explained pull request.
2. Regenerate the lockfile using the supported package manager and review **both manifest and lockfile**.
3. Keep production builds on **frozen/locked installs**, never downloading `latest` at runtime.
4. Pin containers/base images, native wheels/binaries, and runtimes cleanly; lockfiles alone do not pin OS dependencies.
5. Preserve artifact provenance and the ability to redeploy the **last known-good** release if needed.

Lockfiles improve cross-environment consistency, but **do not prove packages are benign**. Artifact hashes check downloaded content against the lockfile; they do not verify maintainer trustworthiness or bug-free code.

### 4.3. SBOMs and Traceability

A **SBOM** (*Software Bill of Materials*) lists artifact components and versions, essential when answering "which instances run the affected crypto provider version?" Generate, update, and link SBOMs to specific builds; development SBOMs can differ from production containers.

When deploying across regions or tenants, know **which versions run where**. You cannot evaluate backward compatibility safely during rolling releases without knowing every active version.

## 5. Compatibility Contract: Password Hash Data Outlives Package Versions

In practice, hashes may have been created years before a dependency upgrade. **Backward compatibility** must rest on actual stored formats and every historical version ever deployed.

### 5.1. Store Self-Describing Data

For Argon2id, an **illustrative** PHC string looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
```

This is a structural pattern, **not a valid hash for verification**. It carries algorithm variant, version, cost parameters, salt, and verifier. Bcrypt hash strings similarly embed version prefix, cost, salt, and output in bcrypt format.

PBKDF2 and scrypt called via low-level APIs lack a universal encoded format; applications must store **algorithm name, salt, iterations or `N/r/p`, digest length, and input policy**.

| Metadata | Role during upgrades | Mistakes to avoid |
| --- | --- | --- |
| `algorithm` / prefix | Picks the right verifier for historical hashes | Routing legacy bcrypt records through Argon2id |
| `algorithm_version` | Preserves format/variant compatibility | Stripping `$2b$` or `$argon2id$` prefixes |
| `salt` | Re-derives matching verifier | Generating a new salt during verification |
| `cost / m,t,p / N,r,p / iterations` | Verifies with historical parameters | Editing cost numbers in metadata without rehashing |
| `digest_length` / encoding | Preserves result size and encoding | Truncating DB columns and dropping bytes |
| `input_policy_version` | Unicode/UTF-8, raw/NFC, and byte rules | Silently changing normalization and breaking logins |
| `pepper_key_version`, if used | Selects proper policy secret | Retaining only the newest key and breaking old verifications |
| `created_at` / `hash_updated_at` | Auditing and tracking upgrade progress | Treating rehash as a user-initiated password change |

### 5.2. Never Use New Creation Defaults to Verify Old Hashes

A library upgrade may change **default hash-creation parameters**. That does not mean old hashes should be evaluated with the new defaults. **Verifiers** must read parameters from the stored hash; **new hashes** should use an explicit, load-tested application profile.

Wrong:

```python
# ANTI-PATTERN: re-hashes with a fresh salt and compares full strings.
new_hash = password_hasher.hash(candidate_password)
return new_hash == stored_hash
```

Right in principle:

```python
# Calls library verify API supporting historical formats.
return password_hasher.verify(stored_hash, candidate_password)
```

When verification fails, **do not loop through every conceivable algorithm, normalization, and cost**. Doing so widens accepted password equivalence classes, spikes CPU/RAM, and opens timing channels. Select verifiers strictly from **server-trusted metadata** and allowed formats.

## 6. Changes That Commonly Cause Regressions on Upgrade

| Change category | What can happen | Required test |
| --- | --- | --- |
| API | Renamed functions, keyword args, return types | Compile/import and integration tests |
| Exceptions | Wrong/corrupted hashes throw different exception types | Wrong password never causes HTTP 500; bad hashes handled safely |
| Argon2id defaults | Changed default memory/time/parallelism | Pin profile, measure RAM/latency, inspect new hashes |
| bcrypt input | Changed handling for inputs > 72 bytes | Regression tests for new signups and legacy verification |
| Unicode | Altered encoding, normalization, or preprocessing | Round-trip NFC/decomposed, emojis, whitespace |
| Native ABI | Wheel/library incompatible with OS/CPU | Smoke test inside exact target container/architecture |
| OpenSSL/FIPS | Provider/algorithm disabled or policy changed | Test on exact target runtime and configuration mode |
| Hash parsing | Stricter prefix or delimiter checks | Verify fixtures for every historical format |
| KMS/pepper | Changed SDK, retries, or key versioning | Test KMS outages, rotation, and no fail-open |
| Performance | Newer library spends different CPU/RAM at identical cost | Benchmark throughput, concurrency, p95/p99, peak RSS |
| Processing time | Missing-account path diverges in timing from hashed accounts | Controlled timing-leak and account-enumeration tests |
| Logging | Exceptions or debug logs include request payloads | Verify logs contain no passwords/OTPs/peppers/hashes |

### 6.1. Bcrypt: 72 Bytes Is a Byte Limit, Not Characters

Many traditional bcrypt implementations process at most the **first 72 bytes**; some library versions **silently truncate**, while others **raise errors** past that limit. An upgrade can turn legacy verification paths that previously accepted long passwords into `ValueError` failures or login lockouts.

Example:

```python
password = "🔒" * 19
assert len(password) == 19
assert len(password.encode("utf-8")) == 76
```

Safe design:

- For **new passwords** on bcrypt, validate byte length and **never silently truncate**; prefer Argon2id when long passphrases are desired.
- For **historical bcrypt hashes**, know the exact library version and input behavior used at creation. Keep a **controlled compatible verifier** during the transition window.
- Never guess across multiple truncations, NFC/NFKC, or SHA-256 pre-hashes before bcrypt just to let users "get in."
- Consider upgrading after successful verification or offering a safe reset for accounts that cannot migrate cleanly.

**Do not assume all bcrypt versions behave identically.** Read release notes for your specific library and language, and test with simulated production fixtures.

### 6.2. Argon2id: Library Defaults Are Not Policy

Do not let a package upgrade inadvertently multiply RAM usage across all new hashes or silently weaken them. `memory_cost`, `time_cost`, and `parallelism` should come from **vetted application configuration**.

If a library raises its defaults, that may reflect updated security advice—yet **changing work factors is a distinct operational and security decision** requiring load benchmarks and capacity planning.

### 6.3. PBKDF2, scrypt, and Crypto Providers

When using `hashlib.pbkdf2_hmac` or `hashlib.scrypt`, Python/OpenSSL/OS updates can affect algorithm availability, memory caps, exceptions, or speed. In Java, check `SecretKeyFactory`/JCE providers and password encoding formats. In Node.js, Node/OpenSSL releases impact `crypto` APIs.

Never run tests solely on developer machines: **test in images and configurations matching production**, especially with FIPS mode or differing cgroup RAM limits.

## 7. Building Compatibility Tests with Historical Hashes

This is the single most critical test suite in an auth dependency update: **a record created by an old version must verify accurately under the new version**.

### 7.1. Use Synthetic Fixtures, Never Real User Passwords

Build a controlled fixture corpus in test environments:

```text
fixture_id
algorithm + version
input_policy_version (raw_utf8, nfc_utf8, ...)
cost parameters / known library generation
stored_hash
synthetic_password (test fixtures only)
expected_verify_correct
expected_verify_wrong
```

Fixtures must span **every version ever deployed to production**, not just the current release. Generate them using approved test tooling and **synthetic** data—never copy real production hashes or passwords into repositories.

When storing test password–hash pairs, pick passwords **used on zero real accounts**. Label fixtures clearly so they are never mistaken for production data, and avoid printing fixture secrets in CI logs unnecessarily.

### 7.2. Minimum Test Matrix

| Fixture group | Verify match | Verify mismatch | What to observe |
| --- | --- | --- | --- |
| Argon2id with old profile | Yes | Yes | Reads historical `m,t,p` and salt properly |
| Argon2id current profile | Yes | Yes | Creates new hashes per explicit config, ignoring defaults |
| bcrypt with password < 72 bytes | Yes | Yes | Prefix, cost, Unicode |
| Legacy bcrypt with long inputs | Conditional per legacy policy | Yes | Truncation vs. exception differences in newer release |
| scrypt with old `N,r,p` | Yes | Yes | Memory limits and server-managed metadata |
| PBKDF2-HMAC-SHA256 old iterations | Yes | Yes | Salt, iteration count, and digest length |
| Unicode NFC/decomposed | Yes per input policy | Yes | Preserves historical policy compatibility |
| Whitespace and NUL | Yes if legacy allowed | Yes | No implicit `trim()` or C-string truncation |
| Corrupted/truncated/unknown hash | No | No | Never issues session; exceptions never bypass auth |
| Historical pepper key version | Yes if key still permitted | Yes | KMS outage handled safely |

Never "repair" a corrupted hash by skipping checks and issuing a session; reject safely, emit minimal internal events, and provide a valid user recovery path.

### 7.3. Assertions to Avoid

Never assert that two hashes generated from the same password are equal—**fresh salts** make strings differ. Never treat duplicate hash outputs as a passing condition.

Useful assertions include:

- `verify(stored_old_hash, correct_password)` succeeds.
- `verify(stored_old_hash, wrong_password)` fails.
- New hashes carry **current algorithm, salt, and cost**.
- `password_changed_at` does not change when merely rehashing the same password.
- Login flow never bypasses MFA, rate limits, or session policies.

## 8. Python Example: Pinning an Argon2id Profile and Testing Compatibility

This **illustrative snippet uses `argon2-cffi`**; it is not executed directly inside this lesson and does not replace benchmarking or QA. It generates synthetic fixtures and separates hashing from verification.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


# Illustrates an application-selected configuration only.
# Benchmark against production CPU/RAM and concurrency.
CURRENT_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB (~64 MiB per job).
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def create_new_argon2id_hash(new_password: str) -> str:
    # Before calling: password policy, compromised blocklist, and Unicode
    # normalization/encoding must be applied per application contract.
    return CURRENT_HASHER.hash(new_password)


def verify_existing_argon2id_hash(
    stored_hash: str, password_candidate: str
) -> bool:
    try:
        # Uses salt/cost from stored_hash; never creates a new salt on verify.
        return CURRENT_HASHER.verify(stored_hash, password_candidate)
    except (InvalidHashError, VerificationError):
        return False
```

Round-trip example:

```python
test_password = "Synthetic-Strong-Passphrase-For-Tests!🔒"
first = create_new_argon2id_hash(test_password)
second = create_new_argon2id_hash(test_password)

assert first != second               # Two random salts normally differ.
assert verify_existing_argon2id_hash(first, test_password)
assert verify_existing_argon2id_hash(second, test_password)
assert not verify_existing_argon2id_hash(first, "wrong-password")
```

When testing a package upgrade, **do not only generate fixtures with the new package and verify them with that same new package**. That tests current behavior, not backward compatibility. Save **synthetic fixtures created by historical versions** and verify them under the candidate upgrade.

### 8.1. Using `check_needs_rehash` Properly

`argon2-cffi PasswordHasher` exposes `check_needs_rehash(stored_hash)` to test whether a hash's parameters differ from the current profile. Yet a **parameter difference does not prove the current profile is stronger**. If configuration was mistakenly lowered, rehashing would silently **downgrade security**.

Reference login path:

```python
def verify_and_offer_rehash(
    stored_hash: str, candidate: str
) -> tuple[bool, str | None]:
    if not verify_existing_argon2id_hash(stored_hash, candidate):
        return False, None

    # Run only when current policy has been explicitly approved as appropriate;
    # never rely on new library defaults or client data.
    if CURRENT_HASHER.check_needs_rehash(stored_hash):
        return True, CURRENT_HASHER.hash(candidate)  # Fresh salt.
    return True, None
```

This only **proposes a new hash**, not a DB write. Production must:

1. Verify account/MFA/session and login policy requirements.
2. Check CPU/RAM budget before executing the second rehash computation.
3. Use **compare-and-swap / conditional updates** to avoid overwriting concurrent password changes or resets.
4. Preserve `password_changed_at` when merely rehashing the same password.
5. Handle records whose hash format is not on the allowlist.

### 8.2. Exceptions and API Changes Across Versions

Library versions can differ in exception types, typing, or input handling. Test suites must confirm:

```text
correct password   -> verify succeeds
wrong password     -> controlled authentication failure
malformed hash     -> controlled authentication failure + internal alert
unsupported format -> controlled failure / recovery, never bypass
resource limit     -> controlled rejection, no secret in error/log
```

Never catch all exceptions and grant access by default. System errors such as KMS outages or memory allocation failures **must never be treated as successful verification**; handle availability explicitly instead of silently swallowing errors.

## 9. Python Example: PBKDF2 Compatibility and Unicode Rules

To see why dependency updates involve more than a version string, consider PBKDF2 called directly. The app must store salt, iterations, and the exact rule turning Unicode into bytes.

```python
import hashlib
import hmac
import secrets
import unicodedata

PBKDF2_PROFILE = {
    "algorithm": "pbkdf2_hmac_sha256",
    "iterations": 600_000,  # Illustrative value; check real policy.
    "dklen": 32,
    "salt_bytes": 16,
    "input_policy": "nfc_utf8_v1",
}


def encode_for_password_kdf(password: str, policy: str) -> bytes:
    if policy == "nfc_utf8_v1":
        return unicodedata.normalize("NFC", password).encode("utf-8")
    if policy == "raw_utf8_v0":
        return password.encode("utf-8")
    raise ValueError("Unsupported input policy")


def pbkdf2_new_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(PBKDF2_PROFILE["salt_bytes"])
    prepared = encode_for_password_kdf(
        password, PBKDF2_PROFILE["input_policy"]
    )
    digest = hashlib.pbkdf2_hmac(
        "sha256", prepared, salt,
        PBKDF2_PROFILE["iterations"], dklen=PBKDF2_PROFILE["dklen"]
    )
    return {
        "algorithm": PBKDF2_PROFILE["algorithm"],
        "input_policy": PBKDF2_PROFILE["input_policy"],
        "iterations": PBKDF2_PROFILE["iterations"],
        "salt_hex": salt.hex(),
        "digest_hex": digest.hex(),
    }


def pbkdf2_verify_record(record: dict[str, object], password: str) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        if not 100_000 <= iterations <= 2_000_000:
            return False  # Floor and ceiling depend on real historical profiles.
        salt = bytes.fromhex(str(record["salt_hex"]))
        expected = bytes.fromhex(str(record["digest_hex"]))
        if len(salt) != 16 or len(expected) != 32:
            return False
        prepared = encode_for_password_kdf(
            password, str(record["input_policy"])
        )
        actual = hashlib.pbkdf2_hmac(
            "sha256", prepared, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

Example:

```python
legacy_text = "Cafe\u0301-For-Test"
record = pbkdf2_new_record(legacy_text)

assert pbkdf2_verify_record(record, "Caf\u00e9-For-Test")
assert not pbkdf2_verify_record(record, "Cafe-For-Test")
```

**Note:** this illustrates profiles, encoding, and metadata validation; it is not production-complete. Add password size limits, KDF quotas, transaction protection, input policies for other legacy hashes, MFA, and safe logging.

When upgrading dependencies or runtimes, accidentally flipping `raw_utf8_v0` to `nfc_utf8_v1` across **all old hashes** changes the set of accepted passwords. **Never mutate `input_policy` metadata to match new defaults.** Only create hashes under the new policy when users change/reset passwords or through an evaluated migration plan.

## 10. Rehashing and Migration: Upgrading a Library Does Not Upgrade Accounts

Long-lived applications often contain multiple hash types:

```text
User A: Argon2id with old m/t/p
User B: legacy bcrypt cost
User C: PBKDF2-HMAC-SHA256 old iterations
User D: scrypt old N/r/p

New app goal: create all new hashes under the current Argon2id profile.
```

The flow requires a **metadata-driven dispatcher**, not picking a single algorithm from one global setting.

```mermaid
flowchart TD
    A["POST /login: account + password"] --> B["Rate limit, input bounds, and KDF concurrency"]
    B --> C["Read hash + algorithm + input policy from DB"]
    C --> D{"Historical format allowed?"}
    D -->|No| E["Safe rejection / recovery path"]
    D -->|Yes| F["Verify using old algorithm, salt, cost, and encoding"]
    F --> G{"Password correct?"}
    G -->|No| H["Generic error; no session issued"]
    G -->|Yes| I["Account state, MFA/step-up, and risk policy"]
    I --> J{"Needs rehash per approved policy?"}
    J -->|No| K["Complete auth; appropriate session"]
    J -->|Yes| L["Rehash with fresh salt + current Argon2id profile"]
    L --> M["Conditional update, never overwrite password change"]
    M --> K
```

### 10.1. Cannot Rehash from an Old Hash Without the Password

Password hashing **is not decryptable encryption**. Given only an old bcrypt/PBKDF2 hash without the password, you cannot compute a new `Argon2id(password)` from that verifier. Practical options:

- **Rehash-on-login:** after verifying the user's submitted password.
- **Verified password change/reset:** for dormant accounts or obsolete formats that must be retired.
- **Keep legacy verification during a transition period**: monitor usage and set risk-based retirement dates.

Never log plaintext passwords "temporarily for migration." Never store passwords with reversible encryption to simplify future upgrades.

### 10.2. Conditional Updates to Prevent Races

Suppose:

1. Request A verifies the old password and starts computing a new Argon2id hash.
2. Request B completes a **password change** and writes the new password's hash.
3. Request A finishes and overwrites with the hash of the **old password**.

Without a concurrency check, request A resurrects the old password.

```sql
-- Pseudocode; exact syntax depends on the DBMS.
UPDATE accounts
SET password_hash = :rehash_result,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND password_hash = :old_hash
  AND credential_version = :expected_credential_version;
```

Consider the rehash successful only when the expected row count updates. **Never update `password_changed_at` or clear compromise flags** on a mere rehash. Password change/reset flows must increment `credential_version` and handle sessions accordingly.

### 10.3. Never Accidentally Lower Work Factors During Dependency Updates

`check_needs_rehash` flags **profile mismatch**, not whether the new profile is stronger. A new library version could ship a lower default that slips past tests, causing rehashing to **downgrade** thousands of hashes.

Policies must be **separately approved**, documenting current settings, rationale, benchmarks, and hardware conditions. Whenever parameters change, evaluate **both security and availability**—especially RAM usage for Argon2id/scrypt.

## 11. Post-Upgrade Benchmarking: CPU, RAM, Latency, and DoS Risk

Two library versions computing `m=65536, t=3, p=1` will not necessarily exhibit identical latency across every runtime, CPU, or binary. Benchmark **the exact artifact scheduled for deployment**.

### 11.1. Measurements Needed

| Metric | Why it matters |
| --- | --- |
| Verify latency p50/p95/p99 | Will users or timeouts be affected? |
| Peak resident memory / RSS | Could Argon2id/scrypt exceed memory limits? |
| CPU utilization and throughput | Concurrent login capacity after upgrade |
| Queue depth/timeouts/rejections | Is backpressure working? |
| Concurrent KDF count | Prevents DoS before exhausting RAM? |
| Wrong-password / exception rates | Any API regressions or legacy rejections? |
| Rehash duration and volume | Will rolling upgrades trigger load spikes? |
| MFA / login completion rate | Do valid passwords still proceed through MFA and sessions? |

### 11.2. Estimating Concurrent Memory

For example, if one Argon2id operation uses roughly **64 MiB working memory** and an instance allows up to **24 concurrent KDFs**:

```text
24 × 64 MiB = 1536 MiB ≈ 1.5 GiB
```

This is a rough lower bound; add overhead for the runtime, native library, web server, buffers, other tasks, and the allocator. **Never pick concurrency from this multiplication alone and deploy blindly**; measure inside containers under real limits, including rehashes.

An upgrade can increase resource usage even with an unchanged policy. If load exceeds limits, adjust **KDF quotas, admission control, bounded queues, capacity, or rollout pacing**—never silently lower hash parameters to "fix" CPU usage.

### 11.3. Rate Limiting and Dummy Verification

To reduce timing leaks/account enumeration, systems may run a **dummy verification** when an account does not exist. That incurs real KDF cost. After upgrading a dependency, if latency or RAM rises, bots probing unknown identifiers can overload servers.

Enforce multi-dimensional rate limits and concurrency caps **before** KDF execution. Never generate a fresh dummy hash per request, and never let dependency error handling make non-existent-account paths dramatically faster.

## 12. Phased Rollout, Rollback, and Two-Way Compatibility

Cryptographic library updates normally roll out across multiple instances. For a period, **old and new versions run side by side**. If the new version writes hashes with formats or parameters the old version **cannot verify**, users can log in on new instances yet fail on old ones.

### 12.1. Rolling Deploy Compatibility Matrix

| Scenario | Old version | New version | Requirement |
| --- | --- | --- | --- |
| Verify legacy hash | Must work per old rules | Must continue working | Test with historical fixtures |
| Verify hash created by new version | May lack support for new algorithm/format | Must work | Never enable writing new format until all readers support it |
| Rehash-on-login | May not know new profile | Can write new profile | Feature flag / compatibility gate |
| Application rollback | Old version must verify data written during upgrade | New version may have issued new verifiers | Verify rollback before enabling new writer |
| DB schema rollback | May lose new metadata | Requires complete metadata | Prefer additive / expand-contract schemas |

### 12.2. "Reader First, Writer Second" Rollout Process

1. **Assess new format:** can the old version read it? If not, plan a compatibility phase.
2. Deploy the new version with **capability to verify both old and new**, while **still writing under the old profile** initially when needed.
3. Confirm all instances and relevant workers run the compatible reader.
4. Enable new hash creation / rehashing via a **server-side feature flag** after QA and benchmarks.
5. Monitor error rates, login failures, rehashes, memory, MFA, and recovery.
6. Retire legacy verifiers only once zero accounts depend on them or valid reset paths exist, and rollback implications are approved.

Never run a mass migration "converting hashes" without user passwords. And **never** let a client-sent flag pick weak algorithms or bypass verification.

### 12.3. Rolling Back Code Does Not Roll Back Data

If the new package wrote Argon2id hashes while the old package only understands bcrypt, rolling back code will **lock out** newly registered or rehashed accounts. Rollbacks must account for **compatibility with already-written data**, not just container images.

A sound plan keeps the new verifier path inside a pre-prepared rollback build, or delays enabling the new writer until the rollback window passes safely. Never mass-downgrade newly written hashes back to weak algorithms just for rollback convenience without an explicit risk decision and safe controls.

## 13. Layered Verification Pipeline for Dependency Updates

Example workflow:

```mermaid
flowchart TD
    A["Receive update proposal / advisory"] --> B["Confirm package, version, and blast radius"]
    B --> C["Review source, lockfile, SBOM, changelog"]
    C --> D["Hermetic / frozen install build from trusted source"]
    D --> E["Static/security scan + artifact check"]
    E --> F["Test new API/hashes + historical hash fixtures"]
    F --> G["Test Unicode, 72-byte bcrypt, exceptions, MFA"]
    G --> H["Benchmark CPU/RAM, concurrency, latency, DoS"]
    H --> I{"Compatible and within guardrails?"}
    I -->|No| J["Hold on stable release, fix plan / blockers"]
    I -->|Yes| K["Canary + shadow metrics"]
    K --> L["Deploy compatible readers"]
    L --> M["Enable writer/rehash under control"]
    M --> N["Monitor, handle incidents, update SBOM/docs"]
```

### 13.1. Static Scans and Reviews Do Not Replace Behavioral Tests

Linters and unit tests can pass even when the app **cannot verify legacy hashes**. Conversely, compatibility tests can pass while the new package contains a vulnerability. Both test categories must **coexist**:

- **Supply-chain/security review:** package origin, advisories, license, SBOM, lockfile, registry, artifact provenance.
- **Behavioral/cryptographic review:** hash/verify, salt, cost, input policy, exceptions, pepper, timing, migration, sessions, MFA.
- **Operational review:** CPU/RAM, concurrency, load tests, canary, rollback, and runbooks.

### 13.2. Never Test Against Production Accounts

Never use real passwords to build fixtures. To measure legacy hash counts, query **password-free metadata** through authorized operational procedures; never copy password hashes or sensitive identifiers into CI or logs.

Test password hashing in staging using **synthetic** data. Never brute-force or fuzz-load production endpoints to see whether a library holds up.

## 14. Post-Release Observability: Spot Failures Before Users Call Support

Do not track only whether the package number bumped. Measure the **login path and hash state**:

| Metric | How to read it |
| --- | --- |
| `login_verify_success_rate` | Sudden drops may signal a regression, or bot/mistype surges |
| `login_verify_exception_rate` by algorithm/profile | Post-upgrade spike often indicates format incompatibility |
| `login_legacy_profile_distribution` | Shows remaining bcrypt/PBKDF2/old-cost hashes |
| `rehash_attempted/succeeded/conflicted` | Tracks migration progress and races |
| `argon2_verify_p95/p99` and RAM | Does the new library stay within guardrails? |
| `mfa_completion_rate` | Avoid confusing right password with completed login |
| `account_recovery_rate` | Spikes may show users locked out by verify bugs |
| `rate_limit_rejection_rate` | Avoid mistaking library failures for bot blocking |
| `app_version / crypto_lib_version` | Pinpoints failing canaries or instances |

Audit events may record **algorithm name, profile, library version, rule ID, and outcome**, yet **must never record passwords, reset tokens, TOTP codes, peppers, session cookies, or request bodies**. Password hashes are sensitive data that aid offline attacks; never publish full verifiers to broad metrics systems.

### 14.1. Separating Client Errors from System Failures

| Symptom | Do not jump to conclusions | Appropriate action |
| --- | --- | --- |
| More wrong passwords | New library is broken | Check bot origins, rate limits, and per-version breakdown |
| Corrupted hashes rise on new release | Users forgot passwords | Inspect parser, encoding, DB column, and compatibility |
| Slow verification | Attackers are definitely active | Compare KDF cost, library, CPU, RAM, rehash, and workload |
| MFA completions drop | Only a hash bug | Check session/IdP/MFA changes in the same deploy |
| Many accounts resetting passwords | Users chose weak passwords | Could stem from bcrypt/Unicode/pepper incompatibility |

### 14.2. Runbook When a Severe Regression Is Detected

1. **Halt rollout expansion**, disable the new writer/rehash via feature flag if safe without weakening security.
2. Isolate impact by version/algorithm/profile using **secret-free** logs and synthetic fixtures.
3. Before rolling back, confirm the target rollback release **verifies all formats already written**.
4. If a bypass or data compromise occurred, trigger incident response; evaluate active sessions, resets, and notifications.
5. Fix compatibility/deploy patches in staging, then canary again. Never "fix" by swallowing exceptions to issue sessions, disabling MFA, or arbitrarily lowering work factors.

## 15. Security of Registration, Login, Reset, and Password Change After Updates

Dependency updates must be tested **across the entire lifecycle**, not just the `hash` function:

| Flow | What to verify after update |
| --- | --- |
| **Registration** | Fresh CSPRNG salt, consistent password/Unicode policy, approved hash profile |
| **Login** | Accurate legacy hash verification, generic errors, no account enumeration, pre-KDF rate limit |
| **MFA/step-up** | Never issue full session on password match alone if MFA remains; narrow pre-auth scope |
| **Password change** | Reauthentication, new hash with fresh salt, session revocation per policy |
| **Password reset** | High-entropy, short-TTL, single-use token; new hash/salt after verification |
| **MFA recovery** | Never silently wipe MFA due to a password reset or library error |
| **Rehash-on-login** | After valid match, approved new config, conditional update |
| **Pepper/KMS** | Reads right key version, handles outages safely, never skips verification |

### 15.1. Account Enumeration During Upgrades

When a new library alters exception behavior, a corrupted-hash fault can make the backend return `500` for existing accounts while unknown identifiers return `401`. That creates an **enumeration channel** introduced by the dependency update.

Test responses/statuses/timing across existing vs. missing accounts and valid vs. corrupted hashes. Whole-endpoint timing need not be mathematically identical, but minimize exploitable gaps, use dummy verification where suitable, and apply **quotas to prevent DoS**.

### 15.2. Never Trade Strong Hashing Just to "Get Users Logged In Again"

If an update breaks legacy bcrypt for a set of long Unicode passwords, do not solve it by switching the entire app to `SHA256(password)` or disabling MFA. Maintain a controlled legacy verifier, provide safe resets, or restore historical input compatibility per past policy.

**Never accept client-computed hashes in place of passwords** unless the protocol was explicitly designed against replay: a hash otherwise becomes a password-equivalent secret.

## 16. Required Test Suite Before Approving a Dependency Update

| ID | Scenario | Expected result |
| --- | --- | --- |
| DU-01 | Create new Argon2id hash after update | Approved algorithm/profile, fresh salt per hash |
| DU-02 | Verify Argon2id hash created by old version | Right password succeeds, wrong password fails |
| DU-03 | Verify legacy bcrypt < 72 bytes | Prefix/cost/input policy remain compatible |
| DU-04 | Legacy bcrypt that previously accepted long passwords | Explicit compatibility plan; no unexpected account lockouts |
| DU-05 | Create new bcrypt password > 72 bytes | No silent truncation; clear rejection or suitable KDF |
| DU-06 | Verify old PBKDF2 iterations | Uses historical salt/cost, not new default iterations |
| DU-07 | Verify old scrypt `N/r/p` | No unexpected crypto provider or RAM-limit errors |
| DU-08 | Unicode NFC, decomposed, emojis, whitespace | Behavior matches each account's input policy |
| DU-09 | Malformed/truncated/unsupported hash | Safely rejected, no session, no internal errors leaked |
| DU-10 | Old pepper key version | Verifies accurately per policy and corresponding secret |
| DU-11 | KMS/pepper unavailable | No fail-open or skipping pepper |
| DU-12 | Hash same password twice | Hashes normally differ via salt; both verify cleanly |
| DU-13 | Wrong password | No rehash / no session |
| DU-14 | Rehash due to cost increase | After valid match, fresh salt, conditional update |
| DU-15 | Old rehash races with password change | Does not overwrite new password |
| DU-16 | Rehash is not a password change | Preserves `password_changed_at` |
| DU-17 | New hash from canary hits old instance | Verifies cleanly or new writer stays disabled |
| DU-18 | Rollback after new hashes exist | Rollback release still reads written formats |
| DU-19 | Verify API throws a new exception | Safe error mapping, no data-leaking `500` or bypass |
| DU-20 | Missing account vs. existing account with bad hash | No clear message/timing channel enumerating accounts |
| DU-21 | Bots send concurrent KDF requests | CPU/RAM quotas, queues, and rate limits keep load safe |
| DU-22 | Argon2id/scrypt benchmark in prod-like container | p95/p99, peak RSS, and throughput meet guardrails |
| DU-23 | Valid login with incomplete MFA | No full session issued |
| DU-24 | Password reset with valid token | Single-use token, new hash with fresh salt |
| DU-25 | New library rebuilt on different OS/arch | Fixtures and smoke tests pass |
| DU-26 | CI runs with lockfile | Reproducible/frozen install, verified dependency source |
| DU-27 | SBOM and advisory scan | Artifact inventoried and advisories triaged |
| DU-28 | Logs/tracing on verification error | Contain no password, verifier, pepper, token, or OTP |
| DU-29 | Update changes library default cost | Application's explicit server config remains enforced |
| DU-30 | Failover/rolling deploy across instances | Consistent verification outcomes everywhere |

### 16.1. `pytest` Sample for Key Behaviors

```python
def test_new_argon2id_hash_uses_fresh_salt():
    candidate = "Synthetic-Passphrase-A!🔒"
    a = create_new_argon2id_hash(candidate)
    b = create_new_argon2id_hash(candidate)
    assert a != b
    assert verify_existing_argon2id_hash(a, candidate)
    assert verify_existing_argon2id_hash(b, candidate)


def test_wrong_password_stays_wrong():
    stored = create_new_argon2id_hash("Synthetic-Passphrase-A!🔒")
    assert not verify_existing_argon2id_hash(stored, "wrong-password")


def test_pbkdf2_nfc_contract():
    record = pbkdf2_new_record("Cafe\u0301 test!")
    assert pbkdf2_verify_record(record, "Caf\u00e9 test!")
    assert not pbkdf2_verify_record(record, "Cafe test!")
```

These tests protect the current contract, yet **do not replace historical hash fixtures**. Add tests using synthetic data created under previously deployed versions, integration tests with DB/KMS/sessions, and load/rolling-rollback tests. Avoid running excessive heavy KDF operations in every quick build; split fast unit suites from controlled compatibility/performance pipelines.

## 17. Practical Scenario: Bcrypt Upgrade Breaks Logins

A service has this history:

1. Years ago it used bcrypt; the older library **silently truncated inputs after 72 bytes**.
2. Later, users were allowed to enter very long Unicode passphrases, while the UI **did not check UTF-8 byte length**.
3. The team upgraded the bcrypt package to patch a bug; the new version began **throwing errors on inputs over 72 bytes** instead of behaving as before.
4. Tests only created new passwords under 72 bytes and verified those same new hashes, so CI passed.
5. After release, a group of older accounts could not log in; support suggested "disabling bcrypt verification and letting them in via email OTP."

### Analysis

**Root cause:** the test suite lacked fixtures and a compatibility policy for legacy bcrypt inputs. Behavior changed at the intersection of **library × encoding × password policy**, not because users "mistyped."

**The suggestion to "skip verification and let users in via email" is unsafe** if email is not a sufficiently assured recovery channel and can bypass MFA. Never swap access-proof standards just to patch over a regression.

### Sound Resolution Plan

1. **Halt rollout expansion** and estimate affected accounts via safe metadata/logs.
2. Create synthetic fixtures reproducing the exact long-password hash behavior under the **old version**.
3. Evaluate and deploy a **narrowly scoped compatible legacy verifier** or an independently verified reset flow. Never reintroduce silent truncation into new hash creation.
4. Once legacy verification succeeds, **rehash to Argon2id** with current salt/cost, controlling any input-policy change and guarding against concurrent overwrites.
5. Ensure MFA, session controls, and rate limits stay enforced even along fallback branches.
6. Update CI with fixtures, 72-byte Unicode tests, and rolling-deployment/rollback matrices.
7. Only after enough accounts have migrated should legacy verifiers be scheduled for risk-based retirement.

### Discussion Questions

1. Why are unit tests that hash and immediately verify new passwords insufficient to prove a dependency upgrade is safe?
2. Since bcrypt hashes embed salt and cost, why can login errors still happen after upgrading the package?
3. Why are **72 bytes** different from 72 characters, especially with emojis?
4. Why can't old bcrypt hashes be converted to Argon2id using only the old hashes?
5. If the new version writes a format the old version cannot verify, is a code rollback still safe?
6. When `check_needs_rehash()` returns `True`, what must be verified before creating the new hash?
7. Why bound concurrent KDF executions even when using dummy verification for non-existent accounts?
8. Why must real users' password hashes never be committed as test fixtures?
9. If KMS/pepper fails after an update, why can't pepper be temporarily skipped?
10. Which metrics help detect compatibility regressions within the first minutes of a canary?

## 18. Dependency Update Implementation Checklist

- [ ] Identify direct/transitive dependencies, crypto providers, native libraries, and exact production runtimes.
- [ ] Read advisories, release notes, breaking changes, and package maintenance status.
- [ ] Verify registry origins, artifacts, lockfiles, and provenance; update the build SBOM.
- [ ] Use frozen/locked installs in CI/CD; never pull unpinned `latest` at runtime.
- [ ] Explicitly declare the application's **password hashing profile**, never relying on new defaults.
- [ ] Store algorithm, salt, work factor, input policy, and pepper version to verify historical hashes.
- [ ] Maintain **synthetic fixtures across all previously deployed versions**, using zero real user passwords.
- [ ] Test valid/wrong/malformed formats, Unicode, NUL, whitespace, 72-byte bcrypt, exceptions, and KMS failures.
- [ ] For Argon2id/scrypt, benchmark CPU, RAM, p95/p99 latency, and concurrency on a production-like image.
- [ ] Preserve rate limits, quota-bounded dummy verify, anti-enumeration, MFA, and sessions.
- [ ] Distinguish **dependency updates**, **rehashing**, **password changes**, and **pepper rotation**.
- [ ] Rehash only after valid verification, with new approved salt/cost and conditional updates.
- [ ] Never alter `password_changed_at` or clear compromise flags solely for a rehash.
- [ ] Verify **reader before writer**, dual-version rolling deploys, and rollback compatibility.
- [ ] Prepare canaries, server-side feature flags, metrics, alerts, and rollout-halt runbooks.
- [ ] Never log passwords, tokens, OTPs, peppers, or password hashes in test or production reports.
- [ ] Confirm registration, login, change/reset, and MFA recovery remain secure after the upgrade.

**Remember:** **updating a password hashing dependency is simultaneously a security, data, and operational change**. Updating libraries for security patches is essential, yet you must preserve verification of historical hashes, explicitly control algorithms/salts/costs/Unicode, guard against API and 72-byte bcrypt behavioral changes, measure KDF load, and protect package provenance. Roll out in phases with a compatibility/rollback matrix, rehash only after successful verification, and never sacrifice MFA, session security, or cryptographic rigor to work around regressions.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, salts, work factors, peppers, and algorithm/hash upgrades.
- OWASP, [Software Component Verification Standard](https://owasp.org/www-project-software-component-verification-standard/) — software component evaluation and dependency risk management.
- OWASP, [Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html) — provenance, dependency, and build controls.
- OpenSSF, [Scorecard](https://securityscorecards.dev/) — signals on open-source security practices; does not replace code review.
- OpenSSF, [SLSA](https://slsa.dev/) — build provenance and supply-chain integrity levels.
- OSV, [Open Source Vulnerabilities](https://osv.dev/) — advisory database for open-source dependencies.
- Python, [`argon2-cffi PasswordHasher` API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — verification, profiles, and `check_needs_rehash`.
- Python, [`bcrypt` package](https://pypi.org/project/bcrypt/) — release notes/version-specific behavior, especially bcrypt input limits.
- Python, [`hashlib` — PBKDF2 and scrypt](https://docs.python.org/3/library/hashlib.html) — APIs and runtime/provider dependencies.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id parameters, format, and memory-hardness considerations.
- IETF, [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt and cost parameters.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — managing authentication and storing memorized secrets at applicable assurance levels.
