# KDF Dependencies When Implementing Password Hashing in Applications

> **Chapter:** Application Implementation
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understand how to store and verify passwords securely against offline guessing; distinguish password hashing from regular encryption; compare Argon2id, bcrypt, scrypt, and PBKDF2; use salts, tune cost, upgrade hashes, and protect login flows.
>
> **Objective:** Learn how to select, integrate, and manage **password KDF software dependencies** from source code to production: identify libraries and native bindings, lock versions and verify supply chains, test hash compatibility after upgrades, configure cost to fit resources, protect secrets, and deploy with safe rollback without locking users out.

## 1. What Is a KDF in Password Systems and Why Do Dependencies Matter?

A **KDF** (*Key Derivation Function*) is a family of algorithms that derive keys from input data. For passwords, an application needs **password hashing / password-based KDFs** designed to make every password guess resource-intensive.

Examples:

- **Argon2id:** combines memory and time cost, generally preferred for new systems when infrastructure and libraries are suitable.
- **scrypt:** memory-hard KDF with configurable memory and computation costs.
- **bcrypt:** password hashing with tunable cost, though it has input limits that must be clearly understood.
- **PBKDF2-HMAC:** primarily CPU-bound KDF with iteration counts; often found in legacy systems or environments with compliance constraints.

A password hasher is not merely a function in source code. When an application calls a package, the execution path can depend on the **runtime, binding library, C/Rust code, libc, CPU architecture, OS patches**, and stored hash-format verification logic.

~~~mermaid
flowchart TD
    A["Login / Register / Password Reset"] --> B["Password Hashing Adapter"]
    B --> C["KDF Library API"]
    C --> D["Runtime + direct/transitive dependencies"]
    D --> E["Native binding / crypto provider (if any)"]
    E --> F["OS, CPU, container image, and ABI"]
    B --> G["Hash format + parameter policy"]
    G --> H["Database PHC / bcrypt / PBKDF2 metadata"]
    B --> I["Rate limit + KDF concurrency budget"]
~~~

**If any layer fails**, the system may fail to start, reject valid passwords, throttle too slowly, lose support for older hashes, or load a dependency containing a security vulnerability.

Therefore, KDF dependency management is **part of authentication design and supply-chain risk governance**, not just running a package install command.

### Password KDFs Differ from HKDF and General-Purpose Hash Functions

| Category | Examples | Appropriate use |
| --- | --- | --- |
| Password hashing / password KDF | Argon2id, scrypt, bcrypt, PBKDF2-HMAC. | Store/verify passwords with salt and appropriate cost. |
| Fast hash | SHA-256, SHA-512. | Data digests, MAC inputs, certain high-entropy tokens; **never use standalone for password hashing**. |
| General-purpose KDF | HKDF. | Deriving keys from inputs that already have high entropy; **does not replace password hashing for human-chosen passwords**. |
| Reversible encryption | AES-GCM, ChaCha20-Poly1305. | Protecting data that must be decrypted; not for storing passwords when the server only needs verification. |

**Goal against offline guessing:** an attacker who obtains the hash database must spend significant CPU/RAM to test each candidate. **Goal against online guessing:** the backend still needs rate limiting, MFA, account throttling, and limits on concurrent KDF executions. The right dependency is a necessary condition, not a substitute for other controls.

## 2. Criteria for Choosing Dependencies

Choose the algorithm first, then choose a library with a **trustworthy implementation** for it. Never treat package popularity lists as automatic proof that a package is safe.

A library evaluation process should answer:

1. **Algorithm/variant:** does it truly support Argon2id, or only Argon2i/Argon2d? Does it support legacy bcrypt/scrypt/PBKDF2 formats that must be verified?
2. **Provenance and maintenance history:** maintainers, release history, security advisory responsiveness, documentation, and incident contactability.
3. **High-level API:** does it provide `hash()`/`verify()` and extract salt/cost from encoded hashes? Does it clearly signal invalid hashes?
4. **Storage format:** does it produce/read PHC strings or a well-documented format with complete metadata? Does it support safe upgrades/rehashing?
5. **Implementation security:** reviewed bindings, no weak randomness, no unintended password truncation, and appropriate comparison timing handling.
6. **Infrastructure compatibility:** Python/Node/Java/.NET/Go, Windows/Linux, glibc/musl, x86-64/ARM64, and FIPS if applicable.
7. **Operations:** bounded memory/CPU, blocking vs. async APIs, OOM detection, and concurrency tuning.
8. **Supply chain:** clear package distribution source, generated lockfiles/SBOM, and reviewed transitive dependencies.
9. **Replaceability:** if the package becomes unmaintained or a provider changes policy, can you switch libraries while still verifying stored hashes?

### Integration Options Comparison

| Language/Environment | Common integration path | Risks to control |
| --- | --- | --- |
| **Python** | High-level library such as argon2-cffi with its bindings; separate libraries for bcrypt/legacy. | CFFI/native wheels, Python version, and platform ABI; verify API after upgrades. |
| **Node.js** | Maintained Argon2 package or runtime crypto API for scrypt/PBKDF2. | Native addon ABI, prebuilt binaries, worker pool and blocking; lockfile/package source integrity. |
| **Java/JVM** | Reputable password hashing library or vetted provider; may involve native bridges. | JDK/provider, Argon2id implementation, encoding, provider mode, and compatibility. |
| **Go/Rust** | Ecosystem-reviewed packages, preferring standard APIs and clear sources. | Version/module integrity, crypto implementation, memory/input-length handling. |
| **Special compliance environments** | Provider/implementation **approved for the target configuration and scope**. | Seeing "PBKDF2" in a library **does not automatically prove** FIPS or certification compliance. |

This table is directional. Do not choose a package just because its name contains "argon2" or because it has high download counts. Always **verify documentation and actual supported versions** in your application.

### Prefer High-Level Libraries

When a library provides safe high-level functions:

~~~text
encoded_hash = password_hasher.hash(password)
ok = password_hasher.verify(encoded_hash, candidate)
~~~

use them instead of generating salts manually, calling core primitives, formatting parameters by hand, and comparing bytes manually. High-level APIs significantly reduce mistakes such as omitting salts, breaking formats, misusing parameters, or insecurely comparing digests.

Ensure **compatibility with formats from previous versions**, not just creating new hashes.

## 3. Direct, Transitive, and Native Binding Dependencies

A **direct dependency** is a package the application explicitly declares. A **transitive dependency** is a package pulled in by a direct dependency. For KDFs, there is also the **native implementation** underneath the runtime.

Conceptual dependency chain examples:

~~~text
Python application
  └─ argon2-cffi (high-level API)
       └─ argon2-cffi-bindings
            ├─ CFFI/runtime glue
            └─ packaged/distributed native Argon2 implementation

Node.js application
  └─ Argon2 library with native addon (package-dependent)
       ├─ JavaScript/TypeScript layer
       ├─ .node binding / native binary
       └─ underlying system libraries and ABI
~~~

Do not assume **every Argon2 library in every version** follows this exact layout; inspect the manifest, dependency tree, and distribution artifacts of the **specific version**.

### Real-World Native Dependency Failures

- **Works in dev, fails in container:** local Windows/macOS differs from a Linux production image using another runtime or libc.
- **glibc vs. musl:** native packages built for glibc may not run on Alpine/musl.
- **x86-64 vs. ARM64:** CI builds only one architecture while production runs ARM64 nodes.
- **Runtime ABI drift:** Node/Python version updated without rebuilding compatible native addons.
- **Missing prebuilt wheel/binary:** the package manager tries compiling from source in an image without a compiler/headers, or the pipeline downloads binaries from an uncontrolled origin.
- **Dynamic linking to system libraries:** changing the base image alters `libcrypto`/`libc` behavior or drops required shared libraries.
- **Package substitution:** typosquatting, wrong registry, dependency confusion in private registries, or unpinned dependencies.

**Conclusion:** Do not test verification logic only on a developer machine. Test on **the exact runtime and image being deployed**.

## 4. Version Pinning, Lockfiles, and Build Reproducibility

A package install command without pinned versions can pull **any arbitrary new release** on each build. For a password hasher, an unexpected update can alter APIs, default parameters, native binaries, or verification behavior.

### Separating Update Needs from Reproducibility

- **Pin/lock:** specify exact versions of direct and transitive dependencies in build artifacts.
- **Integrity check:** verify digests/signatures/provenance where possible to avoid downloading tampered artifacts.
- **Reproducible build:** identical source, lockfile, and controlled build environment yield verifiable matching artifacts; a lockfile **alone** does not guarantee identical system binaries.
- **Security update:** update regularly through a reviewed/tested process; **pinning does not mean freezing an outdated version forever**.
- **SBOM:** record the software and exact versions included in an image/release, including native/system packages when scanning supports them.

### Python Example: Hash-Locked Dependencies

A source manifest may declare the direct dependency:

~~~text
# requirements.in — illustrates input to a dependency-locking tool.
argon2-cffi
~~~

A **controlled** workflow using a tool such as `pip-tools`:

~~~bash
python -m pip install pip-tools
pip-compile --generate-hashes --output-file requirements.txt requirements.in
python -m pip install --require-hashes -r requirements.txt
~~~

**Explanation:**

- The locking tool resolves and records specific versions, transitive dependencies, and artifact hashes it supports.
- In CI/production, use the **reviewed and committed lockfile**—do not regenerate a new lockfile on every deploy.
- `pip-tools` itself and the build environment also require trusted versions/policies; the commands above illustrate the mechanism only.
- Python package hashes **do not pin native libraries outside Python packages**, OS versions, compilers, or base images. Those layers must be controlled separately.

Do not run uncontrolled **`pip install --upgrade`** directly on production servers. Prefer building new images, testing, and deploying via rollback-capable pipelines.

### Node.js: Locking the Dependency Tree and Immutable Installs

~~~bash
npm ci
npm ls
npm audit --omit=dev
~~~

**`npm ci`** requires a matching lockfile and installs the locked dependency tree cleanly. Review **`package-lock.json`** (or equivalent), registry settings, integrity metadata, and install scripts. **`npm audit`** only helps detect known advisories; it does not prove all dependencies are bug-free or uncompromised.

For native packages with install scripts, allowing arbitrary script execution inside CI environments holding credentials expands the attack surface. Restrict build privileges and secrets, control network egress, and verify downloaded binary origins. Do not blindly disable all lifecycle scripts if a package genuinely needs compilation; understand and govern the installation flow instead.

## 5. Dependency Policy and Software Supply Chain

A password hashing library operates right at the security boundary: if compromised with malicious code, it can read **plaintext passwords at hash/verify time**, before data ever becomes a one-way hash.

Therefore, the KDF supply chain must be evaluated seriously, beyond just CVEs in native libraries.

| Risk | Example | Appropriate control |
| --- | --- | --- |
| **Typosquatting** | Installing a lookalike package name. | Dependency allowlists and verifying name/namespace/source. |
| **Dependency confusion** | Public package shares a private package name. | Explicit registry/scope routing prioritizing controlled private resolution. |
| **Maintainer compromise** | A new release injects malware/credential exfiltration. | Version pinning, diff review, provenance, staged rollout, artifact monitoring. |
| **Untrusted native binary** | Install script downloads files outside the registry. | Checksum/signature verification if supported, isolated builds, egress controls. |
| **Vulnerable transitive dependency** | Bug in bindings, runtime, or platform library. | Dependency tree tracking, advisory scanners, controlled updates/testing. |
| **KDF default changes** | Update alters salt length, cost, or encoding. | Explicit policy declaration, regression tests, hash metadata inspection. |
| **Abandonment** | No more security patches or new runtime support. | Monitor maintenance health and prepare provider migration ahead of time. |
| **CI secret leaks** | Package install runs with access to production secrets. | Least privilege, separate build from deploy secrets, limit script privileges. |

### Checklist for Approving a New Package

1. Origin, package name, official repository, and documentation.
2. License and operational terms compatible with the organization.
3. Hash/verify APIs and actual supported algorithms/variants.
4. Maintenance status and vulnerability disclosure practices.
5. Dependencies, native code, and install scripts.
6. Wheels/binaries for target architectures and base images.
7. Testing against stored hashes and legacy formats.
8. RAM/CPU latency and concurrency bounding.
9. SBOM, update policy, and rollback capability.
10. Safeguards preventing **passwords, peppers, or hashes** from entering logs or telemetry.

Especially for cryptographic libraries, never write a **manual replacement** with a few lines of SHA-256 or XOR "until the package is fixed." If a dependency is broken or untrusted, fail closed on credential modification paths and follow a controlled remediation workflow.

## 6. Data Contracts Must Be Independent of the Package

Applications should clearly define the *inputs* and *outputs* of the password hashing layer rather than letting every controller call the library differently.

~~~text
PasswordHasher.hash(
    new_password,
    current_policy
) -> StoredPasswordCredential

PasswordHasher.verify(
    candidate_password,
    stored_credential
) -> VerificationResult

PasswordHasher.needs_upgrade(
    stored_credential,
    current_policy
) -> bool
~~~

A record should store:

- **scheme:** `argon2id`, `bcrypt`, `scrypt`, or `pbkdf2` via a managed identifier.
- **encoded_hash and metadata:** salt, cost, version/format per the supported encoding.
- **password_input_profile:** if Unicode/NFC/legacy rules or special encoding apply.
- **pepper_version:** only if using pepper; never store the pepper key itself.
- **credential_revision:** supports conditional updates and race prevention.
- **updated_at:** aids migration and auditing per policy.

Example Argon2id PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

This is an **illustrative structure**, not a valid encoded hash to copy into production.

**PHC includes `m`/`t`/`p` and salt**, so the verification library can use the **old record's parameters** even after the configuration for creating new hashes changes. Do not edit `m`/`t`/`p` inside a PHC string and assume the digest was upgraded.

With bcrypt, Modular Crypt Format typically embeds version/cost/salt/digest. With scrypt/PBKDF2, libraries may use custom formats; if storing metadata yourself, define an **unambiguous** contract for salt, `N`/`r`/`p`, PRF, iterations, digest length, and encoding.

### Do Not Confuse Library Version with Hash Version

| Version type | Example | Why keep separate? |
| --- | --- | --- |
| Package version | Specific `argon2-cffi` or provider release. | Identifies API/runtime/implementation at build time. |
| Algorithm version | `v=19` field in Argon2id PHC. | Identifies the algorithm/format specification used. |
| Password policy version | Argon2id with current `m`/`t`/`p`. | Governs parameters for **new hashes**. |
| Input profile version | `raw_utf8_v0` or `utf8_nfc_v1`. | Governs how Unicode passwords map to bytes. |
| Pepper version | Pepper key managed by KMS/secret manager. | Allows verifying old records during key rotation. |

A package update **does not mean** old password hashes are automatically rehashed, and swapping libraries does not necessarily alter the database format.

## 7. Python Practice: Argon2id Adapter and Rehash Checks

This example uses **`argon2-cffi`** as an application dependency. Parameters are illustrative configurations to understand the API; benchmark on your infrastructure and check your current library/standards guidance.

~~~python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class VerificationResult:
    valid: bool
    needs_rehash: bool


class StoredHashError(Exception):
    """Stored database hash/format cannot be verified."""


class Argon2idAdapter:
    def __init__(self):
        self._hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,  # KiB = 64 MiB.
            parallelism=1,
            salt_len=16,
            hash_len=32,
            type=Type.ID,
        )

    def hash_new_password(self, password: str) -> str:
        # Input/password policy validation must happen before calling.
        # Library generates CSPRNG salt and returns a PHC string.
        return self._hasher.hash(password)

    def verify(
        self, stored_phc: str, supplied_password: str
    ) -> VerificationResult:
        try:
            # Caution: the verifier may accept more Argon2 variants
            # than the creation config. Scheme/routing must be checked.
            valid = self._hasher.verify(stored_phc, supplied_password)
        except VerifyMismatchError:
            return VerificationResult(False, False)
        except (InvalidHashError, VerificationError) as exc:
            raise StoredHashError(
                "Stored password hash is invalid or unsupported"
            ) from exc

        if not valid:
            return VerificationResult(False, False)

        needs_rehash = self._hasher.check_needs_rehash(stored_phc)
        return VerificationResult(True, needs_rehash)
~~~

**Usage principles:**

- **`hash_new_password()`** takes only new passwords and generates a fresh salt. Never use `SHA-256(password)`, and never derive salts from user IDs or timestamps.
- **`verify()`** reads salt/cost from the PHC string and returns a result. Never compute a new hash with a different salt and compare the two strings.
- **`check_needs_rehash()`** indicates whether the encoded hash matches the adapter's current policy; checking it does not modify the database.
- If an older scheme/format is incompatible, a higher layer must dispatch to the right **legacy verifier** or fail closed; never guess across algorithms on untrusted data.
- Never log passwords, PHC hashes, or error details containing secrets. Corrupted-hash errors must trigger operational alerts and an appropriate recovery workflow.
- Enforce input limits, rate limiting, MFA, and KDF concurrency in the orchestration layer. The adapter alone cannot defend against all endpoint attacks.

### Upgrading After Successful Verification

A login workflow might look like:

~~~python
# DB/transaction integration pseudocode, not a standalone app.

credential = credential_repository.load(user_id)
adapter = Argon2idAdapter()

result = adapter.verify(credential.encoded_hash, password_input)
if not result.valid:
    reject_login()

if result.needs_rehash:
    # Must use the freshly verified password, not the old hash.
    upgraded = adapter.hash_new_password(password_input)

    updated = credential_repository.compare_and_swap_hash(
        user_id=user_id,
        expected_hash=credential.encoded_hash,
        expected_revision=credential.revision,
        new_hash=upgraded,
        scheme="argon2id",
    )
    if not updated:
        # Another change/reset occurred: do not overwrite.
        record_nonsecret_rehash_conflict()

# MFA, session policy, and account state are still thoroughly checked.
continue_authentication_flow()
~~~

**Important warning:** If other steps in the login flow could alter credentials, re-check user/credential state after a CAS conflict before issuing a session. Never issue a session from stale verification if a concurrent reset or revocation invalidated the credential between verification and session creation.

**Never upgrade by hashing an old encoded hash**; when no verified candidate password is available (e.g., inactive accounts), wait for the next login or use a reset workflow.

## 8. Other Languages: Built-In Runtime Dependencies Still Require Management

Some ecosystems provide scrypt/PBKDF2 via runtime crypto APIs, reducing **third-party packages** without eliminating dependencies: the runtime, crypto provider, and OS still require updates and testing.

Node.js example using `crypto.scrypt` (callback-based async API):

~~~javascript
const { randomBytes, scrypt, timingSafeEqual } = require("node:crypto");
const { promisify } = require("node:util");

const scryptAsync = promisify(scrypt);

// Illustrative parameters: must be benchmarked and aligned with policy.
const PARAMS = {
  N: 1 << 15,
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024
};
const KEY_LENGTH = 32;

async function createScryptCredential(password) {
  const salt = randomBytes(16);
  const derived = await scryptAsync(
    password, salt, KEY_LENGTH, PARAMS
  );
  // Return structured metadata so storage explicitly encodes version/params.
  return {
    scheme: "scrypt",
    N: PARAMS.N,
    r: PARAMS.r,
    p: PARAMS.p,
    salt: salt.toString("base64"),
    digest: derived.toString("base64"),
  };
}

async function verifyScryptCredential(password, stored) {
  // Validate schema, types, and N/r/p/maxmem bounds BEFORE
  // using DB metadata to prevent excessive resource allocation.
  if (stored.scheme !== "scrypt") return false;
  const salt = Buffer.from(stored.salt, "base64");
  const expected = Buffer.from(stored.digest, "base64");
  if (salt.length !== 16 || expected.length !== KEY_LENGTH) {
    return false;
  }
  const params = {
    N: stored.N, r: stored.r, p: stored.p,
    maxmem: 64 * 1024 * 1024
  };
  const candidate = await scryptAsync(
    password, salt, expected.length, params
  );
  return timingSafeEqual(candidate, expected);
}
~~~

**This is an educational example:** a real application must strictly validate **canonical Base64, `N`/`r`/`p` types and bounds, format version, Unicode encoding**, scrypt errors, and maximum RAM policy prior to execution. Never copy unvalidated DB metadata directly into KDF calls, as corrupted or tampered records can cause DoS. A system already using Argon2id should not switch to scrypt simply because the runtime includes it.

**The standard runtime is also a dependency.** When using `crypto.scrypt`, check the Node version, crypto provider behavior, threadpool execution time, FIPS mode if enabled, and runtime upgrade paths. Likewise, PBKDF2 from a standard crypto API still requires explicit hash formatting, salts, iteration policies, and test vectors.

## 9. KDF Cost, RAM, and Concurrency Are Operational Dependencies

Password hashing is designed to be **resource-intensive**. Changing implementations or versions can alter peak memory, latency, or threadpool usage.

With the illustrative Argon2id setting **m = 65,536 KiB ≈ 64 MiB**, 16 concurrent KDF calls need at least roughly:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} \approx 1\ \text{GiB}
\]

This is only the configured hashing memory budget, excluding runtime, heap, native overhead, and other application tasks. Numbers must be measured **on the actual production binary/image**, not inferred solely from documentation.

| Component | What to check when changing dependencies |
| --- | --- |
| **Argon2id `m`/`t`/`p`** | Memory cost in KiB, time cost, parallelism, and actual latency. |
| **scrypt `N`/`r`/`p`** | Memory typically estimated as `128 × N × r` bytes, plus `maxmem` bounds. |
| **bcrypt cost** | Work rounds and execution time; handling of the 72-byte input limit in many implementations. |
| **PBKDF2 iterations/PRF** | Iteration count, HMAC digest, output length, and CPU load. |
| **Threadpool/worker** | Concurrency cap, queue depth, and avoiding event-loop blocking. |
| **Input size** | Request and password bounds before KDF; Unicode/encoding handling. |
| **Fallback** | Never lower cost or switch to SHA-256 if the native provider fails. |

### Safe Benchmarking

1. Choose policy based on security goals and authoritative guidance.
2. Benchmark **hash creation** and **verification** on real hardware/VMs/containers, including under concurrent requests.
3. Measure p50/p95/p99 latency, peak memory/RSS, CPU, worker counts, queue depth, and timeouts.
4. Configure **bounded concurrent KDF calls** and capped queues; apply IP/account rate limits before the KDF.
5. Re-benchmark whenever updating dependencies, runtimes, base images, or cost policies.
6. Never silently weaken hash protection just to meet an SLO; cost changes require risk review and capacity/scaling plans.

A library running 10% faster on a developer laptop does not mean production can absorb 10% more traffic on different CPU/RAM hardware.

## 10. Builds, Container Packaging, and ABI Compatibility

When native bindings are involved, dependency deployment includes **compiled build artifacts** and the system libraries they link against.

An appropriate pipeline:

~~~mermaid
flowchart LR
    A["Source + lockfile"] --> B["Build in pinned image/OS"]
    B --> C["Dependency scan + SBOM"]
    C --> D["Build application image"]
    D --> E["KDF smoke test on final image"]
    E --> F["Canary/rolling deploy"]
    F --> G["Monitor verify failures + latency"]
    G --> H["Roll forward or safe rollback"]
~~~

**Concrete pre-release checks:**

- Architecture: both x86-64 and ARM64 if both are operated.
- Libc: glibc/musl matching the base image; never ship incompatible binaries.
- Runtime: Python/Node/JDK version and native ABI.
- **Linked libraries:** dynamic libraries required by native extensions must exist in the final image.
- Image digest and OS: manage base images by version/digest and track security updates.
- Do not compile native modules inside a root-running production image; use multi-stage builds where suitable.
- Exclude compilers, registry credentials, build secrets, and sensitive caches from the final image when unnecessary.
- **Smoke test against known hashes**, creating and verifying new hashes including previous-version hashes in the **final runtime image**.
- The tested image must be **the exact artifact** released; avoid rebuilding after QA with a different dependency tree.

### Multi-Architecture Deployments

A dependency may produce identical logical outputs on x86-64 and ARM64 while differing in performance and native build details. Maintain **consistent test vectors** for format and verification, and benchmark resources per architecture. Never vary costs automatically by machine type without explicit policy and corresponding metadata storage.

## 11. Upgrading Dependencies Without Breaking Login

When releasing a new KDF library version, distinguish between:

- **Dependency update:** changing the implementation without necessarily changing algorithm/hash format.
- **Password policy update:** raising cost or changing algorithms for **new hashes**.
- **Credential migration:** transitioning existing records only when a **verified candidate password** is present, never by editing metadata alone.
- **Input profile migration:** changing Unicode normalization/encoding alters password semantics and needs its own plan.

A safe rollout:

1. Inventory all **schemes, versions, input profiles, and costs** currently in the DB.
2. Run test vectors containing de-identified fixture hashes in a safe test harness (never production user passwords) to confirm the new library verifies old formats properly.
3. Deploy code **able to verify both old and new hashes** first, without creating the new format while older instances cannot read it.
4. Once every instance supports reading the new format, enable **writing new hashes** per current policy.
5. Rehash on successful login when security conditions permit, or when users change/reset passwords.
6. Write the new hash, scheme, cost/profile/pepper version, and `credential_revision` **atomically** using compare-and-swap to prevent overwriting concurrent resets/changes.
7. Monitor verification error rates, malformed hashes, rollbacks, KDF latency/RAM, authentication failures, and lockout effects.
8. Retire legacy verifiers only when a **reset/recovery plan** exists for unmigrated accounts.

### Why "Read Before Write"?

Suppose a cluster runs two application versions:

~~~text
App v1: can verify only format X.
App v2: can verify X and Y, and can also hash as Y.

If v2 generates hash Y while v1 still serves logins:
    Users routed to v1 may be rejected.

Safe approach:
    Phase A: every instance reads X and Y, still writes X.
    Phase B: once all instances read Y, start writing Y.
    Phase C: gradually upgrade X records under verification conditions.
~~~

Even if an update **only changes the library build** without changing format/hash semantics, compatibility tests must still run. Never assume a patch version release leaves all input/format behavior unchanged; read the changelog and test against fixtures.

### Rollback Must Not Break Newly Created Data

When rolling back an application, the older release **must still be able to read newly created hashes**. Otherwise, keep a read-compatible version, pause writing the new format, or follow the phased rollout beforehand. Never convert new hashes back into old hashes by hashing the **encoded hash**; that is not the original password.

## 12. Testing Dependencies: API, Format, Security, and Deployment

Tests should cover both **software units** and **integration tests on the real artifact**.

### Minimum Test Vectors

| Test case | Expected result |
| --- | --- |
| Hash the same password twice | Encoded hashes normally differ due to random salts. |
| Verify correct password | Succeeds against properly formatted record. |
| Verify wrong password | Returns controlled mismatch error, leaks no secrets. |
| Legacy hash created by previous library version | New version verifies accurately when format/algorithm is supported. |
| Malformed PHC/bcrypt format | Fails closed; never falls back to plaintext comparison. |
| Argon2id cost/salt length differs from current policy | Old hash verifies; `check_needs_rehash` flags upgrade if needed. |
| scrypt/PBKDF2 record with out-of-bounds params | Safely rejected without arbitrary RAM/CPU allocation. |
| Precomposed/decomposed Unicode | Follows defined **input profile** consistently without sudden changes. |
| Long passwords and legacy bcrypt | Handles historical limit/truncation behavior properly; never silently alters new passwords. |
| Missing pepper / unsupported pepper version | Fails closed or enters recovery flow; never skips pepper. |
| Concurrent rehash and password reset | CAS prevents stale rehash from overwriting the new credential. |
| App running inside final Linux image | Loads native bindings, hashes/verifies, and applies proper cost. |
| Supported ARM64/glibc/musl targets | No ABI errors and consistent verification results. |
| KDF concurrency reaches limit | Queue/timeout protects resources without lowering KDF cost. |
| Release rollback | Rollback verifier still reads existing hashes or rollout is gated. |

### Example `pytest` Suite Against Adapter API

~~~python
# Illustrative tests: assumes Argon2idAdapter is imported from app.
# Not standalone runnable; requires fixtures and app module.

def test_same_password_uses_random_salt(adapter):
    first = adapter.hash_new_password("a long test passphrase")
    second = adapter.hash_new_password("a long test passphrase")
    assert first != second
    assert adapter.verify(first, "a long test passphrase").valid
    assert adapter.verify(second, "a long test passphrase").valid


def test_wrong_password_rejected(adapter):
    encoded = adapter.hash_new_password("correct test passphrase")
    result = adapter.verify(encoded, "incorrect test passphrase")
    assert not result.valid


def test_stored_hash_with_lower_cost_needs_rehash(
    adapter, legacy_low_cost_phc
):
    result = adapter.verify(legacy_low_cost_phc, "known test password")
    assert result.valid
    assert result.needs_rehash


def test_malformed_hash_fails_closed(adapter):
    from pytest import raises

    with raises(StoredHashError):
        adapter.verify("not-a-phc-hash", "test")
~~~

**Note:** tests need pre-generated fixtures from synthetic test passwords, never production passwords. A new package release must be tested against **hash fixtures from the old version**, rather than only hashing and verifying with the new version (which could share a compatibility bug).

### Security Flow Tests

In addition to unit tests, test: rate limits, username enumeration, dummy hashing if used, MFA, single-use reset tokens, registration/password change, concurrent login/rehash/reset, missing native packages, secret manager outages, and incident rollbacks. Never log inputs from any test containing real passwords.

## 13. CVE Checks, SBOM, and Update Workflow

A minimal pipeline may include:

~~~text
Dependency upgrade PR
  -> Check package origin/changelog/advisories
  -> Lockfile + integrity/provenance review
  -> Static/dependency scan + SBOM
  -> Unit/compatibility tests on old hash fixtures
  -> Native runtime test on final image
  -> Performance/load tests (especially KDF cost)
  -> Canary + metrics/alerts
  -> Rollout/rollback decision
~~~

**CVE scanners cannot guarantee "zero vulnerabilities."** Scanners can miss advisories, bundled C code inside packages, self-compiled native binaries, or risky API behavior without a CVE. False positives or inapplicable advisories also occur; verify real impact scope.

Items to include in an **SBOM/release manifest**:

- Direct and transitive dependencies packaged into the artifact.
- Runtime/OS/base image versions and affected system libraries.
- Image/artifact hashes/digests and build provenance.
- Native binaries/bindings when collected by inventory tooling.
- **Password policy** configuration version, stored separately in controlled config management.

**Never put passwords, peppers, or real test passwords** into SBOMs, build args, artifact metadata, manifests, or logs.

### Emergency Updates

If a KDF dependency has a critical vulnerability:

1. Verify whether the running version is affected, its severity, and its exploitability.
2. If supply-chain malware could have captured **plaintext passwords during verification**, handle it as a credential compromise incident; do not just swap the package and consider it resolved.
3. Prepare a patched release or alternative provider, testing compatibility and rollback safety.
4. If a flow must be temporarily restricted, apply measured user-protection and availability controls; never switch to SHA-256 as a "workaround."
5. Deploy according to urgency while monitoring verification failures, rate limits/latency, and affected accounts.
6. Evaluate credential resets, pepper rotation, or session revocation **based on investigation findings**; do not assume all hashes can be upgraded offline.

## 14. Common Dependency Implementation Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Picking an Argon2 package without verifying **Argon2id** support. | Wrong variant or unsuitable API used. | Verify algorithm type and PHC output via tests. |
| Pinning only direct packages, leaving transitives/native builds unlocked. | Unreproducible builds, unexpected binary swaps. | Lockfiles, digests/provenance, pinned base images, and SBOM. |
| Installing packages directly onto production servers. | Untested/non-rollbackable artifacts. | Build immutable images in controlled pipelines. |
| Trusting default salt/cost permanently without checking. | Policy drift or weak costs when packages change defaults. | Versioned configuration with benchmarks and documentation. |
| Comparing a newly computed hash against a stored hash. | Random salt makes strings differ; verification fails. | Use the scheme's `verify` API. |
| Replacing Argon2id with SHA-256 because native build failed. | Severe downgrade in offline guessing resistance. | Fix dependency/build; fail closed on sensitive paths. |
| Running CPU-heavy synchronous KDF on the event loop. | Request starvation, DoS. | Use proper async/worker APIs and cap concurrency. |
| Changing libraries and immediately dropping legacy verifiers. | Older accounts cannot log in. | Read-old/read-new before write-new, with a migration plan. |
| Rehashing old encoded hashes instead of verified passwords. | Produces invalid credentials, locking users out. | Rehash the freshly verified password or use secure reset. |
| Allowing unbounded KDF params from DB/client. | KDF memory/time exhaustion via corrupted/malicious records. | Validate scheme and `m`/`t`/`p`/`N`/`r`/`p`/iterations prior to call. |
| Silently changing Unicode normalization. | Stored passwords may fail verification. | Version password input profiles and migrate explicitly. |
| Treating a clean dependency scanner as sufficient. | Misses logic bugs, bundled binaries, or supply-chain attacks. | Reviews, test vectors, provenance, canary, and observability. |
| Testing only on developer laptops. | Native bindings break on production images. | Test on final images across supported architectures. |
| Logging raw input/encoded hashes to debug dependency errors. | Leaks secrets and authentication metadata. | Log event codes, package/version, and redacted errors. |
| Raising cost without capping concurrency. | CPU/RAM spike causes login outage. | Load benchmark and bound KDF workers/queues. |

## 15. Practical Scenario and Production Readiness Checklist

**Scenario:** A Python backend uses an Argon2id library, running in Linux containers across multiple instances. The development team wants to upgrade the package for a security patch while raising memory cost for new passwords. The database already holds many Argon2id hashes under the old policy.

### Safe Rollout Design

1. **Inventory:** identify direct packages, bindings, CFFI/native binaries, Python version, base image, architecture, and stored hash formats.
2. **Pin and review:** generate and review a new lockfile; update SBOM, scan advisories, and verify artifact provenance.
3. **Compatibility testing:** test with PHC fixtures from previous policies/versions. New code must verify validly; bad hashes must be rejected. Do not change formats before all instances can read them.
4. **Policy:** set new hash-creation parameters explicitly in the adapter, keep `verify` honoring stored salts/costs, and call `check_needs_rehash` where appropriate.
5. **Resource measurement:** benchmark new `m`/`t`/`p` on the exact final image, instance count, and expected KDF concurrency.
6. **Phased deployment:** deploy **read-old/read-new** capability to all instances first, then enable new hashing; monitor ABI errors and login outcomes.
7. **Migration:** rehash only after valid candidate verification or when users change/reset passwords. CAS prevents overwriting concurrent resets.
8. **Ensure rollback safety:** fallback versions must still verify newly created hashes. If not, keep the new writer disabled.
9. **Monitoring:** track KDF p95/p99, peak RAM, failed verifications, malformed hashes, login success, 429 rate limits, and native binding errors.
10. **No downgrades:** if builds/verifications fail, treat it as an authentication incident; never fall back to plaintext or SHA-256.

### Final Checklist

1. **Correct algorithm and variant chosen** (Argon2id preferred when suitable; legacy bcrypt/scrypt/PBKDF2 verifiers supported when needed).
2. **Library reviewed** for origin, maintenance, API security, and stored-hash compatibility.
3. **Direct/transitive dependencies and native bindings** managed via lockfiles, SBOM, image digests, and update workflows.
4. **Versions and integrity** controlled; no unverified binary downloads in install scripts.
5. **Input contract** defines encoding, Unicode profile, and metadata; clients never dictate scheme/cost.
6. **Stored hash contract** preserves salt, parameters, and version; PHC or explicitly defined format remains verifiable across updates.
7. **New hashes** always use random salts, suitable cost, and approved algorithms; **verification** uses the old record's data.
8. **Critical APIs** fail closed on malformed hashes, missing peppers, unsupported schemes, or KDF dependency failures.
9. **No plaintext passwords/peppers/secrets** in DBs, logs, traces, SBOMs, CI artifacts, or telemetry.
10. **Rate limiting, MFA, and KDF concurrency limits** remain active regardless of library optimizations.
11. **Test vectors from previous versions**, wrong-password/malformed-format tests, Unicode tests, and concurrent CAS race tests run in CI.
12. **Final production image** verified for native ABI across supported platforms.
13. **Read capability deployed before write capability**, with a rollback plan that preserves verification of newly created hashes.
14. **Security advisories, provenance, package lifecycles, and FIPS/compliance** tracked per real requirements.
15. **Rollback/incident runbook** distinguishes deployment bugs, credential migration errors, and suspected supply-chain compromise.

**Remember:** Password KDF dependencies comprise the **entire software and configuration chain supporting hash creation and verification**, from packages to native binaries, runtimes, and stored data. Using Argon2id or another suitable algorithm remains durable only when you **pin and verify dependency origins, lock formats/metadata, keep old hashes verifiable, measure RAM/CPU on the production image, and deploy in rollback-safe phases**. Never replace dedicated password hashing with fast hashes just because a library broke; dependency management is a continuous security operations responsibility.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Software Component Verification Standard (SCVS)](https://owasp.org/www-project-software-component-verification-standard/), [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python pip secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/), [npm ci](https://docs.npmjs.com/cli/commands/npm-ci), [Node.js crypto documentation](https://nodejs.org/api/crypto.html), [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final). Consult official documentation and versions of your libraries, runtimes, operating systems, and compliance standards during actual deployment.
