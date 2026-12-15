# Rolling Back Password Hashing Parameters: Reverting Configuration Without Breaking Verifiers

A system stores passwords with **Argon2id** and wants to raise memory cost to better resist **offline guessing**. The engineering team tests the new configuration on a slice of traffic. After deployment, some pods exceed RAM limits, p99 login time jumps sharply, and 503 error rates appear. A **parameter rollback** is needed to restore service. However, during the canary window, many new password verifiers were written with the higher memory cost.

Merely changing the config variable back to the old value **does not revert** verifiers already created with the new parameters. Reverting to an older application build with insufficient RAM or lacking support for the new format can lock users out. Conversely, automatically rehashing any hash with different parameters down to the rollback configuration can **silently lower the difficulty of upgraded passwords**.

**Parameter rollback** in this lesson is the process of **returning the new-verifier creation policy to an approved configuration**, while maintaining safe verification for existing verifiers across differing parameters. It never means editing `m/t/p`, `iterations`, or `cost` numbers inside stored hash strings via SQL; those numbers are part of the digest calculation, not decorative labels.

This lesson belongs to the **Parameter upgrade** chapter of the **Security Cryptography Password Hashing** module. Its concepts tie into Argon2id, scrypt, bcrypt, and PBKDF2; unique salts, work factor benchmarking, rehashing, and login flow protection. The goal is to design **rollbacks that are executable, observable, and never strip users of access**.

## 1. Distinguishing Hash-Creation Parameters From Verification Parameters

A password verifier stored in the database typically contains:

- Algorithm and version: e.g., `argon2id`, `bcrypt`, `pbkdf2-sha256`.
- **Unique random salt**, required to recompute the output for a candidate password.
- **Work factor** such as Argon2id `m/t/p`, bcrypt cost, scrypt `N/r/p`, or PBKDF2 iterations.
- Digest, and occasionally metadata on applied policy/encoding.

When creating an account or setting a new password, the service uses the **current write policy** to generate the verifier. Upon login, the service must **verify using the exact algorithm and parameters inside the stored record**, rather than using new parameters to "re-guess" old hashes.

| Concept | Responsibility | Correct behavior on rollback |
| --- | --- | --- |
| **Write policy** | Selects algorithm/cost for hashes **created from now on** | Can revert to an approved, monitored policy |
| **Read/verify compatibility** | Accepts formats/costs **already existing** in the DB | Must continue parsing and verifying valid verifiers written during canary |
| **Resource admission policy** | Bounds RAM/CPU, active KDFs, queues, and timeouts | Must ensure all permitted verifications stay within budget |
| **Rehash policy** | Decides when to create a new verifier after password matches | Must not turn a write-policy rollback into an automatic downgrade |
| **Credential version** | Detects concurrent change/reset/rehash | Must update atomically so old passwords cannot be resurrected |

**Key invariant:** a write-policy change must **not** alter how an already-stored record is verified while that record remains valid and within support bounds. When a record demands resources exceeding current safe limits, the system needs a **pre-designed handling plan**, never running until RAM runs out.

## 2. Three Distinct Types of Rollback

| Type | What does it do? | Alters stored password hash data? | Risks |
| --- | --- | --- | --- |
| **Hash creation policy rollback** | Reverts configuration for subsequent `hash()` calls to baseline | **No** | If read path lacks canary parameter support, logins still fail |
| **Code/deployment rollback** | Reverts to a previous image or binary | **Not directly** | Old image may lack new parser/algorithm or have lower RAM tolerance |
| **Lowering cost on existing verifiers** | Generates a different verifier with lower cost | **Yes**, only with a valid candidate password or valid recovery | Weakens offline protection; never do automatically on rollback |

**A config change is not a reverse data migration.** For example, an Argon2id hash with `m=131072` remains computed at `m=131072` after the app switches its write policy back to `m=65536`. On verification, the library must use the parameters encoded inside the hash, if allowed by the allowlist and resource capacity.

**Never edit verifier metadata** to turn `m=131072` into `m=65536` while keeping the same digest. Verification will fail because the digest was computed from the original parameters.

## 3. Operational Example: Raising Then Rolling Back Argon2id

Suppose the engineering team has three **illustrative** configurations, not universal recommendations:

| Policy name | Argon2id memory `m` | Passes `t` | Lanes `p` | Role |
| --- | ---: | ---: | ---: | --- |
| `legacy-v1` | 32 MiB | 2 | 1 | Some older accounts still use this |
| `baseline-v2` | 64 MiB | 3 | 1 | Write configuration tested before canary |
| `canary-v3` | 128 MiB | 3 | 1 | Stronger write configuration hitting capacity issues |

In Argon2id format, `m` is normally expressed in **KiB**: 32 MiB = 32768 KiB, 64 MiB = 65536 KiB, and 128 MiB = 131072 KiB.

Suppose 10% of accounts performing password set/change during canary received `canary-v3` verifiers. Seeing p99 spike too high, operations decides to:

1. **Stop creating new hashes under `canary-v3`**; revert write policy to `baseline-v2`.
2. **Continue reading/verifying all three verifier groups** if resource budgets allow.
3. **Never automatically rehash `canary-v3` down to `baseline-v2`**.
4. Cap KDF concurrency, tune capacity, or route 128 MiB verifications to an adequately sized pool.
5. Investigate and refine benchmarks before attempting to raise parameters again.

If current pods **cannot safely verify** any `m=131072` hash, rolling back only the write policy **does not solve the problem**. You need a dedicated capable read path, bounded RAM additions, or verified recovery for affected accounts. Never claim a password matched when verification did not finish.

## 4. Read/Write Compatibility Matrix During Configuration Changes

Engineering should build a compatibility matrix before rollout:

| Service version | Read legacy 32 MiB | Read baseline 64 MiB | Read canary 128 MiB | Create new hashes |
| --- | --- | --- | --- | --- |
| `release-A` old, low RAM | Yes | Yes | **Unverified** | Baseline |
| `release-B` rollback-ready | Yes | Yes | Yes, with dedicated quota | Baseline |
| `release-C` experimental | Yes | Yes | Yes, with dedicated quota | Canary |
| `release-B` post-rollback | Yes | Yes | Yes, with dedicated quota | Baseline |

This is a **hypothetical planning table**. "Readable" requires both **parser format support and adequate resources to run the KDF cleanly**; shipping code without real RAM is insufficient.

**Verify-before-write rule:** before any version starts **writing** new parameters, every version that might serve logins or act as a rollback target must **be able to verify** the new verifiers, or have a controlled compatible serving path. This is critical across multi-pod, blue/green, or rolling deployments.

## 5. Work Factor Values Cannot Be Compared Directly

**Rolling back** is not simply lowering a single number:

| Algorithm | Key parameters | What to weigh on rollback |
| --- | --- | --- |
| **Argon2id** | `m` (KiB memory), `t` (passes), `p` (lanes) | Peak RAM, CPU, duration, and parallelism per KDF |
| **scrypt** | `N`, `r`, `p` | Memory tied to `128 × N × r` bytes for ROMix region, plus implementation-dependent costs |
| **bcrypt** | Exponential cost (power of two) | CPU time can grow steeply per cost step; legacy has 72-byte input limit |
| **PBKDF2** | PRF, iteration count, salt, derived length | CPU latency, compatibility, and deployment compliance mandates |

There is no equivalence formula like "Argon2id `t=3` equals bcrypt cost 12 equals PBKDF2 450,000 rounds". Nor should a single inequality `m_new > m_old` declare one configuration "stronger" when `t` or `p` also changes.

**In this lesson, to illustrate downgrade prevention, we only compare Argon2id profiles sharing the same variant/version, `p=1`, and encoding/hash length policy.** When multiple parameters change in opposite directions, perform **dedicated evaluation and approval**, not a generic ordering rule.

## 6. Verifier Format and Multi-Parameter Reading

Example Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

This is only a **structural template**, not a complete verifier for a real password.

When verifying a candidate password, a high-level library like `argon2-cffi` reads the parameters encoded in the verifier. Changing defaults on a `PasswordHasher` instance **does not** cause `verify()` to ignore stored `m/t/p`, though it affects `hash()` and `check_needs_rehash()`.

**Never compute a new hash at the rollback cost and compare strings with the old hash**: differing salts produce different strings even for the same password. Always invoke the **verify API** matching the stored verifier.

### Permit Only Approved Formats

A record could be corrupted or modified to an enormous `m`, unusual `t`, or unsupported version. Passing it directly to a KDF without resource checks allows an actor with write access or an import bug to trigger extreme RAM/CPU consumption.

Therefore, the read path must enforce:

- **Algorithm/variant/version allowlist**, rejecting client-chosen algorithms.
- **Length limits on PHC strings, salts, digests, and formats**.
- **Bounds on individual parameters and tuples** matching genuinely supported profiles.
- **Concurrent KDF limits** by verifier/cost class.
- **Error classification**: distinguishing mismatch from invalid format, unsupported format, or resource failure.

If a valid hash written during canary falls **outside the post-rollback read allowlist**, that is a rollout design defect. Still, if new RAM limits are too low for safe verification, prioritize availability and provide a recovery path rather than allowing unbounded allocations.

## 7. The `check_needs_rehash()` Trap: Rollbacks Can Cause Downgrades

Many libraries offer APIs to check whether a hash differs from current settings. For example, `PasswordHasher.check_needs_rehash(encoded_hash)` in `argon2-cffi` checks if the verifier matches the object's policy.

**Different configuration does not automatically mean weaker.** When write policy reverts from 128 MiB to 64 MiB:

```text
Stored verifier:  Argon2id(m=131072,t=3,p=1)
Current writer:   Argon2id(m=65536,t=3,p=1)
```

If code uses this pattern:

```python
# ANTI-PATTERN: illustrates the bug only, DO NOT deploy.
if hasher.check_needs_rehash(stored_hash):
    stored_hash = hasher.hash(correct_password)
```

it **can** replace a 128 MiB hash with a 64 MiB hash on a valid login merely because current config differs. That is an unapproved downgrade reducing guessing cost on the new record.

### Safer Rule

Separate two questions:

1. **Does it differ from current write policy?** `check_needs_rehash` or format comparison answers this.
2. **Should and may this verifier be replaced?** Requires an independent **upgrade policy**, examining algorithm, version, cost, resources, compliance, and downgrade risk.

During rollback, a conservative policy normally **does not rehash stronger canary hashes down to a weaker baseline**. Legacy hashes weaker than baseline across all comparable parameters within approved profiles can still upgrade to baseline upon valid verification.

**Never write custom total orderings for arbitrary Argon2id tuples**: raising `m` while lowering `t`, changing `p`, variants, lengths, or versions requires dedicated threat-model and benchmark analysis.

## 8. Python: Separating Write Policy, Read Bounds, and Rehash Policy

The following example uses `argon2-cffi`, standard Python, and three synthetic profiles. It demonstrates **rolling back only the new-hash creation path**, continuing to verify written records, and **avoiding auto-downgrades**.

This code is not a complete production implementation. The illustrative parser **supports only PHC Argon2id v=19 with 16-byte salt and 32-byte digest** created by this example; other formats require a vetted parser and dedicated policies.

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class ArgonPolicy:
    name: str
    memory_kib: int
    passes: int
    lanes: int = 1


LEGACY = ArgonPolicy("legacy-v1", 32768, 2)
BASELINE = ArgonPolicy("baseline-v2", 65536, 3)
CANARY = ArgonPolicy("canary-v3", 131072, 3)

# Post-rollback: create new hashes under baseline.
# Verify path may still encounter any already-written profile.
WRITE_POLICY = BASELINE
APPROVED_READ_POLICIES = {
    (p.memory_kib, p.passes, p.lanes)
    for p in (LEGACY, BASELINE, CANARY)
}


class PasswordStatus(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class CheckResult:
    status: PasswordStatus
    replacement_hash: str | None = None


def make_hasher(policy: ArgonPolicy) -> PasswordHasher:
    return PasswordHasher(
        type=Type.ID,
        memory_cost=policy.memory_kib,
        time_cost=policy.passes,
        parallelism=policy.lanes,
        salt_len=16,
        hash_len=32,
    )


writer = make_hasher(WRITE_POLICY)

# Illustrates format SEEN IN APPROVED DATA.
# This parser is not a general-purpose PHC parser.
PHC = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]{0,7}),"
    r"t=([1-9][0-9]{0,2}),p=([1-9][0-9]{0,2})"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)


def parse_approved_cost(stored_hash: str) -> ArgonPolicy:
    if not isinstance(stored_hash, str) or len(stored_hash) > 180:
        raise ValueError("Invalid verifier type or size")
    match = PHC.fullmatch(stored_hash)
    if match is None:
        raise ValueError("Unsupported or malformed PHC")

    memory_kib, passes, lanes = map(int, match.groups())
    cost = (memory_kib, passes, lanes)
    if cost not in APPROVED_READ_POLICIES:
        raise ValueError("Cost not in the approved read allowlist")
    return ArgonPolicy("read-profile", *cost)


def should_upgrade_without_downgrade(
    stored: ArgonPolicy, target: ArgonPolicy
) -> bool:
    # Only compares a narrow subset of vetted Argon2id profiles
    # sharing variant/version/lanes and digest policy.
    if stored.lanes != target.lanes:
        return False  # needs separate review; never auto-change p
    return (
        stored.memory_kib <= target.memory_kib
        and stored.passes <= target.passes
        and (
            stored.memory_kib < target.memory_kib
            or stored.passes < target.passes
        )
    )


def verify_after_rollback(
    candidate: str, stored_hash: str
) -> CheckResult:
    if not isinstance(candidate, str):
        return CheckResult(PasswordStatus.UNAVAILABLE)
    try:
        too_long = len(candidate.encode("utf-8")) > 1024
    except UnicodeError:
        return CheckResult(PasswordStatus.UNAVAILABLE)
    if too_long:
        return CheckResult(PasswordStatus.UNAVAILABLE)

    # Validate cost BEFORE invoking KDF library.
    try:
        old_cost = parse_approved_cost(stored_hash)
    except ValueError:
        return CheckResult(PasswordStatus.UNAVAILABLE)

    try:
        # verify() reads m/t/p from the stored verifier.
        if not writer.verify(stored_hash, candidate):
            return CheckResult(PasswordStatus.MISMATCH)
    except VerifyMismatchError:
        return CheckResult(PasswordStatus.MISMATCH)
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return CheckResult(PasswordStatus.UNAVAILABLE)

    # Password matched; DO NOT downgrade canary from 128 MiB to 64 MiB.
    if not should_upgrade_without_downgrade(old_cost, WRITE_POLICY):
        return CheckResult(PasswordStatus.MATCH)

    try:
        new_encoded = writer.hash(candidate)  # fresh salt
    except (HashingError, ValueError, MemoryError):
        return CheckResult(PasswordStatus.UNAVAILABLE)
    return CheckResult(PasswordStatus.MATCH, new_encoded)


# Check policy decision; no KDF run required to test this helper.
assert should_upgrade_without_downgrade(LEGACY, BASELINE)
assert not should_upgrade_without_downgrade(CANARY, BASELINE)
assert not should_upgrade_without_downgrade(BASELINE, BASELINE)
```

### How to Read the Example

- `WRITE_POLICY = BASELINE` governs **creating new hashes**.
- `APPROVED_READ_POLICIES` still includes `CANARY` so valid written hashes are not rejected.
- `parse_approved_cost()` bounds format and parameters before allocating memory. Production needs a strict, maintained PHC parser alongside byte/password/algorithm bounds suited to legacy data.
- `writer.verify()` reads parameters from the old verifier rather than overwriting them with the writer's memory cost.
- `should_upgrade_without_downgrade()` permits **only safely comparable transitions among the illustrative profiles**; it never downgrades 128 MiB to 64 MiB.
- `replacement_hash` is a proposed update value; this code lacks DB writes, CAS, MFA, and session management.
- `UNAVAILABLE` is distinct from `MISMATCH`. Never increment "wrong password" counters on parser/KDF/resource failures.

**Important:** an accurate allowlist does not guarantee the service has available RAM. Before calling `verify()`, **admission control and semaphores/capacity pools** matching the profile must also exist. If a node can only run 64 MiB KDFs, adding the 128 MiB profile to the allowlist without adding capacity **does not resolve the incident**.

Verifying hashes produced by other libraries or versions requires cross-language test vectors. The demo parser intentionally accepts only `m,t,p` order, version 19, and specific salt/hash lengths; do not use it to reject valid PHCs outside app scope.

## 9. Python: Illustrating Rollback With Synthetic Data

The following example reuses functions from section 8. Passwords are **synthetic fixtures**; Argon2id calls allocate real RAM per their parameters, so run only in resource-bounded test environments, never as a stress test on production hosts.

```python
# Run after definitions in section 8 when authorized to use
# KDF resources for testing.

password = "Staging-only-test-passphrase"

legacy_hash = make_hasher(LEGACY).hash(password)
baseline_hash = make_hasher(BASELINE).hash(password)
canary_hash = make_hasher(CANARY).hash(password)

# Post-rollback only WRITE_POLICY reverts to BASELINE.
legacy_result = verify_after_rollback(password, legacy_hash)
assert legacy_result.status is PasswordStatus.MATCH
assert legacy_result.replacement_hash is not None
assert parse_approved_cost(
    legacy_result.replacement_hash
).memory_kib == BASELINE.memory_kib

# Canary hash still verifies, NEVER auto-downgraded.
canary_result = verify_after_rollback(password, canary_hash)
assert canary_result.status is PasswordStatus.MATCH
assert canary_result.replacement_hash is None

# Baseline hash needs no redundant rehash.
baseline_result = verify_after_rollback(password, baseline_hash)
assert baseline_result.status is PasswordStatus.MATCH
assert baseline_result.replacement_hash is None

wrong_result = verify_after_rollback("wrong password", canary_hash)
assert wrong_result.status is PasswordStatus.MISMATCH
assert wrong_result.replacement_hash is None

# Metadata altered to an unapproved cost.
modified_hash = baseline_hash.replace("m=65536", "m=99999999")
assert verify_after_rollback(
    password, modified_hash
).status is PasswordStatus.UNAVAILABLE
```

**Never treat assertions or these tests as a production security certification.** Also test library errors, Unicode parsers, memory bounds, multi-worker runs, lock contention, concurrent record updates, and real rollbacks. If 128 MiB canary hashes cannot be verified in test, use appropriately sized nodes/tiers or remove that setting from rollout plans before writing any hashes.

## 10. Conditional Verifier Updates: CAS During Rollback/Rehash

A common bug is **overwriting a changed password** when concurrent auth requests run:

1. Request A reads a legacy verifier and verifies successfully.
2. Request B completes a password reset, writing a new verifier and incrementing version.
3. A finishes rehashing the old password and overwrites B's credential.

This can re-enable a **replaced** password. Every verifier update path (change/reset/rehash) must use atomic checks like **CAS**.

```sql
-- SQL pseudocode: update only if record still matches the
-- previously verified version. Never run Argon2id inside
-- long row-locking DB transactions.

UPDATE users
SET password_hash = :replacement_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    credentials_updated_at = CURRENT_TIMESTAMP
WHERE id = :user_id
  AND credential_version = :verified_version
  AND password_hash = :verified_old_hash;
```

If **0 rows update**, never use an unconditional UPDATE to "save the migration". The credential may have been reset or altered by another login; reload and treat as stale state. If **1 row** updates, that only proves the verifier updated cleanly in the DB—not that MFA and session policies passed.

**Rolling back write policy does not require running UPDATE across all accounts.** Existing hashes stay untouched if permitted by read policy and operational budgets.

### CAS Failure After Successful Password Verification

A login may verify an old password while the user changes their password on another device. In that scenario, **never issue a new session against the old credential version** simply because the password matched once. The session layer must check credential state/epoch before granting access, or require policy-compliant re-verification.

## 11. Standard Flow: Rolling Back a Parameter Upgrade

```mermaid
flowchart TD
    A[New parameter canary writes active] --> B[Monitor p99, peak RSS, 429/503]
    B --> C{Guardrail breached?}
    C -->|No| D[Continue controlled canary]
    C -->|Yes| E[Stop canary writes via feature flag]
    E --> F[Revert writes to approved baseline]
    F --> G[Keep reader supporting canary verifiers]
    G --> H{Sufficient RAM/CPU to verify canary records?}
    H -->|Yes| I[Bound concurrency / routing and queues]
    H -->|No| J[Block overload, add capacity, or safe recovery]
    I --> K[Canary/rollback validation and monitoring]
    J --> K
    K --> L[Root-cause analysis, decide roll-forward]
```

**Separate three control knobs:**

1. **`write_policy_version`**: value chosen for *new hashes*.
2. **`read_policy_version` or allowlist**: stored verifiers permitted for verification.
3. **`resource_policy_version`**: concurrency caps, queues, routing, or capacity per hash tier.

A kill switch turning off **new-cost hash writes** must not immediately delete **read support for already-written hashes**. When multiple services create or verify password hashes, ensure flags and schemas apply consistently; never patch one web pod and declare rollback complete.

### Investigating Without Exposing Data

Metrics can include policy version, cost bucket, hash/verify duration, rehash counts, and aggregate error codes. **Never log passwords, full digests, salts, peppers, or session/reset tokens** into traces or tickets. When debugging native libraries or OOMs, avoid auto-enabling core dumps containing plaintext passwords from auth processes.

## 12. Canary, Alerts, and Rollback Triggers

Rollback decisions must rely on **predefined thresholds**, not vague feelings like "seems slower".

| Guardrail group | Metrics to watch | Questions when breached |
| --- | --- | --- |
| **User experience** | p50/p95/p99 full login and password verify | Spike from cost, queue, DB, MFA, or retries? |
| **Memory** | Peak RSS, OOM-kills, container headroom | Do nodes fit 128 MiB/KDF plus overhead? |
| **CPU** | CPU utilization/throttling, active KDFs | How much did higher parameters cut throughput? |
| **Queue** | Queue length/wait/drops | How is admission handling bursts? |
| **Errors** | `KDF_RESOURCE_FAILURE`, 503s, timeouts | Are accounts failing to verify due to new params? |
| **Online security** | Detected guessing, 429s by source, lockout FPs | Did rollback open excessive guessing windows? |
| **Rollout coverage** | Hash counts by policy version/cost | How many verifiers already use canary cost? |
| **Compatibility** | Unsupported hash formats, errors by replica version | Are old pods failing to read new verifiers? |

**Specific thresholds depend on the organization's SLOs and data.** For example, "roll back when p99 exceeds approved threshold for N minutes alongside sufficient samples and rising memory pressure" is a decision template; exact N, p99, and RAM values must be confirmed by operations.

### Purely Hypothetical Measurement Example

| Active write policy | p50 login | p99 login | Pod peak RSS | Investigation conclusion |
| --- | ---: | ---: | ---: | --- |
| Baseline 64 MiB | 180 ms | 420 ms | 1.8 GiB | Within hypothetical budget |
| Canary 128 MiB | 270 ms | 1,600 ms | 3.7 GiB | Hit hypothetical pod memory limit |
| Write rollback 64 MiB | 195 ms | 600 ms | 2.3 GiB | Monitor remaining canary hashes |

**These are illustrative numbers**, not real benchmarks, parameter recommendations, or universal SLOs. After rollback, p99 might **not fully return to baseline** while users still log in with 128 MiB canary verifiers.

## 13. Memory Budgeting While High-Cost Hashes Remain

With Argon2id `m=131072` KiB, configured algorithmic memory equals **128 MiB per KDF**. Allowing 16 concurrent verifications at this cost:

\[
16 \times 128\ \mathrm{MiB}=2048\ \mathrm{MiB}=2\ \mathrm{GiB}.
\]

This covers only algorithmic parameter memory, **excluding runtime, stacks, request buffers, memory allocators, DB clients, caches, and telemetry**. If a container has a ~2 GiB memory limit, this concurrency can cause OOMs.

Safer admission limits come from **real load benchmarks**, e.g., capping concurrent 128 MiB KDFs lower and reserving headroom for other work. Never divide 2 GiB / 128 MiB = 16 and assume 16 is safe.

### `p` Is Not Total Request Count

Argon2id's `p` controls **lanes per computation**, while concurrent verifications are an orthogonal dimension. Changing `p` alters work splitting and performance depending on implementation, hardware, and scheduler; never treat higher `p` as multiplying offline resistance by a fixed factor.

In scrypt, `N/r/p` and library memory caps also impact peak RSS. In bcrypt/PBKDF2, CPU cost and concurrency can still cause bottlenecks even though individual ops need far less RAM than Argon2id/scrypt.

## 14. When Canary-Cost Hashes Cannot Be Verified

Severe case: 128 MiB hashes were written, yet the post-rollback environment can safely run at most 64 MiB per op.

**There is no simple transformation from a 128 MiB digest to an equivalent 64 MiB digest without the original password.** Options must respect this constraint:

| Option | Prerequisite | Tradeoffs |
| --- | --- | --- |
| **Adequate-RAM verify tier** | Workers/instances with sufficient resources and load limits | Preserves stronger hashes; adds routing/ops work |
| **Controlled capacity increase** | Ability to raise RAM/quotas for KDF tier | Infra cost; requires monitoring memory pressure |
| **Lower concurrency for high-cost tier** | Each node still fits at least one KDF | Higher latency and potentially longer queues |
| **Require password recovery/reset** | Account ownership verified via secure recovery | UX friction; reset flow risks must be mitigated |
| **Temporarily return unavailable** | Unable to verify safely right now | Blocks logins until support path is ready |

**Never accept passwords solely because their hash is in the canary cohort** or fall back to fast SHA-256 checks. Never "convert" by editing `m` in PHC. When recovery is used, enforce high-entropy random tokens, short TTLs, single use, link protection, and anti-enumeration.

For 128 MiB hashes, if resources suffice to **verify** and you then choose to regenerate a 64 MiB hash after password match, that is technically feasible; however, it is an **intentional downgrade** requiring explicit risk sign-off and logging—never default behavior. High-protection accounts or breach-affected accounts may need to keep high costs or force resets per policy rather than lowering difficulty.

## 15. Configuration Rollback vs Algorithm Rollback

| Change | Feasible via feature flag? | Mandatory checks |
| --- | --- | --- |
| Argon2id 128 MiB → 64 MiB for new hashes | Usually yes if write policy is decoupled | Readers still verify 128 MiB; RAM guardrails and no downgrades |
| PBKDF2 new → old iterations for new hashes | Yes if policy permits | Verify existing records with stored iterations |
| bcrypt new → old cost for new hashes | Yes, needs security approval | CPU costs, bcrypt version/72-byte behavior |
| scrypt new → old `N/r/p` for new hashes | Yes with clear policy | Memory caps, salt/record format, resource queues |
| Argon2id → bcrypt due to Argon2id library bug | **Do not treat as simple rollback** | Separate algorithm migration, compliance, format, and security review |
| Disable new-format verifiers | Cannot just flip a flag if accounts already use that format | Recovery or verify support before disabling |

Rolling back **parameters** does not automatically equal rolling back **algorithms**. Reverting from Argon2id to another algorithm is a major change: verify/rehash support, encoding, peppers, formats, and legacy account management must be analyzed as a full migration problem.

## 16. Handling Legacy, Unicode, and Peppers During Rollback

### Legacy Hashes Do Not Use Current Costs

If an account was created with PBKDF2 200,000 iterations, verification must read **200,000 iterations from the record**. Even if current write policy is PBKDF2 500,000 iterations or Argon2id, never replace the old iteration count prior to verification. Likewise, Argon2id/scrypt/bcrypt all require **the parameters that created the verifier**.

### Unicode and Bcrypt 72 Bytes

Some bcrypt versions **limit input at 72 bytes**, either silently truncating or rejecting depending on the library. Vietnamese Unicode passwords can exceed 72 bytes well before 72 characters. If a binary rollback changes library behavior, users may lose access to previously created passwords.

Never use rollback as an excuse to silently `trim`, `lowercase`, strip accents, or truncate new passwords. **Input policies** must be versioned and applied accurately when verifying legacy hashes, with safe upgrade/reset paths.

### Pepper/Key Versions

If the system added or rotated peppers alongside parameter upgrades, **work factor rollback does not undo pepper dependencies**. Verifiers may require specific key versions; if the secret manager fails to provide the needed key, return `AUTH_UNAVAILABLE`—never omit the pepper or count it as a wrong password.

A rollback may need to retain multiple **approved** key versions and a separate rotation/retirement schedule. Never write peppers into the password DB to "make rollback easy".

## 17. Distinguishing Verification Errors From Login Responses

| Internal outcome | When it occurs | Action |
| --- | --- | --- |
| `PASSWORD_MISMATCH` | Candidate password does not match checked verifier | Generic response, count failed password per policy |
| `FORMAT_UNSUPPORTED` | Record algorithm/version not in allowlist | Never fail open; investigate or recover |
| `COST_OUT_OF_BOUNDS` | Requested parameters not approved | Reject KDF before allocation; technical handling |
| `KDF_RESOURCE_UNAVAILABLE` | Insufficient CPU/RAM, queue, or KDF error | 503/unavailable; do not count as wrong password |
| `PEPPER_UNAVAILABLE` | Missing key needed to verify | Fail closed, support remediation |
| `RATE_LIMITED` | Policy blocks further attempts | 429 where appropriate without leaking accounts |
| `PASSWORD_MATCH_PENDING_MFA` | Password matches but more factors remain | Continue MFA; do not issue full session |
| `CREDENTIAL_VERSION_STALE` | Credential changed/reset during verify or CAS | Never issue session against stale record |

**Do not return every KDF error as "wrong password"**, which can lock out masses of accounts during a misconfigured rollback. Conversely, **never return TRUE when unable to verify**. Public APIs should avoid leaking account existence via error codes, headers, or timing; internal logs use technical codes and secret-free aggregate metadata.

### Do Not Confuse 401, 429, and 503

- `401` normally signals credentials were not accepted per API contract.
- `429` signals policy throttling, e.g., excessive attempts from a source.
- `503` signals the service cannot safely verify due to resource, dependency, or KDF path issues.

They carry distinct operational meanings. In anti-enumeration environments, surface error codes and timing consistently across existing and nonexistent accounts; never rely on the table above alone to prevent account discovery.

## 18. Impact on Accounts and Upgraded Verifiers

A rollback report should answer:

- During canary, **how many credentials** were written using `canary-v3`?
- Do those accounts belong to active users, privileged accounts, or need special recovery?
- Does every replica have capacity to verify those hashes, or only a subset of nodes?
- Were legacy hashes awaiting upgrades stalled by the rollback?
- Are deferred rehash rates measured and scheduled for post-incident follow-up?
- Are records written by the new image compatible with the rollback image?

**Do not count request shares and extrapolate account shares.** One user can log in many times, whereas an account holds one current verifier; measure by **actual credential records** and separate passwordless/SSO accounts lacking local passwords.

Illustrative SQL query **without reading passwords or digests into reports**:

```sql
-- Example when table holds server-managed policy_version.
SELECT password_policy_version, COUNT(*) AS account_count
FROM users
WHERE password_hash IS NOT NULL
GROUP BY password_policy_version
ORDER BY password_policy_version;
```

**Do not trust `password_policy_version` labels as automatic proof of actual parameters** if the schema permits mismatches with PHC hashes. Ensure metadata updates atomically with the verifier, validate formats via authorized processes, and keep full hashes out of analytics.

## 19. Test Plan Before Enabling and During Rollback

| Test case | What to prove |
| --- | --- |
| New 64 MiB baseline hash created | Contains exact baseline policy parameters |
| New 128 MiB canary hash created | Contains exact canary parameters when flag enabled |
| Write flag reverted to baseline | New hashes revert to baseline; **old hashes unchanged** |
| Verify legacy hash post-rollback | Still uses record's legacy cost |
| Verify canary hash post-rollback | Succeeds with right password if KDF capacity suffices |
| Wrong password against canary hash | True mismatch, no verify bypass |
| `check_needs_rehash` on higher-cost hash | **Does not auto-downgrade** canary hash to baseline |
| Hash weaker than baseline after valid verify | Rehashes up to baseline if policy allows |
| PHC hash with huge `m` | Parser/allowlist rejects before KDF |
| Node lacks RAM for canary | Returns unavailable/routes safely; no OOM or fail-open |
| Concurrent canary requests | Respects concurrency limit, bounded queue, p95/p99 measured |
| Older service version as rollback | Verifies all written hashes or has compatible route |
| Password reset/change concurrent with rehash | CAS prevents overwriting new password |
| CAS fails | Never issues session from stale credential version |
| Legacy bcrypt/PBKDF2/scrypt different params | Verifies record accurately without forcing current cost |
| Unicode and long bcrypt inputs | Preserves semantics of version that created verifier |
| Pepper/KMS unavailable | Never omits pepper, never counts as password mismatch |
| Incomplete MFA | Matching password never grants full session |
| Logging/metrics | No passwords, peppers, tokens, or full verifiers |
| Canary breaches guardrails | Kill switch stops canary writes; read path still supports |
| Node restart / image rollback | Read/write/resource config consistent across replicas |

### Integration Testing Must Use Synthetic Accounts

Never download real customer hashes/passwords onto laptops for benchmarks or paste them into tickets. Use synthetic fixtures generating verifiers at **both baseline and canary**; test reverting to an older version able to verify every format that will be written. Measure KDF, peak RSS, and p99 **under bounded load** rather than testing only single requests.

Never force canary memory costs past a test machine's RAM solely to "see if it OOMs". Set up representative environments, cap load, and observe under approved procedures.

## 20. Common Rollback Implementation Mistakes

| Mistake | Impact | Right approach |
| --- | --- | --- |
| Editing `m` in hash string from 128 MiB to 64 MiB | Digest and metadata mismatch, logins fail | Never edit records; change write policy if needed |
| Treating write-policy rollback as data rollback | Canary accounts still hold high-cost hashes | Maintain read support and resource budgets |
| Using `check_needs_rehash` without separate policy | Auto-downgrades strong hashes when writer is weaker | Separate config-difference check from true upgrade policy |
| Rolling back to a binary unable to read canary formats/costs | Upgraded users lose login access | Verify-before-write; roll back only to compatible builds |
| Cost allowlist accepts arbitrary values | Corrupt or malicious metadata causes DoS | Validate bounds and profiles before KDF |
| Expanding read allowlist without supplying RAM | Pods still OOM verifying high-cost hashes | Routing/admission and concurrency caps |
| Treating KDF OOM as wrong password | False account lockouts and masked infra faults | Classify unavailable; never increment failure count |
| Skipping verify whenever RAM is short | Critical authentication vulnerability | Fail closed, capable verify tier, or recovery |
| Switching Argon2id to fast SHA-256 under load | Loses offline guessing defense | Capacity management or approved rollback policy |
| Auto-rehashing all upgraded hashes down | Unnecessarily weakens offline protection | Keep strong hashes unless explicit risk decision says otherwise |
| Changing Argon2id `p` assuming obvious strong/weak order | Wrong cost comparisons, performance shifts | Dedicated benchmarks and profile reviews |
| Ending rollback as soon as 503s drop | Many canary hashes may still be unverifiable | Count accounts/cost buckets and verify readability |
| Omitting CAS in rehashing | Overwrites concurrent password resets | Versioned atomic updates and stale-state handling |
| Writing plaintext passwords to queues to fix hashes later | Creates new secret exposure store | Rehash only while password is valid in protected request |
| Disabling pepper/MFA during rollback | Creates authentication bypasses | Keep fail-closed and separate recovery |
| Measuring upgrade share by login count | Infrequent accounts get miscounted | Count actual credential records |
| Logging full verifiers when measuring cost | Increases credential leakage risk | Log aggregate metadata/cost buckets only |

## 21. Case Study Exercises

### Scenario A — Changing Config and Assuming Data Cost Dropped

An application raises Argon2id from 64 MiB to 128 MiB for new passwords. After a RAM error, engineering switches `memory_cost` in config back to 64 MiB and announces all current verifiers will verify at 64 MiB.

**Question:** Which assumption is wrong?

**Answer hint:** Already-written verifiers contain `m=131072`, so verification must use that exact parameter. Changing write policy does not turn old hashes into 64 MiB hashes. Read support plus sufficient resources or safe recovery are required.

### Scenario B — `needs_rehash` Downgrades Parameters

An account has Argon2id 128 MiB, t=3. After writer rollback to 64 MiB, t=3, the library returns `check_needs_rehash=True` and code immediately writes a new 64 MiB hash.

**Question:** Why should this logic change?

**Answer hint:** The API reports "differs from policy" rather than "hash is weak". Never auto-downgrade higher hashes just because write policy rolled back; use an independent upgrade policy evaluating parameters together.

### Scenario C — Old Build Cannot Read New Hashes

Image A lacks Argon2id v=19 support; Image B already wrote thousands of Argon2id PHC hashes. After an incident, the team rolls all traffic back to A.

**Question:** How should the rollout have been designed from the start?

**Answer hint:** Deploy read support for the new verifier before enabling writes, and validate the rollback image or a compatible verification path. Never downgrade formats of already-written accounts just so old code can run.

### Scenario D — OOM When Verifying Stored Hashes

Post-rollback, only some accounts registered during canary get 503s. Their hashes demand 128 MiB while reverted pods have a very low RAM cap.

**Question:** Should login return success if the password "looks valid"?

**Answer hint:** Absolutely not. Use adequately sized RAM workers or safe routing/admission with capped KDF concurrency; if unable to verify, return unavailable or use authenticated recovery.

### Scenario E — Rehash Collides With Reset

Login request A finishes verifying and prepares a baseline hash. Reset request B already set a different password. A writes unconditionally after B.

**Question:** Consequence and remedy?

**Answer hint:** A can invalidate the new password and restore the old password. Use CAS on credential version/verifier and never issue sessions from stale state.

### Scenario F — "Lowering `p` Definitely Increases Security"

Operations changes Argon2id `m=65536,t=3,p=2` to `m=65536,t=4,p=1` and concludes which is stronger solely by comparing `t`.

**Question:** Is that sufficient justification?

**Answer hint:** No. `p` alters lanes, `t` alters passes, and real effectiveness depends on implementation and resources. Threat modeling, benchmarks, and profile review are needed—not naive comparisons.

### Scenario G — Weak Old Hashes and Strong New Hashes Coexist

After a write-policy rollback, the DB holds Argon2id 32 MiB/2 passes, 64 MiB/3 passes, and 128 MiB/3 passes.

**Question:** Which accounts can upgrade automatically on login?

**Answer hint:** Within the illustrative `p=1` profiles, 32 MiB/2-pass hashes can rehash **up** to the 64 MiB/3 baseline after a valid password. 128 MiB/3 hashes should not auto-downgrade to baseline; baseline hashes stay unchanged. Every update uses CAS.

### Scenario H — Rollback Report Looks Only at p99

SRE sees login p99 drop and closes the incident. However, a small set of canary-hashed accounts still fail login because one replica lacks RAM.

**Question:** What control was missing?

**Answer hint:** Track readability **by credential cost bucket and by replica**, monitor 503/unsupported errors, and test logins using canary fixtures across every route—not just aggregate p99.

## 22. Pre-Release and Rollback Checklist for Parameter Changes

1. **Separate write/read/rehash/resource policies:** a rollback flag must not be mistaken for altering stored data.
2. **Respect one-way verifiers:** never edit `m/t/p`, `iterations`, or bcrypt cost inside old hashes to "change config".
3. **Verify-before-write:** every version/rollback path can verify the profiles that will be written.
4. **Declare approved profiles:** explicit algorithm/variant/version, salt/hash lengths, costs, and input policies.
5. **Bound resources:** parser/allowlists prior to KDF, concurrency caps, bounded queues, and RAM headroom.
6. **Decouple `needs_rehash` from upgrade decision:** differing parameters do not imply needing replacement; prevent post-rollback downgrades.
7. **Keep canary hashes valid:** readers continue supporting them or safe verification/recovery routes exist.
8. **Never fail open:** RAM shortages, KDF errors, malformed hashes, or unavailable peppers never grant access.
9. **Never count infra faults as wrong passwords:** classify 401/429/503 per policy while preventing account enumeration.
10. **Preserve exact salts and verifiers:** Argon2id/scrypt/bcrypt/PBKDF2 with the record's own parameters; never compare re-created hash strings.
11. **Account for all legacy traits:** Unicode, bcrypt 72-byte limit, PBKDF2 iterations, scrypt `N/r/p`, and pepper versions.
12. **CAS credential updates:** password resets/changes and rehashes increment `credential_version` and handle conflicts.
13. **Never bypass MFA/session controls:** password match alone never grants a session; check credential epoch when needed.
14. **Canary with guardrails:** p50/p95/p99, RSS, OOM, CPU, queues, 429/503, and policy-classified verify errors.
15. **Layered kill switch:** halt canary writes without disabling reads for already-existing formats.
16. **Measure by account:** count canary, baseline, and legacy verifiers, not just login requests.
17. **Test real faults and rollbacks:** use synthetic fixtures for all profiles, multi-replica clusters, restarts, malformed inputs, and low-RAM conditions.
18. **Protect secrets:** keep passwords, peppers, tokens, and full verifiers out of logs, telemetry, and crash dumps.
19. **Plan for unverifiable accounts:** dedicated capacity/routes or verified recovery, never forced SQL hash edits.
20. **Review and roll forward:** once stable, investigate root causes, re-benchmark, and schedule controlled parameter upgrades.

**Safe password hashing parameter rollback is never "flipping the cost number back in config and going back as before".** The system must preserve **readability of existing verifiers**, including hashes written during canary; separate **new-creation configuration** from **per-record verification cost**; enforce an **independent upgrade policy to avoid silently lowering offline guessing resistance**; and bound CPU/RAM before invoking KDFs. Combining compatible rollbacks, CAS, load limits, MFA, recovery policies, and per-hash-tier monitoring enables operations to restore service without breaking passwords or quietly weakening upgraded accounts.
