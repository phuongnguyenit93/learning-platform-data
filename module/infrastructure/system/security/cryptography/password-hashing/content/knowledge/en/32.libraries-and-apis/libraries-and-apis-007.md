# Ensuring Password Hashing Libraries Remain Supported

## 1. What does "a supported library" mean?

When building a login system, developers often pick a package offering `hash()` and `verify()` functions. Being able to call those two functions today is **not enough** to claim the application can store and verify passwords securely for years to come.

A **supported library** must be evaluated across at least three dimensions:

1. **Software lifecycle support:** the project has maintainers, documentation, a security reporting channel, reliable releases, a bug-fix process, and updates when runtimes or operating systems change.
2. **Deployment environment support:** package versions, native libraries, CPU architectures, containers, OSes, runtimes, FIPS/compliance where applicable, and reliable behavior under real load.
3. **Stored data support:** code can accurately verify password verifiers created in earlier versions, understanding the algorithm, salt, work factor, format, and Unicode/byte behavior, while offering a safe upgrade path.

For example: an application upgrades an Argon2id library version and unintentionally loses the ability to read legacy verifier strings. The new package may compile and pass simple unit tests, yet **users are locked out of login**. Conversely, clinging to an unmaintained old package solely because "it reads the hashes" is also a risky decision.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, learners need to master storing and verifying passwords against offline guessing threats, distinguishing hashing from reversible encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, salting, cost tuning, hash upgrades, and login protection. The topic **Ensuring Password Hashing Libraries Remain Supported** turns those principles into **dependency choices that can be verified, upgraded, and operated over the long term**.

> **Core principle:** Never implement password KDFs from primitive hash functions yourself. Use vetted, actively maintained libraries/APIs suited to your environment; **test both new hashes and historical verifiers before upgrading**, rather than looking only at the latest release.

## 2. Dependency stack diagram of a password verification call

A verification operation relies on more components than a single import:

~~~mermaid
flowchart TD
    A["Application login/change/reset"] --> B["Password hashing adapter/API"]
    B --> C["Language package + runtime"]
    C --> D["Crypto library / native backend"]
    D --> E["CPU/OS/container/ABI"]
    B --> F["Verifier format, Unicode policy, salt, and cost"]
    F --> G["Historical credential database"]
    A --> H["Rate limits, MFA, sessions, telemetry"]
    C --> I["Dependency lock + SBOM + security advisories"]
~~~

A package that works in development can fail on deployment:

- Wheels or native modules exist for Windows, yet not for Linux **musl** or **ARM64** targets.
- CI builds and production containers ship **different native dependency versions**.
- A new framework release drops support for an older runtime version.
- A library still verifies bcrypt hashes, yet **changes behavior for passwords exceeding byte limits**, breaking legacy accounts.
- A new version writes a verifier format that an older rollback binary **cannot read**.
- The runtime includes the needed algorithm, yet the system must operate in a **regulated cryptographic mode** that the package alone does not satisfy.

Therefore, treat support as a **multi-layer contract**, not a single "maintained" badge on a repository.

## 3. Distinguishing a secure algorithm from a supported package

A well-designed algorithm does not automatically make every implementation sound:

| Dimension | Key question | Example risk |
| --- | --- | --- |
| **Algorithm design** | Does the KDF resist offline guessing and offer tunable cost parameters? | Using SHA-256 directly instead of a password KDF |
| **Implementation** | Is it tested with proper memory handling, RNG, parsing, and error handling? | Buffer bugs, faulty PHC parsing, swallowing verify errors |
| **API** | Are hash/verify/needs-rehash explicit? | Developers comparing hash strings manually with `==` |
| **Dependency lifecycle** | Is it maintained, patched for vulnerabilities, with trustworthy releases? | Abandoned package silently pulled into builds |
| **Platform support** | Does it run reliably on target runtime/OS/CPU? | Native build fails or falls back to a different backend |
| **Verifier compatibility** | Does it read old records without unsafe downgrades? | Changing storage format and locking out accounts |
| **Operations** | Are benchmarking, concurrency limits, and observability available? | Argon2id RAM exhaustion causing OOM under bot traffic |

**Never assume a "strong" algorithm name compensates for an unmaintained library.** Likewise, the latest library called via the wrong API, missing salts, or logging plaintext remains a broken deployment.

## 4. Library selection process before production adoption

A dependency acquisition/adoption decision can follow a structured checklist:

| Evaluation area | Questions to verify | Evidence to keep |
| --- | --- | --- |
| **Source and governance** | Who are the maintainers? Where is the official repo/package? What is the security reporting channel? | Source URL, maintainer policy, review record |
| **Runtime support** | Which Python/Node/Java/.NET versions, OSes, and CPU architectures are supported? | CI matrix and smoke-test results |
| **Maintenance** | Recent releases, issue and security responsiveness, end-of-life schedule? | Release history, advisories, support policy |
| **Cryptography** | Standard-compliant Argon2id/bcrypt/scrypt/PBKDF2 APIs and parameter validation? | API docs, code review, test vectors |
| **Salt generation** | CSPRNG, unique salt per hash creation, appropriate length? | Unit test creating two hashes from the same password |
| **Format** | Stores algorithm/salt/cost/version and verifies previously created hashes? | Round-trip tests with synthetic verifier corpus |
| **Errors and safety** | How are mismatch, malformed hash, OOM, and unsupported scheme reported? | Fault-injection tests, error mapping |
| **Upgrade compatibility** | Provides `needs_rehash` or cost inspection from records? Can it roll back? | Migration/rollback tests |
| **Supply chain** | Lockfiles, integrity hashes, SBOM, transitive deps, and provenance? | CI artifacts, dependency inventory |
| **Performance** | p95/p99, CPU/RAM, throughput under realistic load? | Benchmarks and load tests |
| **Compliance** | Do regulatory/FIPS or industry standards apply? Which implementation satisfies them? | Validation documentation for the applicable scope |

### Do not evaluate by stars or download counts alone

A heavily downloaded library may be old with few active maintainers; a quiet package may be stable with clear security response channels. **Lack of recent releases does not automatically prove abandonment**, just as frequent releases **do not automatically prove cryptographic quality**.

Examine maintainer activity, vulnerability disclosure instructions, support scope, test coverage, native dependencies, historical patches, and your organization's ability to respond if upstream stalls. **Supported status is a state verified continuously over time**, not a one-time stamp.

## 5. Comparing libraries/APIs for Argon2id, bcrypt, scrypt, and PBKDF2

This table identifies **what to ask when selecting an API**, not just ranking algorithms:

| KDF | Common API/implementation style | What to inspect when choosing a library |
| --- | --- | --- |
| **Argon2id** | High-level wrapper with hash, verify, and needs-rehash; often backed by native code | True **Argon2id** support, PHC format/param parsing, m/t/p bounds, maintained backend, buildability, and concurrent RAM usage |
| **bcrypt** | bcrypt package or framework password encoder | Support for legacy prefixes/versions needed, cost, **byte-based** long password handling, Unicode encoding, and version upgrade behavior |
| **scrypt** | Runtime crypto API or vetted package | Bounds on `N, r, p` and memory, salt/param storage format, provider/OS differences, and verify API |
| **PBKDF2-HMAC** | Runtime/crypto provider primitive or password encoder | Approved PRF, iterations, salt/derived-key lengths, constant-time comparison, encoded format, and compliance constraints |

**Argon2id** is generally the preferred candidate for new applications when environment and policy permit. **scrypt** also provides a memory-hard KDF; **bcrypt** is widespread in legacy systems and carries input-limit caveats; **PBKDF2-HMAC** remains relevant when compatibility or specific compliance/deployment rules require it. Cost values and usage scopes must stay aligned with organizationally approved guidance; **never treat illustrative numbers in lessons as universal standards**.

### Prefer high-level APIs over low-level primitives

A sound API typically follows this conceptual pattern:

~~~text
encoded_verifier = password_hasher.hash(password)
verified         = password_hasher.verify(encoded_verifier, password)
needs_upgrade    = password_hasher.check_needs_rehash(encoded_verifier)
~~~

High-level APIs auto-generate CSPRNG salts, embed metadata, and run proper verification logic. Primitives such as `hashlib.pbkdf2_hmac()` or `hashlib.scrypt()` remain valid, yet require the app to manage **salts, parameters, encoding, storage formats, digest comparison, and migrations**, enlarging the bug surface.

Never chain a few rounds of SHA-256 and call it "password hashing with a work factor." Password KDFs require proper, vetted implementations.

## 6. "Supported" must cover OS, CPU, and runtime

Password KDF libraries often rely on native code for performance and memory control. Test across:

| Layer | Examples of divergence | Verification approach |
| --- | --- | --- |
| **Runtime** | Python/Node/Java/.NET versions, removed APIs, or changed types | CI matrix, integration tests, and deprecation notices |
| **OS** | Windows/Linux/macOS; Linux glibc vs. musl | Build/install smoke tests on target images |
| **Architecture** | x86-64, ARM64, older CPUs, multi-arch containers | Benchmarks and real binary tests, not just cross-compilation |
| **Native libraries** | ABI, C/Rust library versions, linker, and libc | SBOM covering native components; module load tests |
| **Containers** | Distroless/slim images missing system shared libraries | Run verification inside production images in CI |
| **Crypto providers** | JCA, OpenSSL, or runtime-specific providers | Confirm PRF/algorithm support and environment config |
| **Compliance mode** | Providers or modules run inside FIPS boundaries | Verify the actual module/operation/config, not just package name |

### FIPS support is a concrete deployment question

Never claim **"PBKDF2 is FIPS-approved, so every PBKDF2 package is certified."** In FIPS-regulated environments, verify the exact **validated module/provider**, version, operating mode, and intended use under the applicable standard. An unvalidated library or different runtime configuration may fail compliance even with the same algorithm name.

Likewise, never equate "the package boots in a container" with "it has been security-tested on production's exact kernel, libc, and CPU revision."

## 7. Keeping salts, verifier formats, and algorithms consistent

A secure password hash requires enough metadata to verify stored records over time:

| Scheme | Typical format style | Required stored data |
| --- | --- | --- |
| **Argon2id** | PHC, e.g. `$argon2id$v=19$m=65536,t=3,p=1$...$...` | Scheme/version, m/t/p, salt, and tag |
| **bcrypt** | Modular crypt, typically `$2b$...` | Prefix/version, cost, salt, and hash; legacy variant behavior |
| **scrypt** | PHC or framework/app self-describing format | Scheme, N/r/p, salt, derived key, encoding/version |
| **PBKDF2-HMAC** | Framework/app-defined format | PRF, iterations, salt, derived-key length, encoding/version |

Never store **only the derived key** hoping current configuration explains every legacy parameter. As work factors rise over time, the application must still verify records created under previous costs.

### Store metadata without database corruption

- Use sufficiently wide columns, such as `VARCHAR(512)` or an appropriate text type after checking format and schema; **do not apply bcrypt's 60-character width to every scheme**.
- Never lowercase, trim, Unicode-normalize, or truncate PHC/modular-crypt strings.
- Ensure **byte-for-byte** round-tripping with proper collation/encoding; encoded hashes are typically ASCII yet must remain unaltered.
- Maintain an explicit schema version or scheme ID when supporting multiple verifier types.
- Bound sizes and parameters when reading verifiers so malformed records cannot cause overload.

Salts **do not need to be secret**, yet must be random and unique per new hash; pepper, if used, is a system secret managed separately from the DB. Never use a library change as an excuse to omit salts or lower costs.

## 8. Do not confuse package upgrades with algorithm/cost upgrades

Three distinct types of change require separate plans:

1. **Upgrading package while keeping format/cost:** aims to patch bugs and improve compatibility; verify APIs, exceptions, and behavior still match existing data.
2. **Upgrading work factor or algorithm:** changes how new verifiers are produced; requires CPU/RAM benchmarks, new formats, rehashing, and rollback planning.
3. **Changing input handling:** altering encoding, Unicode normalization, bcrypt prehashing, or pepper schemes; can change **password semantics**, requiring explicit preprocessing policy versions.

**Never re-hash a stored password by hashing the old encoded hash string** and treating that as a direct verifier for the user's password. Password KDFs are one-way; properly upgrading schemes requires the validly verified plaintext password or a reset flow.

### Backward compatibility does not mean accepting every format forever

An application may continue to **verify** legacy bcrypt during migration while **creating no new bcrypt hashes** once writer policy moves to Argon2id. Separate two allowlists:

~~~text
creation_allowed = [argon2id]
verification_allowed = [argon2id, bcrypt-legacy, scrypt-legacy, pbkdf2-legacy]
~~~

This list illustrates structure, not a mandate that every app support all four schemes. Permit only formats that **genuinely exist** and have been audited, with retirement timelines; never enable legacy verifiers "just in case."

## 9. Dependency version management and reproducible builds

A frequent risk is development, staging, and production installing "latest," resulting in divergent behavior after deployment.

**Management principles:**

- Use **version-pinned lockfiles/manifests** appropriate to the language's package manager.
- Track **transitive dependencies** and **native dependencies**, not only direct imports.
- Where available, enforce **integrity hashes, signatures/provenance, and trusted registries**.
- Build reproducible artifacts in CI rather than letting production resolve dependencies silently.
- Apply updates via pull requests/change records with CI, review, and phased rollouts—avoiding both "pin forever without patching" and "auto-update without testing."
- Record deployed library versions per node, container image digests, and policy revisions to investigate drift.

### Illustrative control manifest, not a real deployment file

~~~yaml
component: password-credential-service
runtime:
  language: python
  supported_versions:
    - "<runtime-version-approved>"
library:
  package: argon2-cffi
  version: "<version-reviewed-and-pinned>"
  upstream_security_contact: "<approved-advisory-channel>"
  native_backend_inventory_required: true
deployment:
  supported_targets:
    - linux-x86_64
    - linux-arm64
  image_digest: "<immutable-approved-digest>"
policy:
  preferred_scheme: argon2id
  encoded_format: phc
  verifier_compatibility_tests_required: true
  benchmark_required: true
  sbom_required: true
~~~

Values inside `<...>` are **descriptive placeholders to be filled by the organization**, not real versions. This manifest is a **documentation example** only. Never store passwords, peppers, tokens, or keys inside dependency control files.

### Is a lockfile enough to guarantee security?

**No.** A lockfile ensures the project installs a **known version** rather than an accidental one, yet that pinned version can still contain vulnerabilities or become unmaintained. Pair pinning with a **monitoring and upgrade schedule** rather than freezing dependencies indefinitely.

## 10. Supply-chain security: package sources, SBOMs, and vulnerabilities

Password hashing libraries are high-trust components: they process plaintext in memory and parse potentially tampered verifiers. A counterfeit/lookalike package (*typosquatting*) or compromised dependency can be worse than an ordinary logic bug.

A supply-chain program should check:

1. **Official package name and repository**; never install packages from unverified search results.
2. **Release channels and maintainers**; publisher accounts, build provenance, and security advisory channels.
3. **Artifact integrity/provenance** as supported by the ecosystem.
4. **SBOM** listing names, versions, direct/transitive dependencies, native libraries, and images.
5. **Advisories/CVE/OSV or equivalent vulnerability databases**; evaluate affected versions and exploitability conditions.
6. **Vulnerability response process**: alert owners, triage priority, patching, testing, rollout, and closure evidence.
7. **API behavior changes**: inspect release notes, deprecations, and migration guides alongside CVEs.
8. **CI/package-registry permissions**: protect release tokens, signing keys, and secret-manager credentials.

**A dependency scan reporting "zero CVEs" does not prove zero vulnerabilities.** Scanners may lack coverage, miss native components, or skip unconventional dependency paths. Scans are supporting evidence, not a substitute for testing and upstream monitoring.

### Why watch transitive dependencies?

A wrapper package may be a few lines calling a C/Rust library or OS crypto module. The wrapper may receive updates while the native backend lags behind, or vice versa. When advisories drop, identify **what actually loads into the process**, not just the source-code import name.

## 11. Checking maintenance status without relying on a single signal

"Actively supported" must be reassessed periodically. A simple rubric:

| Signal | Positive | Needs investigation |
| --- | --- | --- |
| **Security policy** | Clear reporting instructions and contact channel | Unclear who handles vulnerability reports |
| **Release notes** | Documents changes, compatibility, fixes, and migrations | New releases introduce undocumented breaking behavior |
| **Runtime matrix** | Explicitly documents supported language/OS versions | Deployed on end-of-life runtimes |
| **Tests/CI** | Multi-platform coverage with KDF/format tests | Tested on only one OS/architecture |
| **Issue handling** | Critical bugs receive responses and fixes | No plan for reproducible KDF bugs |
| **Dependency hygiene** | Tracks native dependencies and advisories | Unclear which crypto backend is actually used |
| **API stability** | Documents API and exception changes | Changes long-hash behavior, breaking legacy logins |
| **Organizational fallback** | Evaluated alternative package and migration plan | Relies on a single maintainer with no backup plan |

Avoid two extremes:

- "No release in a few months means it is definitely insecure."
- "The repository has thousands of stars, so it is definitely secure enough."

Instead, ask: **can necessary security changes be identified, fixed, and shipped to production reliably?** If the answer is unclear, log the risk and evaluate alternatives before an incident strikes.

## 12. Standardizing the API contract inside the application

Do not let every service invoke KDFs independently. A **credential adapter** isolates business logic from specific implementations.

~~~mermaid
flowchart LR
    R["Register/Change/Reset"] --> A["Credential Adapter"]
    L["Login/Auth"] --> A
    A --> P["Policy: new hash scheme + params"]
    A --> D["Dispatcher: verify allowed legacy formats"]
    P --> K["Supported KDF libraries"]
    D --> K
    A --> M["Result: match/mismatch/rehash/error"]
    M --> S["Credential store, CAS + session policy"]
~~~

Conceptual interface:

~~~text
create(password, current_policy) -> encoded_verifier
verify(password, encoded_verifier, record_policy) -> MATCH | MISMATCH | ERROR
needs_rehash(encoded_verifier, current_policy) -> bool
inspect(encoded_verifier) -> scheme/version/cost (bounded, non-secret metadata)
~~~

The contract should specify:

- **Versioned** Unicode/UTF-8 policy per credential if changed over time.
- Permitted scheme IDs/formats, upper cost bounds, and input/encoded-hash size limits.
- Which library **verifies** each legacy format.
- Distinct **mismatch** vs. **malformed verifier** vs. **dependency unavailable** outcomes.
- Rehashing **after successful verify**, without storing plaintext for deferred work.
- Never automatically falling back to SHA-256, trying every KDF, or lowering cost on verify failure.

**Maintaining cryptographic agility** does not mean letting attackers choose algorithms via request parameters. Schemes must come from **controlled records** and server-side policy.

## 13. Python example: high-level Argon2id API and `needs-rehash` checks

This example uses `argon2-cffi`; **no specific package version is hardcoded** so the lesson does not turn into an outdated install guide. Before real deployment, select a **supported version**, pin it via lockfile, and test on target platforms.

**Goal:** properly use hash/verify/needs-rehash APIs, classify exceptions, bound formats/costs before KDF execution, and never issue sessions solely from verify outcomes.

~~~python
# Package: argon2-cffi (choose a supported version, pin via lockfile).
from dataclasses import dataclass
from enum import Enum
import re

from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifierCorrupt(Exception):
    """Stored verifier malformed/unsupported/outside resource policy."""


class KdfFailure(Exception):
    """KDF did not finish reliably; MUST NOT authenticate."""


class VerificationOutcome(Enum):
    MISMATCH = "mismatch"
    MATCH = "match"
    MATCH_REHASH = "match_rehash"


@dataclass(frozen=True)
class StoredCredential:
    phc: str
    unicode_rule: str
    credential_version: int


# Demo only: benchmark/approve memory, iterations, lanes for deployment.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB in KiB units.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Minimal demo guard, NOT a complete/general-purpose PHC parser.
_PHC = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)


def check_record_before_verify(phc: str) -> None:
    if not isinstance(phc, str) or len(phc) > 512:
        raise VerifierCorrupt("unsupported-size")
    match = _PHC.fullmatch(phc)
    if match is None:
        raise VerifierCorrupt("unsupported-format")

    m, t, p = (int(part) for part in match.groups()[:3])
    salt_text, tag_text = match.groups()[3:]

    # Bounds only illustrate the need for a resource allowlist.
    # Production must cover legitimate legacy records as well.
    if (
        not 8192 <= m <= 262144
        or not 1 <= t <= 8
        or not 1 <= p <= 4
        or m < 8 * p
        or not 16 <= len(salt_text) <= 64
        or not 22 <= len(tag_text) <= 128
    ):
        raise VerifierCorrupt("unsupported-parameters")


def hash_new_password(effective_password: str) -> str:
    # Caller performs policy/denylist/size/Unicode validation first.
    try:
        return hasher.hash(effective_password)
    except HashingError as exc:
        raise KdfFailure("argon2id-hashing-failed") from exc


def verify_saved_password(
    effective_password: str, record: StoredCredential
) -> VerificationOutcome:
    # Caller applies the Unicode policy of this specific record.
    # Here effective_password is already prepared consistently.
    if record.unicode_rule != "nfc-utf8-v2":
        raise VerifierCorrupt("unsupported-unicode-policy")

    check_record_before_verify(record.phc)
    try:
        ok = hasher.verify(record.phc, effective_password)
    except VerifyMismatchError:
        return VerificationOutcome.MISMATCH
    except InvalidHashError as exc:
        raise VerifierCorrupt("library-invalid-hash") from exc
    except VerificationError as exc:
        raise KdfFailure("argon2id-verification-failed") from exc

    if not ok:
        return VerificationOutcome.MISMATCH
    try:
        needs_upgrade = hasher.check_needs_rehash(record.phc)
    except Exception as exc:
        # Outside boundary still refuses to issue a session from errors.
        raise KdfFailure("rehash-check-failed") from exc
    return (
        VerificationOutcome.MATCH_REHASH
        if needs_upgrade else VerificationOutcome.MATCH
    )


# Demo data ONLY; no production passwords or session issuing.
demo_password = "passphrase-demo-dung-cho-kiem-thu"
encoded = hash_new_password(demo_password)
record = StoredCredential(encoded, "nfc-utf8-v2", 1)

assert verify_saved_password(
    demo_password, record
) is VerificationOutcome.MATCH
assert verify_saved_password(
    "password-sai", record
) is VerificationOutcome.MISMATCH
assert encoded.startswith("$argon2id$")
~~~

### What the code achieves and its limitations

**Achieves:**

- Uses a high-level Argon2id library rather than hand-rolled cryptography.
- Hash creation auto-generates fresh salts and produces PHC strings with algorithm/parameters.
- Distinguishes wrong passwords from corrupt verifiers and KDF verification failures.
- Calls `check_needs_rehash()` **only after successful verification**.
- Includes an illustrative guard preventing unbounded encoded costs from allocating arbitrary RAM/CPU.

**Not yet production-ready:**

- The regex in the example **is not a general PHC parser**; never replace vetted codecs/validators with it. Handle string bounds and all format versions **actually stored**.
- This **is not a login service**: it lacks account lookups, rate limits, MFA, sessions, transactions, telemetry, infra error handling, and version management.
- The example assumes `nfc-utf8-v2` was applied by the caller and **does not implement normalization**. Systems must apply the record's rule consistently across hash/verify.
- `m/t/p` and field-length bounds only illustrate resource controls, **not standard parameters** for every environment.
- `MATCH` only means password match; callers must still verify account state, credential version, and MFA before issuing sessions.

**API support note:** `PasswordHasher.check_needs_rehash()` is library/version-dependent. Do not assume every wrapper in every language exposes it; if missing, safely parsed metadata can be compared against active policy under a reviewed design.

## 14. Work-factor metrics and limits must be re-benchmarked after every change

KDFs are deliberately resource-intensive. Upgrading a package can alter implementation/performance even when `m/t/p` stay unchanged—especially when native backends, CPU instruction sets, compiler flags, or thread pools change.

| KDF | Critical resources | What to measure |
| --- | --- | --- |
| **Argon2id** | RAM per `m`, passes `t`, parallelism `p` | Peak memory, p50/p95/p99, multiple concurrent verifications |
| **scrypt** | RAM and CPU per `N/r/p` | Memory caps, throughput, concurrency |
| **bcrypt** | CPU per cost and implementation | Verify latency, legacy costs, long password inputs |
| **PBKDF2-HMAC** | CPU per iterations and provider | PRF/iteration compatibility, p95/p99 |

For example, if one Argon2id call uses a **64 MiB** memory parameter and the server allows **12 concurrent calls**, nominal KDF memory alone is approximately:

\[
12\times64\ \text{MiB}=768\ \text{MiB}.
\]

Excluding process, web server, heap, DB driver, and queue overhead. Therefore:

1. **Benchmark on production images/containers** with the real native library.
2. Measure **valid verify, invalid verify, legacy-rehash logins**, and change/reset endpoints.
3. Cap concurrent KDFs with worker pools/semaphores and bounded queues.
4. Rate-limit across multiple dimensions **before the KDF** so dummy verifiers do not become a DoS surface.
5. Monitor p95/p99, CPU/RAM, OOMs, timeouts, throughput, and availability.

**Never lower cost or drop to direct SHA-256 to compensate for performance regressions after a library upgrade.** Adjust capacity/concurrency or pause new writers in a controlled way while keeping readers compatible.

## 15. Interoperability: verifying legacy hashes across multiple languages

A system might register users in Python, verify in Java, and reset passwords via a Go service. All components must agree on **input bytes, salt, work factor, and format**. Never assume library wrappers support all algorithms or version strings identically.

| Scenario | What to verify |
| --- | --- |
| **Argon2id PHC from Python, verified in another service** | Target library supports exact Argon2id version, params, and PHC encoding |
| **bcrypt prefixes `$2a$`, `$2b$`, or legacy variants** | Enable only genuinely needed variants; test byte handling and length limits |
| **scrypt from runtime APIs** | Identical `N/r/p`, salt, `dkLen`, and serialization format |
| **PBKDF2 across providers** | Identical HMAC/PRF, iterations, salt/dkLen, and password encoding |
| **Unicode passwords** | NFC/raw UTF-8/casing policy versioned and enforced consistently |
| **Database/ORM** | Never truncates, trims, or alters casing of encoded hashes |
| **Rollback** | Older binaries still read formats written by newer writers |

### Why testing "hash(password) equality" is wrong

Because every verifier generation uses a **random salt**, the same password yields **two different hash strings**. Proper tests verify:

- Same password, two new hashes → **normally differ** due to fresh salts.
- Hash created by version/implementation A → verified by version B with right password → succeeds.
- Verified with a different password → fails.
- Legacy costs/formats and special Unicode bytes → behave per policy.

Never force `hash(password)` to produce deterministic output in production to "make testing easier." Fixed-salt test vectors belong **strictly in tests**, clearly separated from production salt generation.

## 16. Compatibility test suite example: without relying on identical random hashes

A test suite should store **valid synthetic verifiers** created from test passwords, including legacy records the system genuinely still supports. Never use real user passwords as test fixtures.

~~~python
# Illustrative pytest structure; requires matching adapter and library environment.
def test_argon2id_round_trip():
    password = "passphrase-test-tieng-viet"
    encoded = hash_new_password(password)
    assert encoded.startswith("$argon2id$")
    assert verify_saved_password(
        password,
        StoredCredential(encoded, "nfc-utf8-v2", 1),
    ) in (
        VerificationOutcome.MATCH,
        VerificationOutcome.MATCH_REHASH,
    )


def test_fresh_salt_changes_encoded_verifier():
    password = "passphrase-test-tieng-viet"
    encoded_a = hash_new_password(password)
    encoded_b = hash_new_password(password)
    assert encoded_a != encoded_b
    assert verify_saved_password(
        password, StoredCredential(encoded_a, "nfc-utf8-v2", 1)
    ) is not VerificationOutcome.MISMATCH
    assert verify_saved_password(
        password, StoredCredential(encoded_b, "nfc-utf8-v2", 1)
    ) is not VerificationOutcome.MISMATCH


def test_malformed_record_never_authenticates():
    malformed = StoredCredential("not-phc", "nfc-utf8-v2", 1)
    try:
        verify_saved_password("anything", malformed)
    except VerifierCorrupt:
        pass
    else:
        raise AssertionError("Malformed verifier was accepted")


def test_wrong_password_returns_mismatch():
    encoded = hash_new_password("password-chi-dung-trong-test")
    result = verify_saved_password(
        "incorrect",
        StoredCredential(encoded, "nfc-utf8-v2", 1),
    )
    assert result is VerificationOutcome.MISMATCH
~~~

These tests **illustrate what to assert**, and were not executed while authoring this lesson. In real CI, add fixtures **generated by actual older versions**, plus rollback, OS/CPU matrix, Unicode input, and library exception-handling tests.

**Important:** Do not test only with hashes newly created by the new package. If both creation and verification run only on the new version, tests can pass while production fails to read older records.

## 17. Migration and rehashing when adopting a new library

A low-disruption strategy is **verify legacy, rehash when a valid password is provided, and then switch writers to the new scheme**. Control concurrency carefully:

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Login API
    participant C as Credential adapter
    participant D as Credential DB
    U->>A: Password over HTTPS
    A->>D: Read verifier + credential_version
    A->>C: Verify using stored scheme
    C-->>A: MATCH + needs_rehash
    A->>C: Hash valid password using new writer
    C-->>A: New verifier (fresh salt)
    A->>D: CAS: write hash if version still matches read
    D-->>A: Won or conflict
    A->>D: Re-check account/auth state
    A-->>U: Session only after full auth + MFA
~~~

### Why is CAS (*compare-and-swap*) necessary?

Suppose:

~~~text
T0: Login reads bcrypt verifier, credential_version = 12.
T1: A concurrent reset changes password and bumps credential_version = 13.
T2: Login finishes verifying old password, creates new Argon2id hash.
T3: An UPDATE without version checks resurrects the old password.
~~~

Illustrative SQL:

~~~sql
UPDATE accounts
SET password_hash = :new_encoded_verifier,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE id = :user_id
  AND credential_version = :observed_credential_version
  AND account_state = 'ACTIVE';
~~~

The application must inspect affected row counts. **0 rows** must never mean "retry writing from the old password"; the record changed and authoritative state must be re-read. After verification and prior to issuing a session, ensure **credential/version and account state remain valid**, even if the hash upgrade did not commit.

### Is rehashing the same as changing a password?

Not entirely:

- **Rehashing the same password after valid login** upgrades storage without changing the secret the user knows.
- **Changing/resetting a password** creates a new secret and normally requires revoking sessions/refresh tokens per policy.
- If the old password **was compromised**, merely rehashing with Argon2id does not make the attacker forget it; change/revoke the credential.

Never place plaintext passwords into background queues to "rehash later": queues, backups, and logs extend secret lifetime.

## 18. Avoiding rollback failures that lock out accounts

A safe rollout follows **expand – migrate – contract**:

1. **Expand readers:** deploy service versions capable of **verifying both old and new formats** on every node before writers emit new records.
2. **Canary writer:** begin creating new hashes on a small slice, watching verification errors, performance, and rollback readiness.
3. **Migrate:** opportunistic rehashing after valid logins; controlled resets where needed.
4. **Contract:** retire legacy readers only when no dependent records/systems remain and recovery paths are ready.

**Rollback principle:** if hashes have been written that older binaries cannot understand, rolling all code back to an old release can break user logins. A proper rollback may require **disabling the new writer while keeping the new reader**, or using a pre-tested compatible artifact.

Never roll back by lowering stored hash costs or asking users to revert to older passwords. Libraries must read metadata of issued verifiers; you cannot "decrypt" a hash to swap algorithms without the password.

## 19. API error handling: good support never means reckless fallback

Password hashing libraries can throw exceptions when:

- Password does not match.
- Encoded hash is malformed or uses an unsupported algorithm/version.
- Cost parameters fail or fall outside the allowlist.
- Input password has wrong type, bad encoding, or excessive size.
- KDF fails to allocate RAM/CPU or native backend fails to load.
- DB/secret manager is unavailable.

| Outcome | Safe action |
| --- | --- |
| Password **mismatch** | Deny login; generic response to unauthenticated caller |
| Account **not found** | Deny login; avoid revealing existence via HTTP status/timing |
| Hash **unsupported/malformed** | Fail closed; internal alert, recovery flow, never try SHA-256 |
| KDF **unavailable/OOM** | Fail closed, backpressure, and infrastructure monitoring |
| DB **timeout** | Never pretend account doesn't exist to issue sessions or create credentials |
| Rehash **conflict** | Do not overwrite; recheck version before auth decision |
| Hash creation **failure** | Never store plaintext or empty hash; never report account creation succeeded |

### Anti-examples to avoid

~~~python
# ANTI-EXAMPLE: DO NOT USE.
try:
    ok = hasher.verify(stored_hash, supplied_password)
except Exception:
    ok = True  # Insecure when KDF library fails!

# ANTI-EXAMPLE: DO NOT USE.
try:
    ok = verify_argon2id(stored_hash, supplied_password)
except Exception:
    ok = sha256(supplied_password) == stored_hash  # Wrong downgrade.
~~~

Rejection logic alone is not enough; **observe operational errors** via metrics/events free of plaintext, full hashes, peppers, tokens, or raw request bodies. In particular, never tell unverified callers "this account uses old bcrypt": differing messages cause **account enumeration**.

## 20. Unicode compatibility, input bytes, and bcrypt behavior

Upgrading a library can alter behavior at string/byte boundaries:

| Concern | Contract to lock down |
| --- | --- |
| **UTF-8 encoding** | How user strings convert to bytes prior to KDF |
| **NFC/NFD/NFKC** | Whether normalization applies, with versioned policy for legacy hashes |
| **Case/whitespace** | Never auto-lowercase, trim, or strip password diacritics |
| **Length** | Distinguish graphemes, code points, UTF-16 code units, UTF-8 bytes |
| **legacy bcrypt** | Historical ~**72-byte** limit in many implementations; versions may reject or behave differently |
| **Large inputs** | Reject explicitly prior to KDF; never truncate silently |

For instance, precomposed `"é"` takes **2 UTF-8 bytes**, while `"e" + U+0301` takes **3 UTF-8 bytes** even though they look identical. If the old library used raw UTF-8 while new code applies NFC, users may fail verification unless the creation-time policy is respected.

**Never use a package upgrade to silently alter Unicode policy.** If changes are necessary, version the rule, test legacy verifiers, and plan rehashing/resets.

## 21. Multi-language stacks or IdP/SSO

Not every application manages passwords directly:

- With **IdP/SSO**, identify **who owns** the verifiers and libraries/versions. Services consuming OIDC/SAML usually do not touch passwords, yet must enforce session and token controls.
- If a **local fallback password** exists, it must obey policies, denylists, and supported KDFs; never let fallbacks become backdoors.
- In **polyglot microservices**, centralize verification in an identity service with clear trust boundaries, or cross-test formats/bytes using approved vectors.
- For **mobile/offline clients**, never casually move password KDFs or peppers to the client just to "unify libraries"; distinguish client-side password protection from server-side authentication.
- A password digest sent from a browser as a bearer secret can be **replayed (pass-the-hash)** if the server accepts it instead of a password; do not invent custom login protocols to avoid server-side KDF libraries.

**Ensuring library support** can mean choosing a **supported identity provider API** rather than wiring crypto libraries into every service. Even then, verify authentication contracts, resets, MFA, sessions, and integration lifecycles.

## 22. Responding when upstream drops support or discloses a vulnerability

A playbook is needed whenever an active package or native dependency loses maintenance, receives an advisory, or nears end-of-life on the production runtime.

Response steps:

1. **Confirm the event:** which exact package/version/code path does the advisory affect? Does it impact the native backend?
2. **Determine scope:** affected apps/services, deployments, OS/CPU targets, image digests, legacy verifier counts, and privileges.
3. **Assess exploitability:** is the flaw memory safety, parsing, side-channel, RNG, supply-chain, or compatibility? What inputs does an attacker control?
4. **Immediate risk reduction:** throttle traffic, disable risky features, or tighten policy controls; **never break password hashing protections**.
5. **Choose remediation:** upgrade to a patched version, swap providers, migrate wrappers, or update the crypto adapter; if needed, establish a short-term approved internal patch plan.
6. **Run regression/security/performance tests:** especially on legacy verifiers, schemas, session flows, and multi-platform targets.
7. **Canary and observe:** monitor login failure/5xx rates, malformed errors, latency, RAM, and hash migration.
8. **Close the risk:** archive SBOMs, PRs, approvals, test evidence, released versions, and any remaining exceptions.

### Does a library bug always require resetting every password?

**Not automatically.** The decision depends on bug class and evidence:

- If the flaw only broke compatibility with a runtime update, fix deployment/verification; secrets may not be exposed.
- If the implementation **leaked plaintext passwords**, evaluate password resets and session revocations within scope.
- If RNG/salt/derivation failed or produced weak verifiers, evaluate offline guessing exposure and change/rehash strategies.
- If a pepper leaked, assess key management and DB compromise scope rather than merely updating the package.

**Rehashing the same password** never invalidates a plaintext password already known to an attacker.

## 23. Ownership, review cadence, and exception governance

A library that is "supported" at launch can lose support during an app's lifetime. Assign clear decision owners:

| Role | Illustrative responsibilities |
| --- | --- |
| **AppSec/Security** | Approve algorithms/APIs, threat models, advisories, and remediation requirements |
| **Identity/Backend** | Maintain crypto adapters, formats, versions, migrations, and regression tests |
| **Platform/SRE** | Runtime/OS/images, performance, memory, rollout/rollback, and telemetry |
| **Dependency owner** | Lockfiles/SBOMs, package upgrade schedule, transitive/native dependencies |
| **Risk/Compliance** | Exceptions and compliance requirements within actual scope |
| **Support/Product** | Recovery paths for impacted users, password-change UX |

A governance cadence can include periodic support-status audits, continuous or risk-cadenced advisory monitoring, and **re-evaluation upon runtime/OS upgrades**. Do not hardcode a universal patching SLA in a lesson; organizations must define SLAs by severity, exploitability, operational constraints, and regulations.

### Exceptions must have an expiration date

If a legacy system must temporarily retain an old bcrypt library during migration, document:

- Exact service scope and version.
- Risk, evidence why immediate upgrade is infeasible, and risk acceptor.
- Compensating controls (MFA, rate limits, isolation, monitoring; **never replaces password KDF**).
- Target runtime/upgrade milestone, migration plan, testing, and review date.
- Exit criteria and proof of dependency removal.

Never allow a "temporary unsupported exception" to live indefinitely with no accountable owner.

## 24. Production monitoring: is the library still behaving properly?

A build passing tests can still misbehave across multiple nodes or after provider updates. Collect **secret-free metrics**:

| Metric | Meaning |
| --- | --- |
| **Library/native backend version per node** | Detect version drift or unexpected container images |
| **Scheme/cost distribution** | Track how many legacy verifiers await migration |
| **Verify mismatch vs. malformed verifier** | Separate user typos from data/format errors |
| **KDF exceptions/OOMs** | Detect implementation errors or RAM saturation |
| **Hash creation failures** | Ensure no empty or partial credentials are written |
| **Needs-rehash and CAS success/failure** | Monitor migration progress and concurrency conflicts |
| **p50/p95/p99 hash/verify** | Watch performance across library upgrades |
| **CPU/RAM, KDF concurrency, queue wait** | Capacity and impact of Argon2id/scrypt |
| **401/429/503, MFA, and token replay** | Abuse signals on login flows |
| **Session revoke propagation** | Confirm password change/reset invalidates old sessions per policy |

**Never emit plaintext passwords, password bytes, full digests, peppers, reset/session tokens, or raw request bodies** into metrics, logs, or APM. Even encoded password verifiers are sensitive data requiring protection; for inventory, aggregate scheme/cost buckets per policy.

### Detecting divergence across nodes

If Node A runs the new package while Node B runs the old one, users may succeed or fail login depending on routing. Pause the rollout, inspect format readability on every binary, verify dependency versions, and inspect generated records; **never switch users to a weak scheme to work around errors**.

## 25. Practical scenario: replacing an Argon2id library across multiple services

Suppose a product has:

- A registration service creating Argon2id PHC strings.
- A login service verifying Argon2id and legacy bcrypt.
- A password-reset service also creating Argon2id hashes.
- Two different runtimes/container images with unsynchronized library versions.

The team wants to upgrade the library following an advisory while increasing the work factor.

### Error-prone approach

1. Edit only `requirements.txt` in the registration service.
2. Deploy the new writer before confirming old readers understand the format.
3. Skip RAM benchmarking, causing login OOMs under load.
4. Call SHA-256 as a "fallback" on verify failures.
5. Forget reset/change services; one endpoint keeps writing hashes under old settings.
6. Roll back old code, stranding newly created hashes as unreadable.

### Verified rollout approach

1. **Inventory** all libraries, runtimes, native backends, images, stored schemes, and register/login/change/reset paths.
2. **Assess the advisory**, confirming the supported target version and production impact.
3. **Standardize the crypto adapter**, separating the writer and legacy readers while blocking abnormal formats/costs.
4. **Lock dependencies** per service; include native dependencies in the SBOM.
5. **Compatibility test**: old-version hashes verified by the new build, and new-version hashes verified by rollback-capable readers.
6. **Deploy compatible readers first**, followed by the new writer behind a canary.
7. **Benchmark** new parameters under load, capping KDF concurrency and enforcing pre-KDF rate limits.
8. **Rehash** upon valid logins using CAS so concurrent resets are never overwritten.
9. **Monitor** KDF/DB errors, node versions, legacy counts, 401/5xx rates, session revocations, and user feedback.
10. **Close the change** with version evidence, test results, rollout logs, remaining exceptions, and a legacy-retirement plan.

**Completion criteria:** No endpoint writes verifiers using an out-of-policy library, every node can verify real in-scope records, zero fail-open/downgrade paths exist, and KDF resource usage stays within tested budgets.

## 26. Library support test matrix

Maintain automated tests and authorized environment checks using test passwords rather than real credential data:

| Test category | Scenario | Expected outcome |
| --- | --- | --- |
| **Package/runtime** | Install package on every supported OS/CPU/image | Module loads and hash/verify succeed |
| **Build reproducibility** | Rebuild image from lockfile and digest | Exact expected package and native backend |
| **Algorithm selection** | Create new hash via writer policy | Uses Argon2id or approved scheme |
| **Salt** | Hash same password twice | Encoded verifiers differ via random salts |
| **Legacy formats** | Verify verifiers created by older packages | Correct password passes; wrong password fails |
| **Cross-language** | One service creates, another verifies | Format/bytes/params match consistently |
| **Unicode** | NFC/NFD, emoji, whitespace, long inputs | Consistent policy; no silent truncation |
| **legacy bcrypt** | Passwords >72 bytes across versions | Matches known library/legacy behavior |
| **Malformed PHC** | Missing salt/hash, unknown prefix | Fails closed; no fallback |
| **Malicious cost** | `m/t/p` or `N/r/p` outside allowlist | Blocked prior to dangerous resource allocation |
| **Exceptions** | KDF throws, DB timeout, native backend missing | Never issues session; internal metric, safe public error |
| **Needs-rehash** | Old hash with lower cost than new policy | Verifies accurately, flags upgrade, uses fresh salt |
| **CAS conflict** | Login rehash concurrent with password reset | Newer credential not overwritten |
| **Rollback** | Binary rollback after new writer emitted hashes | Emitted format remains verifiable |
| **Load** | Many concurrent Argon2id/scrypt calls | Stays within memory budget with backpressure |
| **Enumeration** | Existing vs. nonexistent account, corrupt verifier | HTTP/status/429/timing avoids account disclosure per policy |
| **Log privacy** | Exceptions and requests containing test password markers | Markers never appear in logs/traces/APM |
| **Security advisory** | Simulate dependency flagged vulnerable | Pipeline alerts, identifies owner, triggers remediation |
| **Drift** | One node runs wrong package/backend version | Detected and halted/investigated |
| **Incident recovery** | Unsupported library cannot verify | Safe password reset workflow; support never knows plaintext |

### Test on production images, not only developer laptops

Especially for packages with native extensions, laptop tests are insufficient. CI must build and **run actual hash/verify operations** on committed target images and architectures. Mocking an adapter can pass even when the native binary fails to load in deployment.

## 27. Common misconceptions

**"If the package is on the registry, it is definitely still supported."** False. Check upstream maintenance, support scope, and compatibility with your runtime environment.

**"Using the latest version is always safest."** Insufficient. New versions can change APIs, encodings, or formats; pin, test, roll out carefully, and watch advisories.

**"A package with no recent releases is definitely dangerous."** Not necessarily; inspect security responsiveness, maintainer activity, and actual need for changes.

**"Argon2id is strong, so every Argon2id implementation is equally safe."** False. Implementation, API design, RNG, parsing, backends, and operational limits still require vetting.

**"A lockfile proves there are no vulnerabilities."** False. Lockfiles freeze versions; they neither patch nor detect bugs.

**"If it runs on Linux x86-64, it will definitely run on Alpine ARM64."** False. ABIs, native wheels, and CPU architectures differ.

**"FIPS depends solely on naming PBKDF2."** False. Verify the certified provider, module, version, and configuration within your compliance scope.

**"Upgrading the package automatically raises the cost of all old verifiers."** False. Old hashes keep their own parameters until verified and rehashed or reset.

**"If an old hash fails, just try direct SHA-256."** False. That is a dangerous downgrade; schemes must be explicitly managed.

**"Two hashes of the same password should be identical."** False. Per-hash random salts make verifiers differ.

**"Testing hash and verify with the new library version alone is enough."** False. Test **verifiers generated by old versions**, rollbacks, and polyglot systems.

**"Rolling back old code is always safe."** False. Older code may not parse formats written by the newer writer.

**"Rehashing the same password fixes a leaked password."** False. If an adversary knows the plaintext, change the secret and review session revocation.

**"Using `verify()` means you don't need to check costs inside hashes."** Not necessarily. Tampered records can demand RAM/CPU beyond policy; use a bounded parser/allowlist.

**"If the library errors, let users in temporarily to avoid an outage."** False. Never issue sessions when verification cannot complete reliably.

**"Supporting hashing means handling all Unicode inputs identically."** False. Encoding and normalization rules require explicit contracts and tests.

## 28. Checklist for ensuring password hashing libraries remain supported

- [ ] Assign an owner and service scope for password KDFs; never let individual endpoints pick packages ad hoc.
- [ ] Verify official package/repository, maintainers, security policy, and advisory channels.
- [ ] Confirm versions remain supported and compatible with production runtime/OS/CPU/containers.
- [ ] Record native backends, ABIs, transitive dependencies, and image digests in inventory/SBOMs.
- [ ] Use lockfiles/integrity checks for artifacts; update via CI, reviews, and observable rollouts.
- [ ] Monitor CVEs/advisories/deprecations and maintain replacement plans when upstream drops support.
- [ ] Choose high-level password hashing APIs generating fresh CSPRNG salts per verifier.
- [ ] Separate new writer schemes from allowlisted legacy verifier readers with retirement dates.
- [ ] Store algorithm/version/cost/salt/tag and Unicode policy needed to verify historical records.
- [ ] Ensure DB/ORM never truncates or alters encoding/casing of encoded hashes.
- [ ] Bound input size, format, and upper KDF costs before computation.
- [ ] Never fall back from failing KDFs to direct SHA-256; separate mismatches from KDF/data errors.
- [ ] Rate-limit before KDFs, bound concurrency, and benchmark CPU/RAM/p95/p99 on real images.
- [ ] Test new hashes, legacy record verification, wrong passwords, random salts, and `needs-rehash`.
- [ ] Test multi-language interoperability, Unicode, bcrypt 72-byte limits, and genuinely needed variants.
- [ ] Deploy compatible readers before new writers; prepare rollbacks that do not break logins.
- [ ] Rehash only after valid verification using CAS/versioning so concurrent changes/resets are never overwritten.
- [ ] Recheck account/MFA state before issuing sessions; password changes/resets enforce revocation.
- [ ] Run fault-injection tests for malformed hashes, OOMs, DB timeouts, missing native dependencies, rollbacks, and session-store failures.
- [ ] Never log plaintext passwords, full encoded verifiers, peppers, reset tokens, session/refresh tokens, or sensitive request bodies.
- [ ] Track metrics for package versions, legacy schemes/costs, rehashes, exceptions, 401/429/5xx responses, and resource usage.
- [ ] Maintain security playbooks for buggy/unsupported packages or backends; governance exceptions must have owners and expiration dates.

## 29. Self-check questions

1. **Does "a supported library" simply mean it can still be downloaded from a package registry?** No. Maintenance, security responsiveness, runtime/OS/CPU compatibility, and verifier compatibility must all be checked.
2. **Why can a new Argon2id version break older accounts?** API/format/encoding/behavior changes, or rollback binaries failing to parse newly stored records.
3. **What is the advantage of high-level hash/verify/needs-rehash APIs?** Reduces manual salt/metadata mistakes and establishes a controlled upgrade path, though validation and testing remain necessary.
4. **Can you fall back to direct SHA-256 if the Argon2id library fails?** No. That breaks offline guessing defense and creates a downgrade vulnerability.
5. **Why must costs be stored with the verifier?** Hashes created over time carry different parameters; verification must use the record's parameters.
6. **Does a lockfile eliminate the need to monitor CVEs?** No. It only pins a specific version; continuous monitoring and updates remain required.
7. **Should an SBOM include native backends?** Yes, whenever the package relies on native components; listing only wrappers hides vulnerable layers.
8. **Why is testing that two new hashes match wrong?** Random salts make two verifiers for the same password differ.
9. **When upgrading a library that introduces a new format, should readers or writers deploy first?** Readers capable of parsing the new format must deploy before writers emit new records.
10. **Why must verification mismatch and library errors be classified separately?** One is a normal login failure; the other requires failing closed and alerting operations.
11. **What happens if a post-login rehash overwrites a concurrent password reset?** The old password can be resurrected; use CAS/credential versions and recheck state before issuing a session.
12. **Why does "PBKDF2 exists in the runtime" not automatically prove FIPS compliance?** Compliance may bind to specific validated modules/providers and configurations, not just algorithm names.
13. **If a package loses support while millions of legacy verifiers remain, should those records be deleted immediately?** Never impulsively. Plan compatible readers, controlled migrations/recoveries, and risk reduction.
14. **How does concurrent KDF load affect library choice?** It drives RAM/CPU consumption and throughput limits; benchmark under concurrency, not single isolated requests.
15. **If a library bug exposed plaintext passwords, is updating the package alone enough?** No. Assess exposure scope, rotate/reset secrets, revoke tokens, and follow the incident playbook.

**Key takeaway:** **Ensuring a password hashing library remains supported** is a **continuous** practice, not picking a package once and forgetting it. Verify active upstream maintenance, package/native-backend and runtime fit, reproducible builds, supply-chain security, hash/verify and legacy-format tests, performance monitoring, migration/rollback readiness, and vulnerability response. Whether using Argon2id, bcrypt, scrypt, or PBKDF2, passwords remain protected only when the **algorithm, API, salt/cost parameters, stored records, and entire authentication flow** work safely together across every deployed software version.
