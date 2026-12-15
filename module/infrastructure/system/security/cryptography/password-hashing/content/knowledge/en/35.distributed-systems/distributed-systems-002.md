# Configuration Consistency

**Configuration consistency** in a distributed password hashing system ensures that all components serving an authentication function understand and enforce **the same security contract**, even across multiple processes, containers, servers, geographic regions, or staggered software releases. That contract covers **the policy for creating new password hashes**, **the allowlist of verifiable formats**, **Unicode-to-byte conversion rules**, **pepper/secret management**, **KDF cost limits**, **upgrade procedures**, and related login controls.

This article belongs to the **Distributed Systems** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module's goal is to store and verify passwords against **offline guessing**, distinguish one-way password hashing from general encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply per-record salts, tune cost, upgrade hashes, and protect the login flow. When scaling from one auth server to multiple replicas or regions, these mechanisms are no longer choices inside a single configuration file: **multiple service versions may create and verify password records concurrently**.

> **Core principle:** you must align **the policy for new records** and **the ability to understand old records**, while **never** applying a new policy to override the stored salt/cost of an existing password hash. Every record must carry sufficient metadata to be verified accurately. A node that does not yet support a new policy must not issue new records; a node running an older policy must never **rehash down to weaker protection** after another node has upgraded.

## 1. From One Auth Server to Multiple Replicas: What Changes?

An application starts with a single login process:

```text
Client -> Auth service -> Password database
                |
          Single KDF config
```

When scaled to multiple instances:

```mermaid
flowchart TB
    C["Client / password manager"] --> G["Gateway / load balancer"]
    G --> A["Auth node A: release r4"]
    G --> B["Auth node B: release r4"]
    G --> D["Auth node C: release r3"]
    A --> DB[("Password record store")]
    B --> DB
    D --> DB
    A --> K["Secret manager / KMS"]
    B --> K
    D --> K
    A --> R[("Distributed rate limiter")]
    B --> R
    D --> R
```

For the same account, a request may reach node A today, node C seconds later, and node B when the user resets their password. If nodes:

- Hash with **different algorithms or parameters**;
- Choose different **Unicode normalization** or encodings;
- Do not recognize a **PHC/bcrypt/legacy format** just written by another node;
- Use **different pepper keys** or lack access to a stored key version;
- Automatically rehash using each instance's own default cost;
- Have inconsistent KDF quotas, error fallbacks, or reset flows;

the result can be **intermittent login failures**, loss of recovery capability, security downgrades, account lockouts from racing rehashes, or DoS when a node receives an out-of-budget cost.

**Consistency does not mean every node must execute KDF operations in the exact same number of milliseconds.** Different machines vary in speed. What must match are **record read/write rules, acceptance conditions, security bounds, and rollout ordering**, while per-machine concurrency thresholds may differ to match available resources.

## 2. Distinguishing Four Types of "Configuration" Easily Confused

Not every value related to password KDFs must be identical across every record.

| State / Configuration Type | Example | How Must It Be Consistent? |
| --- | --- | --- |
| **Current creation policy** | New hashes use Argon2id, `m=65536 KiB, t=3, p=1` | Nodes **allowed to create new records** must follow the designated issuance policy; controlled rollout |
| **Per-record verification metadata** | Old record `bcrypt $2b$12$...` or Argon2id `m=32768` | Verifier uses the **record's exact metadata**, never substituting the new cost |
| **Accepted verification profiles** | Accept `argon2id-v2`, `bcrypt-v1`, `pbkdf2-sha256-v1` in verify-only mode | The login-serving fleet must recognize existing formats under a unified allowlist/guard |
| **Operational capacity guards** | KDF slots = 4 on low-RAM nodes, = 8 on high-RAM nodes; input/max work | Can **differ by node capacity**, but must meet approved protection levels and budgets |

Additionally, **secrets** like pepper keys are not "cost parameters"; **salts** are random per password hash and must **never** be identical across nodes or accounts.

### Important Example

Suppose the application's new policy is Argon2id `m=65536`. An account created a year ago has PHC:

```text
$argon2id$v=19$m=32768,t=3,p=1$<old-salt>$<old-tag>
```

Both nodes A and B use the current creation policy `m=65536`, yet **both must still verify that record using `m=32768` and the old salt**. After the password matches, a node may rehash to `m=65536` with a **new salt** via conditional update. If node B tried changing `m=32768` to `m=65536` in the record string without re-running the KDF, the old tag would no longer match.

**Conclusion:** valid variation across **records over time** is not configuration drift. Dangerous drift occurs when **nodes sharing the same role/policy scope** create or process records contrary to the system contract.

## 3. Threat Model for Configuration Drift

Configuration consistency is a security requirement, not merely a DevOps concern. Typical scenarios:

| Incident | Consequence | Common Cause |
| --- | --- | --- |
| One pod uses bcrypt cost 10, another uses cost 12 | New hashes vary in strength/cost by node | Different env vars, stale release |
| Old node only knows bcrypt; new node writes Argon2id | Logins succeed or fail depending on replica | Enabling new format writes before fleet-wide verifier upgrade |
| Node A uses NFC, B uses raw UTF-8 | Accented passwords intermittently fail | Differing library or text-profile config |
| Node A has pepper key v2, B lacks permission | Certain hashes fail verification on B | Misconfigured secret rollout / KMS ACLs |
| Old node calls `check_needs_rehash` against old cost | Strong hashes get rewritten as weak hashes | Missing anti-downgrade policy |
| Node receives PHC with huge `m` without validation | RAM/CPU exhaustion impacting whole cluster | Blindly trusting metadata |
| Redis rate limiter and fallback policy differ across nodes | Attackers find paths with more guesses | Inconsistent distributed guard configuration |
| One region does not update policy after rollback | New records or auth behavior diverge across regions | Missing multi-region compatibility mechanism |

### Drift Does Not Require an Active Attacker

Configuration drift can stem from:

1. Unsynchronized deployments, rolling upgrades, or canaries.
2. ConfigMap/secret mounts or caches not reloading uniformly.
3. Differing environment overrides across clusters/regions.
4. Differing Argon2/bcrypt/PBKDF2 libraries or Unicode versions.
5. Operations "temporarily" lowering cost on one node to handle load.
6. KMS key versions/permissions granted to only part of the fleet.
7. Binary rollbacks after new schemas/record formats have already been written.

**Not all drift can be inferred automatically from container image versions**: identical images with different environment variables, secret refs, feature flags, and system libraries can still behave differently.

## 4. Separating Creation Policy From Verifier Policy

A resilient design uses two independent policies:

**Creation policy:** specifies how to create **current** password hashes during signup, password change, password reset, or eligible rehash.

**Verification policy:** specifies the **list of permitted historical formats** and resource/input limits for each format when a user submits a candidate password.

```text
                     Password request
                            |
                            v
                    Read stored record
                            |
                            v
                Identify scheme and profile
                            |
                            v
               Validate record and KDF budget
                            |
                            v
                  Verify using OLD metadata
                         /           \
                       fail          match
                        |              |
                   no session          v
                                rehash eligible?
                                   /      \
                                  no      yes
                                  |        |
                                  |   CURRENT creation policy
                                  |   + NEW CSPRNG salt
                                  |        |
                                  |   CAS record update
                                  \      /
                                   v    v
                              MFA/session policy
```

**Never use creation policy to decide whether an old record "has the right password".** Old records were computed with their own salt/cost/encoding. Likewise, **never use a legacy verification policy to issue new hashes**: if a bcrypt adapter exists only for verification, it must never be callable from signup or reset.

### Rules on Every Node

- **Verify:** DB metadata → schema/cost checks → matching verifier.
- **Create:** approved current policy → unique CSPRNG salt → new encoded hash.
- **Rehash:** only after verified match, eligible profile, **permitted upgrade** target policy, and CAS write.
- **Error:** unavailable KDF or invalid record must fail closed; never fall back to `SHA256(password)` or drop pepper to keep logins working.

## 5. An Illustrative Configuration Contract

Configuration should have **explicit policy identifiers, validatable structure, and version constraints**. The YAML below is solely to explain the concept, **not a schema for any specific framework**:

```yaml
auth_password:
  config_schema_version: 2
  rollout_epoch: 17
  current_creation_policy: argon2id-v4

  creation_policies:
    argon2id-v4:
      scheme: argon2id
      version: 19
      memory_cost_kib: 65536
      time_cost: 3
      parallelism: 1
      salt_length_bytes: 16
      hash_length_bytes: 32
      text_profile: nfc-utf8-v1
      pepper_strategy: none

  accepted_verifiers:
    - profile_id: argon2id-v4
      mode: verify_and_rehash_if_older
    - profile_id: argon2id-v3
      mode: verify_only
    - profile_id: bcrypt-v1
      mode: verify_only
    - profile_id: scrypt-v1
      mode: verify_only
    - profile_id: pbkdf2-sha256-v1
      mode: verify_only

  resource_guards:
    max_request_body_bytes: 8192
    max_password_utf8_bytes: 1024
    max_encoded_record_bytes: 4096
    max_kdf_inflight_per_instance: 6
    max_waiting_kdf_requests: 24

  behavior:
    unknown_scheme: deny
    verifier_infrastructure_error: deny
    allow_downgrade_rehash: false
    rehash_write: compare_and_swap
```

**Notes on the meaning of the config:**

1. `rollout_epoch` is a **deployment management version**, not the Argon2 version inside PHC. The epoch can increment whenever approved policy content changes.
2. `creation_policies` describes only policies allowed for issuance; full legacy definitions belong in a controlled **verifier registry**.
3. `accepted_verifiers` does not mean every record is tried sequentially against all of them; each record selects **one verifier** matching its valid scheme/profile.
4. `pepper_strategy: none` represents the **no-pepper** case in this example; if pepper is used, reference a secret/key ID rather than embedding secrets in YAML.
5. `max_kdf_inflight_per_instance` is an **illustrative resource ceiling** that can vary by hardware. It does not by itself limit cluster-wide request volume.
6. The `m/t/p`, limits, and cost numbers are illustrative only; benchmark and verify against applicable security requirements.

### Config Does Not Alter Existing Password Record Metadata

If an old record uses Argon2id `m=32768`, updating config to `m=65536` **does not alter old records**. The verifier must still read `m=32768` from the PHC; only **after successful verification** and policy checks is a new record created with `m=65536`.

## 6. Self-Describing Records Enable Consistent Cross-Node Verification

An encoded hash should contain or reference enough information to reproduce the computation:

| Algorithm | Information Needed for Verify | Multi-Node Notes |
| --- | --- | --- |
| **Argon2id** | Scheme/version, `memory_cost` (KiB), `time_cost`, `parallelism`, salt, tag | PHC typically carries metadata; every node must support all `argon2id` variants to be read |
| **bcrypt** | Prefix/variant, cost, salt, and encoded hash | Libraries must agree on prefixes and legacy 72-byte truncation behavior |
| **scrypt** | `N`/`r`/`p`, `dklen`, salt, digest, and text profile | Low-level APIs often lack a standard record format; application must version it |
| **PBKDF2-HMAC** | PRF, iterations, `dklen`, salt, digest, and text profile | Never replace old iterations with current defaults; manage PRF allowlist |

Illustrative PHC example:

```text
$argon2id$v=19$m=65536,t=3,p=1$<base64-salt>$<base64-tag>
```

`m=65536` typically denotes **KiB**, i.e., **64 MiB**, not 65,536 bytes. Hashing with a fresh salt on every password change causes two records for the same password to **normally yield different tags**. This is correct; **never try to share salts across nodes to "make hashes identical"**.

### Beware Output Format Differences Between Libraries

Many Argon2 libraries use PHC, yet not all older library versions support the same parsing, character sets, limits, or variants. A `PasswordHasher` may accept `str` and encode UTF-8 automatically; low-level APIs may require `bytes`. Avoid double-hashing or encoding mismatches across Python, Java, Go, and Node.js.

**Do not compare algorithm names alone.** Test **real records in realistic formats** across every supported runtime version. For bcrypt, test `$2a$`/`$2b$` and 72-byte truncation behavior; for custom PBKDF2/scrypt, check JSON/schema, Base64, integer types, salt/tag lengths, and PRF.

## 7. Unicode/UTF-8 Is Distributed Configuration, Not Just a UI Issue

Passwords are Unicode strings to users, but password KDFs process **bytes**. Two nodes applying different pipelines can produce different byte sequences from the same visible text.

```text
Node A: Unicode -> NFC -> UTF-8 -> KDF
Node B: Unicode -> raw UTF-8 ------> KDF

"café" precomposed : c a f U+00E9
"cafe" + acute     : c a f e U+0301

Before NFC: bytes differ.
After NFC: many canonically equivalent forms converge to identical bytes.
```

**Rules:**

1. Define `text_profile` **per generation of password records**: e.g., `raw-utf8-v1`, `nfc-utf8-v1`. Never choose randomly per node or device.
2. When verifying, apply the stored profile; when creating new hashes, apply the currently approved profile.
3. Never automatically call `lower()`, `casefold()`, `trim()`, strip Vietnamese diacritics, or apply NFKC "to make login easier" without explicit policy. Those transformations can collapse distinct secrets into one.
4. Avoid decoders using `ignore`/`replace` that drop or alter characters; accept valid UTF-8 and handle malformed Unicode uniformly.
5. Enforce **byte limits** after applying the profile. For bcrypt, 72 **bytes** is not 72 characters; an emoji can consume 4 UTF-8 bytes.
6. Verify Unicode/runtime versions when upgrading libraries or shipping new mobile/backend builds, especially with historical data.

### Cross-Runtime Testing Example

```python
import unicodedata

composed = "caf\u00e9"
decomposed = "cafe\u0301"

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert (
    unicodedata.normalize("NFC", composed).encode("utf-8")
    == unicodedata.normalize("NFC", decomposed).encode("utf-8")
)
```

In real applications, tests should cover **Vietnamese diacritics, emoji, combining characters, whitespace, the bcrypt 72-byte boundary**, and non-sensitive test data. Never log raw user password bytes to investigate Unicode mismatches.

## 8. Salts Must Be Uniquely Random; Pepper Must Be Consistently Accessible

These two components behave very differently in distributed deployments.

### Salt: Must Not Be Made Identical Across Nodes

A salt is a **per-password-hash** random value, normally **not secret**. When creating a new hash, every node must use a trusted **CSPRNG** to generate a fresh salt or let the password KDF library generate one. When verifying, the node reads the salt from the password record. Never:

- Configure a `GLOBAL_SALT` environment variable shared by everyone;
- Derive salts from username, timestamp, IP, or node ID;
- Reuse an old salt when **creating a replacement hash** just to keep outputs matching the prior record;
- Try to synchronize PRNGs across nodes so two hash creations match.

**Salt variation across records is a security requirement**, not configuration drift.

### Pepper: Same Strategy, Exact Key Version

Pepper is a server-side secret **not** stored alongside the password hash. If the system uses an evaluated pepper scheme, every node verifying relevant records must be able to execute the **exact strategy and key version**. This does not necessarily mean every node holds the raw pepper in RAM: KMS/HSM or a key service with a controlled API contract can be used.

| Component | Required Consistency | Risk |
| --- | --- | --- |
| Pepper strategy/version | Record knows how to apply the corresponding key | Changing HMAC/KDF order breaks all verifications |
| Pepper key ID | Each record/policy identifies which version to look up | Node calls wrong key or lacks permission |
| KMS IAM/ACL | All nodes permitted to serve records have required permissions | Login works in region A, fails in region B |
| Rotation state | Old keys retained according to migration schedule | Deleting old keys before records upgrade locks users out |
| Failure policy | Never skip pepper when secret service fails | Fail-open breaks scheme soundness |

**Never use pepper as a "shared password" concatenated arbitrarily onto input** without proper design. Never log pepper, include raw pepper in config fingerprints or metrics, or replicate secrets over a message broker "for consistency".

## 9. Centralized Config Management Does Not Mean Instant Updates on Every Node

A centralized policy source (version-controlled config, GitOps, service configuration, or control plane) reduces drift, yet distributed deployments still experience:

- **Propagation delay:** one node sees a new version before another.
- **Cache TTL/hot reload:** some processes continue using a cached policy even after config files change.
- **Restart requirements:** libraries or worker pools only read configuration at startup.
- **Partial deployment:** only a subset of nodes receives a feature flag or secret.
- **Network partitions:** an isolated region may fail to receive new updates.
- **Rollbacks:** older application builds may not understand a newer config schema.

A stable design creates an **immutable configuration snapshot per request lifecycle** with an explicit version. Never reload half a policy mid-hash:

```text
Request starts -> obtain PolicySnapshot(version=17)
       |
       +-- validate/create/verify using snapshot + record metadata
       |
Request ends

Control plane publishes version=18 mid-request
       |
       +-- node validates/applies at managed transition point
       +-- new requests use version=18 once node is ready
```

**Config consistency is not password database consistency**: even with identical policy snapshots, asynchronously replicated user records across regions can still differ in freshness. Both problems require **separate** designs.

## 10. Versioning, Drift Detection, and Keeping Secrets Private

Each node can expose operational metadata about its **active policy snapshot**:

```json
{
  "service": "auth-service",
  "release": "r42",
  "config_schema_version": 2,
  "rollout_epoch": 17,
  "current_creation_policy": "argon2id-v4",
  "accepted_verifier_set": "legacy-set-2026-q4",
  "text_profile": "nfc-utf8-v1",
  "pepper_strategy_id": "pepperless-current",
  "config_digest": "sha256-of-canonical-public-policy",
  "readiness": "ready"
}
```

This is an **illustrative JSON**, not a public endpoint response. Such information should be exposed via **access-controlled internal monitoring**, never to Internet clients who could probe which algorithm an account uses.

### What Is the Config Digest Computed Over?

A fingerprint can be computed with `SHA-256` over **canonically ordered non-secret configuration**, such as scheme, cost, text profile, verifier list, and policy guardrails. It helps detect nodes running **different** configs, though:

- **Never feed raw pepper, API keys, or KMS credentials** into the data hashed or logged.
- **A digest does not authenticate config provenance**: an attacker could modify both the file and its digest without a trust mechanism. Signatures, access control, GitOps approvals, or protected distribution channels are needed.
- If nodes are allowed different **capacity limits** per hardware class, separate the **shared security policy** digest from the **resource capacity profile** digest to avoid false drift alerts.
- Matching digests also do not guarantee two KDF library builds process inputs identically; compatibility tests remain necessary.

**Version/epoch numbers are not cryptographic strength comparisons.** An organization may approve `argon2id-v4` to replace `bcrypt-v3`, but cryptographic strength cannot be deduced solely from numeric suffixes. An explicit **transition policy** is required.

## 11. Readiness Gates: Incompatible Nodes Must Not Serve Hash Creation Traffic

Nodes should validate configuration **at startup** and before reporting `ready`:

1. Is the config schema valid, version supported, and free of missing required fields?
2. Does `current_creation_policy` resolve to a single approved value, with KDF parameters within benchmarked profiles?
3. Are all verifiers needed for currently supported records installed?
4. Does the application's text profile and Unicode handling match policy?
5. Are pepper/KMS key IDs needed for permitted flows provisioned and accessible under operational conditions?
6. Do RAM/CPU/concurrency limits fit container memory limits and get enforced?
7. Do any environment variables or feature flags conflict between creation and verification policy?
8. Is the running policy version permitted by the rollout coordinator to handle **login, signup, and reset**?

**A failure in a dependency not needed for every action does not necessarily require taking the entire service unavailable.** Readiness can be split by capability, or nodes can handle safe requests in a designed degraded mode. However, for operations requiring pepper/MFA when that dependency is down, you must **fail closed for that operation**; never silently bypass security steps.

If a node cannot read a new hash format that another node has already started creating, **do not let that node accept logins for those records** and return false "wrong password" errors. Deploy verifiers first, or use explicitly designed routing/migration gates during the transition.

## 12. Python Example: Immutable Policy Snapshot and Configuration Validation

One approach is to load published configuration from a trusted channel, **validate once at startup**, and pass an **immutable** object into hashing or verification components. The example below omits the KDF itself to highlight policy management:

```python
from dataclasses import dataclass
from hashlib import sha256
import json


@dataclass(frozen=True)
class Argon2CreationPolicy:
    policy_id: str
    algorithm: str
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    salt_len_bytes: int
    tag_len_bytes: int
    text_profile: str


@dataclass(frozen=True)
class PolicySnapshot:
    rollout_epoch: int
    creation: Argon2CreationPolicy
    accepted_profiles: frozenset[str]
    max_password_bytes: int
    max_kdf_inflight: int


def validate_snapshot(p: PolicySnapshot) -> None:
    if type(p.rollout_epoch) is not int or p.rollout_epoch <= 0:
        raise ValueError("invalid rollout_epoch")
    if p.creation.algorithm != "argon2id":
        raise ValueError("unsupported current algorithm")
    if p.creation.policy_id not in p.accepted_profiles:
        raise ValueError("current policy must be verifiable")
    if p.creation.text_profile != "nfc-utf8-v1":
        raise ValueError("unsupported creation text profile")
    for x in (
        p.creation.memory_cost_kib,
        p.creation.time_cost,
        p.creation.parallelism,
        p.creation.salt_len_bytes,
        p.creation.tag_len_bytes,
        p.max_password_bytes,
        p.max_kdf_inflight,
    ):
        if type(x) is not int:
            raise TypeError("policy numbers must be integers")

    # Illustrative bounds for a benchmarked environment, not a universal standard.
    if not (16384 <= p.creation.memory_cost_kib <= 262144):
        raise ValueError("memory outside approved range")
    if not (1 <= p.creation.time_cost <= 10):
        raise ValueError("time_cost outside approved range")
    if not (1 <= p.creation.parallelism <= 8):
        raise ValueError("parallelism outside approved range")
    if not (16 <= p.creation.salt_len_bytes <= 32):
        raise ValueError("salt length outside approved range")
    if not (16 <= p.creation.tag_len_bytes <= 64):
        raise ValueError("tag length outside approved range")
    if not (1 <= p.max_password_bytes <= 4096):
        raise ValueError("input limit outside approved range")
    if not (1 <= p.max_kdf_inflight <= 32):
        raise ValueError("concurrency outside approved range")


def public_policy_digest(p: PolicySnapshot) -> str:
    # NEVER pass pepper, API keys, reset tokens, or passwords here.
    # Canonicalize non-secret fields to compare configs across nodes.
    value = {
        "epoch": p.rollout_epoch,
        "policy_id": p.creation.policy_id,
        "algorithm": p.creation.algorithm,
        "m": p.creation.memory_cost_kib,
        "t": p.creation.time_cost,
        "p": p.creation.parallelism,
        "salt_len": p.creation.salt_len_bytes,
        "tag_len": p.creation.tag_len_bytes,
        "text_profile": p.creation.text_profile,
        "accepted": sorted(p.accepted_profiles),
        "max_password_bytes": p.max_password_bytes,
    }
    canonical = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return sha256(canonical).hexdigest()


SNAPSHOT = PolicySnapshot(
    rollout_epoch=17,
    creation=Argon2CreationPolicy(
        policy_id="argon2id-v4",
        algorithm="argon2id",
        memory_cost_kib=65536,
        time_cost=3,
        parallelism=1,
        salt_len_bytes=16,
        tag_len_bytes=32,
        text_profile="nfc-utf8-v1",
    ),
    accepted_profiles=frozenset({
        "argon2id-v4", "argon2id-v3", "bcrypt-v1",
        "scrypt-v1", "pbkdf2-sha256-v1",
    }),
    max_password_bytes=1024,
    max_kdf_inflight=6,
)

validate_snapshot(SNAPSHOT)
print(SNAPSHOT.rollout_epoch, public_policy_digest(SNAPSHOT))
```

**Reading the example accurately:**

- `frozen=True` prevents normal reassignment of dataclass fields; it reduces accidental mutation within a request. It is **not an absolute security boundary** or a cryptographic signature certifying configuration.
- `public_policy_digest` uses `SHA-256` to **detect differences in non-secret config**, not to hash user passwords. Passwords still require Argon2id/bcrypt/scrypt/PBKDF2 with salts and costs.
- The snapshot contains no pepper secret. If real config holds secret references, classify what can be emitted to metrics and enforce proper permissions.
- The validator shows **illustrative** ranges, not proof that those values give sufficient protection. Test `m/t/p` combinations against actual RAM/concurrency limits.
- In deployments with multiple capacity classes, `max_kdf_inflight` may differ per node. Separate the **security policy digest** from the **capacity profile digest** instead of forcing every node to share one number.
- Signatures or authenticated distribution channels establish trust that a policy was issued by the organization. A self-computed hash string alone cannot prove provenance.

### Is the Snapshot the Only Thing the Verifier Reads?

No. For old records, the verifier needs the **actual parameters from the record**, accepted only if the record is in the allowlist and within proper resource bounds. The snapshot supplies **acceptance rules / version source**; the password record supplies the **salt/cost used to compute the tag**.

## 13. Example: Binding Argon2id Creation Policy With the Active Verifier

Suppose a Python application uses `argon2-cffi`. Consistent configuration for **new hashes** can use the high-level API as follows:

```python
import unicodedata
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)

# SNAPSHOT was constructed and validated at startup in the prior example.
creation = SNAPSHOT.creation
hasher = PasswordHasher(
    memory_cost=creation.memory_cost_kib,
    time_cost=creation.time_cost,
    parallelism=creation.parallelism,
    salt_len=creation.salt_len_bytes,
    hash_len=creation.tag_len_bytes,
    type=Type.ID,
)


def create_password_hash(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("expected str")
    normalized = unicodedata.normalize("NFC", password)
    utf8_bytes = normalized.encode("utf-8", "strict")
    if not (1 <= len(utf8_bytes) <= SNAPSHOT.max_password_bytes):
        raise ValueError("invalid password length")
    # PasswordHasher generates a fresh salt automatically, using UTF-8 for Python str.
    return hasher.hash(normalized)


def verify_argon2id_password(
    password: str, stored_phc: str, stored_profile: str
) -> bool:
    if stored_profile != "nfc-utf8-v1":
        return False  # Other legacy profiles require their matching adapter.
    normalized = unicodedata.normalize("NFC", password)
    if len(normalized.encode("utf-8")) > SNAPSHOT.max_password_bytes:
        return False
    try:
        # Production: preflight must validate PHC scheme/size/m,t,p
        # BEFORE calling verify(), because cost comes from stored_phc.
        return bool(hasher.verify(stored_phc, normalized))
    except VerifyMismatchError:
        return False
    except (VerificationError, InvalidHashError):
        # Fail closed; classify technical errors server-side.
        return False
```

**Important safety note on the example:** **parsing/validating PHC before KDF** is represented only by a comment, with no implementation shown. Do not copy this snippet into a production endpoint without the guard. Bound `m/t/p`, record byte length, and scheme type on the **encoded hash** using a vetted parser/library before letting the verifier allocate memory. Rate limits, concurrent KDF limits, safe public errors, and MFA are also required.

In `argon2-cffi`, `hasher.verify(stored_phc, password)` uses the **parameters and salt from the stored PHC**, even if `hasher`'s current configuration differs. Conversely, `hasher.hash(password)` creates a new record using the **configured creation policy** and a new salt. That is the exact boundary to keep consistent across nodes.

**Never compare directly** via `hasher.hash(candidate) == stored_phc`: each creation uses a new salt so outputs normally differ even when the password is right.

## 14. Rolling Upgrade: The "Readable First, Writable Later" Order

A policy change plan must account for the period when two service versions run side by side. **This is when drift happens most easily**, even with automated deployments.

```text
Phase 0: Old fleet
  Read: bcrypt-v1, argon2id-v3
  Write: argon2id-v3

Phase 1: Deploy new VERIFIER to all nodes
  Read: bcrypt-v1, argon2id-v3, argon2id-v4
  Write: argon2id-v3 (new creation NOT yet enabled)

Phase 2: Confirm entire fleet reads v4 and has capacity
  Read: bcrypt-v1, argon2id-v3, argon2id-v4
  Write: argon2id-v4 (controlled feature flag)

Phase 3: Rehash on login, following transition policy and CAS
  Read: same as Phase 2
  Write: argon2id-v4
  Rehash: v3/legacy -> v4 when eligible

Phase 4: Planned legacy retirement
  Read: v4 + still-permitted legacy
  Write: v4
```

### Not Just "Flipping One Environment Variable"

If v4 creation is turned on in 10% of nodes before the remaining 90% can verify v4, an account whose password was just reset via a new node **may fail to log in when the next request hits an old node**. Raising cost within the same scheme sometimes still verifies because records are self-describing, whereas changing **scheme, variant, text profile, or pepper strategy** may require upgrading libraries or keys first.

**Feature flags must be controlled:** a `write_new_hashes=true` flag must not activate on a newly started pod merely because it has the new image; it should be conditioned on the whole fleet reaching **read-compatible** state, including standby regions used in failover.

### Canary Does Not Mean Permanent Compliance

During a canary, two creation policies can be accepted **briefly** if that is an approved decision and all verifiers can read both. Once cutover is declared complete, a node still creating old-cost hashes is **drift requiring an alert**. Distinguish **intentional mixed deployments** from **unplanned stale configuration** via rollout epochs, feature flags, and clear deadlines.

## 15. Preventing Rehash Loops and Downgrades Across Replicas

Suppose:

```text
Node A: current m=65536 KiB, t=3
Node B: current m=32768 KiB, t=3

User logs in via A: record m=32768 -> rehash up to m=65536
User logs in via B: node B calls check_needs_rehash()
                  sees m=65536 DIFFERS from B's default
                  -> rehash down to m=32768
User logs in via A: upgrades again...
```

Many libraries provide `check_needs_rehash` to answer **"does this hash match the hasher's current parameters?"**. That function does not necessarily know **which policy is stronger**, and algorithms lack a simple single scalar comparing Argon2id to PBKDF2.

### Anti-Downgrade Rules

1. Maintain a managed **transition graph/allowlist**: e.g., `bcrypt-v1 -> argon2id-v4` and `argon2id-v3 -> argon2id-v4`; **disallow** `argon2id-v4 -> argon2id-v3`.
2. Old nodes must not rehash records with a policy ID newer than they understand.
3. Rehash only when the **record verified successfully**, the old profile is trustworthy enough, and the transition is approved.
4. Write hashes with **CAS** to avoid overwriting concurrent resets or password changes.
5. Audit both **`migration_skipped_downgrade`** and **`rehash_committed`**, not just "login success".

```python
# PSEUDOCODE: a managed transition table, not comparing raw m/t/rounds numbers.
APPROVED_UPGRADES = frozenset({
    ("bcrypt-v1", "argon2id-v4"),
    ("scrypt-v1", "argon2id-v4"),
    ("pbkdf2-sha256-v1", "argon2id-v4"),
    ("argon2id-v3", "argon2id-v4"),
})


def may_rehash(old_policy_id: str, current_policy_id: str) -> bool:
    return (old_policy_id, current_policy_id) in APPROVED_UPGRADES


assert may_rehash("argon2id-v3", "argon2id-v4")
assert not may_rehash("argon2id-v4", "argon2id-v3")
assert not may_rehash("unknown", "argon2id-v4")
```

**This table is necessary, not sufficient.** If legacy bcrypt truncated inputs at 72 bytes or the old text profile is ambiguous, a "successful" verification may not prove all bytes of the candidate password were checked. In that case, **require setting a new password through a secure flow** rather than blindly rehashing the full long candidate.

### Policy Version and Record Version Differ

- **Rollout epoch / policy version:** governs which hash type nodes may issue.
- **Password record version:** supports **CAS** when a record is modified concurrently by reset/change/rehash.
- **Credential version:** can drive session revocation when the authentication secret changes. Rehashing to change only how the same password is stored **need not** invalidate all sessions.

Do not overload a single version variable to infer all of these without explicit definitions.

## 16. CAS and Password Record Consistency During Password Changes

Configuration consistency cannot replace proper transactions. A login request performing a rehash can race with a reset:

```text
t0 Login A reads H_old, credential_version=5, record_version=10
t1 A verifies H_old matches, begins computing H_upgrade
t2 Reset B is verified, writes H_reset, credential_version=6,
   record_version=11, COMMIT
t3 A attempts to write H_upgrade unconditionally
   -> if blind UPDATE, H_reset is overwritten
```

One defense is a conditional update on **record revision** or the old hash value:

```sql
-- PSEUDOCODE SQL; adapt to actual schema and transactions.
UPDATE users
SET password_hash = :new_hash,
    hash_policy_id = :new_policy_id,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :version_read_at_verify
  AND password_hash = :hash_read_at_verify;

-- row_count = 1: rehash committed.
-- row_count = 0: record changed, DO NOT overwrite.
```

Every **reset/change** operation must also uphold version rules and invalidate sessions/tokens per policy. When CAS returns 0, do not retry blindly with the stale `H_upgrade`. If proceeding to issue a session based on the just-verified login, **read/check the current credential version consistently**; never let a password replaced at t2 serve as the basis for an unrestricted session at t3.

### Data Replication Differs From Policy Replication

In database clusters with read replicas or active-active multi-region setups, a node may see an **old password record** after a reset committed elsewhere. Even when **configs are completely identical**, a node can still accept a changed password:

```text
Region A: password reset -> H_new committed
Region B: read replica still holds H_old for a few seconds
Login at B with old password -> verifier matches H_old
```

**Risk mitigation:** design read-after-write / strong reads at sensitive authorization points, or validate a credential version/revocation state from a sufficiently consistent source before issuing a session. Querying an asynchronous replica may suit many data types, but **should not be assumed** safe for deciding whether a just-revoked password is still valid.

**Never claim that uniform GitOps configuration alone makes session revocation and password changes consistent.** Those are separate transaction and data-consistency requirements.

## 17. Multi-Region: Config Propagation Delay and Permitted Operation Levels

Across two auth regions, a control plane may distribute policy:

```mermaid
flowchart TB
    P["Policy control plane: epoch 18"] --> CA["Config cache: Region A"]
    P --> CB["Config cache: Region B"]
    CA --> A["Auth replicas Region A"]
    CB --> B["Auth replicas Region B"]
    A --> DA[("Credential store A")]
    B --> DB[("Credential store B")]
    DA <-->|"replication (consistency contract)"| DB
    A --> K["Pepper/KMS"]
    B --> K
```

**A partition** can leave region B on policy snapshot 17 while region A uses 18. Explicit rules are needed, for example:

| Region State | Decision to Consider | Condition |
| --- | --- | --- |
| Region B is on epoch 17 but **can read epoch 18 formats**, old creation still temporarily allowed | Allow verification; may temporarily keep creating under old policy within an approved window | Drift alert, expiration deadline, prevent downgrade |
| Region B **cannot read new format** already written elsewhere | Do not serve logins for those records until compatible | Protective routing or disable read-incompatible nodes |
| Region B missed a mandatory policy update / emergency revocation | Restrict or reject sensitive actions per fail policy | Never retain stale cache indefinitely after emergency revocations |
| New pepper key not yet ready in B | Do not verify records needing that key; fail closed | Provision keys before enabling hash creation with new key |
| DB in B has stale auth data relative to reset in A | Verify credential version with a sufficiently consistent source | Avoid accepting changed passwords |

**No single consistency level fits every organization.** Depending on risk, an application may temporarily accept an older policy within a bounded window to maintain availability; however, operations like **removing MFA, resetting passwords, changing recovery channels, or granting admin** may demand stricter guarantees.

### Policy Consistency Does Not Require a Global KDF Counter

Argon2id/scrypt parameters apply to **verifying individual records**; ordinarily no cross-node transaction is needed to permit a KDF run. By contrast, **service-wide rate limits** require shared state or explicit budget allocation, otherwise permitted requests can multiply with replica count. That is a related problem distinct from **policy version** consistency.

## 18. Resource Limits: Policy Must Be Uniform, Per-Node Capacity May Differ

A security configuration cannot be separated from **safe execution capacity**. Argon2id/scrypt actively consume RAM, while bcrypt/PBKDF2 primarily consume CPU; concurrent requests can overload a service even when each individual verify is configured properly.

### Estimating Argon2id RAM

Suppose policy uses Argon2id `memory_cost=65536 KiB`, equivalent to **64 MiB primary working memory per verification**. If one process runs 12 verifications concurrently:

\[
12 \times 64\ \mathrm{MiB} = 768\ \mathrm{MiB}.
\]

This figure **excludes** heap, thread stacks, runtime, allocator, DB connections, HTTP buffers, and OS overhead. On a pod with a 1 GiB memory limit, 12 slots may be too high. Two nodes both enforcing Argon2id `m=65536` may need **different KDF slot counts** due to differing physical RAM.

| Control | Required Consistency | Can Differ Per Node? |
| --- | --- | --- |
| Algorithm/cost for new records | Approved policy | Do not arbitrarily change for weak nodes |
| Upper bound on cost **allowed for verification** | Security/resource ceiling compatible with supported records | Nodes may be tiered, but never cause erratic login failures |
| KDF in-flight slots | Always capped, never unbounded | Yes, per memory/CPU limits |
| Queue depth and timeout | Disallow unbounded backlogs | Yes, per SLO and capacity |
| Source/identifier rate limits | System-wide quota goals and anti-enumeration | Must have consistent semantics; per-node counters are not automatically global |
| Invalid record/secret handling | Fail closed, never fall back to fast hashes | No |

### Never Use "Weaker Node Lowers New Hash Cost"

That is the wrong optimization: a low-RAM node secretly creates Argon2id `m=8192` while others create `m=65536`; users routed to the weak node receive weaker offline protection. Better solutions are:

- Lower **concurrency** or worker count on smaller nodes;
- Enforce **admission control** before KDF execution;
- Apply bounded queues, timeouts, and backpressure;
- Adjust cluster capacity or select a policy suitable **across all nodes permitted to create records**;
- Exclude under-resourced nodes from serving high-cost KDF workloads if they lack capacity.

For systems with **multiple hardware classes**, vetted **capacity classes** and intentional routing can be defined. Never let individual nodes pick weak algorithms when CPU/RAM gets busy.

### Validate Record Cost Before Computing

Stored password records may contain Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt rounds, or PBKDF2 iterations. The verifier must validate **types, format, upper bounds, salt/tag lengths, and the scheme allowlist** before allocating CPU/RAM. A record with `m=999999999` or `iterations=999999999` must never force a node into a massive computation merely because it "came from the DB".

**Never treat a PHC string or DB metadata as a privileged configuration directive.** It is untrusted input to an approved verifier, after passing guards.

## 19. Failure Modes: Inconsistency During Failures Is More Dangerous Than Normal Operation

Some divergences only surface during faults:

| Event | Wrong Reaction | Explicitly Designed Reaction |
| --- | --- | --- |
| Node fails to load current policy | Fall back to old default cost or `SHA256(password)` | Fail startup/readiness for functions needing policy, or hold valid snapshot within permitted lifetime |
| KMS fails to return the right pepper key version | Drop pepper and still grant logins | Fail closed for operations needing the key; log audited technical incident |
| Legacy verifier missing library | Try other algorithms until one matches | Deny access for unsupported records; coordinate rollout/recovery |
| Config service disconnects | Use cached config indefinitely | Use versioned/expiring last-known-good if policy permits; restrict sensitive ops past expiry |
| PHC cost exceeds node ceiling | Start KDF and OOM | Reject pre-KDF, report technical fault; issue no session |
| Redis limiter unavailable | All logins fail open with unbounded KDF | Degraded mode with per-action quota/capacity guards and telemetry |
| DB read replica lags after password reset | Accept changed password and issue session | Read/query credential version from sufficiently consistent source before granting access |
| Code rollback after v4 hashes were created | Old nodes return "wrong password" for v4 | Keep compatible verifiers or avoid rollbacks unsupported by issued records |

### Last-Known-Good Requires a Contract

A locally cached policy snapshot can let the system **keep verifying** during a control-plane outage. Conditions required:

1. The snapshot was previously **source-authenticated** and validated.
2. It carries an epoch and **expiration** lifetime/condition appropriate to risk.
3. It never permits creating **new hashes weaker** than an already enforced current policy.
4. It supports required record formats or rejects in a controlled manner.
5. When an emergency policy revokes a key/algorithm, a mechanism exists to prevent stale caches from persisting indefinitely.
6. Degraded mode is metered and alerted; it must never quietly become permanent normal configuration.

**No single fail-open/fail-closed choice fits every request.** Viewing a public resource and deleting an admin security key carry different risks. Yet whenever mandatory evidence cannot be verified, **never grant access** just because a dependency failed.

### Internal Error Codes Differ From External Responses

Internally, the service can classify `UNSUPPORTED_PROFILE`, `COST_OVER_LIMIT`, `KMS_UNAVAILABLE`, `STALE_POLICY_EPOCH`, and `CAS_CONFLICT`. However, HTTP responses must not leak **which algorithm an account uses or whether the account exists**. Use generic authentication-failure messages—or temporary-service errors where context-appropriate—consistently across all nodes to avoid creating an **account enumeration oracle**.

## 20. Drift Monitoring: What to Measure to Verify Configuration Consistency

You cannot conclude "the fleet is consistent" just because Kubernetes reports every pod healthy. Compare **what nodes are actually running** against the **desired policy epoch** and the records actually created.

| Illustrative Metric / Event | Meaning | Avoiding Sensitive Data |
| --- | --- | --- |
| `auth_policy_epoch{region,release,epoch}` | Shows which epoch node groups run | Never attach username |
| `auth_policy_digest_mismatch_total` | Detects non-secret policy differences within the same group | Digest covers only secret-free config |
| `auth_node_read_compatible{scheme,release}` | Whether node can verify required formats | Never expose via public endpoints |
| `auth_hash_created_total{policy_id,region}` | Catches nodes still creating hashes under old policies | Policy ID only, no raw hashes |
| `auth_hash_rehash_total{from,to,outcome}` | Tracks upgrades / skips / blocked downgrades | Low cardinality; no per-user labels |
| `auth_password_verify_duration_ms{scheme,profile}` | Compares KDF cost across nodes | No passwords or identifiers |
| `auth_kdf_inflight{instance}`, `auth_kdf_queue_depth` | Evaluates capacity and overload | Resource data only |
| `auth_kdf_resource_errors_total` | Detects over-limit costs, OOM, timeouts | Reason class only, never log full PHC |
| `auth_pepper_key_access_errors{region,key_id}` | Validates secret rollout permissions | Non-secret key ID only; never raw pepper |
| `auth_credential_stale_read_total` | Detects reading stale records/versions | Access-controlled correlation ID |

### Actionable Alerts

- **Post-cutover:** records still being created under old policies → inspect pods/releases/feature flags.
- **Differing config digests** across two nodes in the same capacity class / policy epoch → inspect config distribution.
- **Node cannot read new records** → stop routing affected traffic to it and inspect verifier rollout.
- **Rehash downgrade blocked** → identify the stale node rather than merely incrementing a counter.
- **KMS access error in one region** → fix permissions/key versions before enabling hash creation with the new key.
- **Rising p95/p99 KDF, RSS, or queue depth** → reduce concurrency in a controlled way; never lower cost.
- **Rising post-reset login errors** → inspect data replication lag, credential versions, and token/session invalidation.

**Never use email, username, password, raw encoded hash, reset token, or pepper as metric labels.** Sensitive data can linger in dashboards, log collectors, and APM; prefer policy ID, release, region, status, and error category. Credential-change audits should use correlation IDs with strict access control and retention.

### Three Levels of Rollout Confirmation

**Desired:** the management system published policy epoch 18.

**Observed:** every node reports running snapshot epoch 18, the proper verifier set, and provisioned secrets.

**Effective:** password hashes are **actually being created** under policy 18, no downgrades occur, login verification works across all supported versions, and the system remains within resource budgets.

Checking desired state alone is insufficient. A node can report version 18 while an older library produces a different format or a leftover flag still defaults to legacy bcrypt creation.

## 21. Test Matrix and Practical Scenarios

### Cross-Node / Cross-Region Test Matrix

| Test Case | Expected Behavior |
| --- | --- |
| Nodes A and B use same creation policy, hash same password | Hashes **normally differ** due to fresh salts; each verifies cleanly on both nodes |
| Node A creates new Argon2id PHC, node B has compatible verifier | B verifies using the PHC's salt/cost, without needing matching creation defaults |
| Node B lacks new verifier | B **must not receive** traffic requiring that format at cutover; rollout blocked |
| Nodes A/B receive composed/decomposed Unicode | Converted to bytes using the **record's text profile**, producing consistent results |
| Node A has pepper key v2, B lacks permission | Gate blocks creating v2 hashes; verify failures must fail closed |
| Same policy on machines with different RAM | Hash cost is not lowered; KDF slots match node capacity |
| Old node tries to rehash a new hash | No downgrade; metric/alert emitted |
| Two nodes log in / rehash the same account | CAS prevents overwriting each other |
| Login rehash races with password reset | CAS does not overwrite reset; session issuance checks credential version |
| Region B read replica still holds old hash after reset in A | Stale credential not used to issue unrestricted full sessions |
| Config service unavailable | Last-known-good / fail policy enforces version and expiry with alert |
| KMS unreachable | Never drops pepper; never grants access without proof |
| Argon2id PHC `m/t/p` exceeds ceiling | Rejected before allocating memory-heavy KDF |
| Huge PBKDF2 record iterations | Rejected, preventing CPU exhaustion |
| Large scrypt `N/r/p` or invalid format | Rejected before KDF, no guessing other algorithms |
| Legacy bcrypt with password > 72 bytes | Handled per historical profile; no blind rehash of unverified tail |
| Redis rate limiter outage | Degraded mode enforces resource guards and never allows unlimited guesses |
| Logout / session revocation after password change | Sessions and credential version reflect new state per consistency contract |
| Binary rollback after new records exist | Running version must still read already-issued formats |
| Audits/metrics under load | Contain no plaintext, full password hashes, OTPs, raw tokens, or pepper |

**Crucial point of the first test:** two nodes generating different hashes for the same password **is not configuration drift**. Random salts must differ. What to check is that **encoded hashes reflect the same policy and verify across nodes**.

### Golden Test Vectors and Library Compatibility

In test environments, you may use a **fixed dummy password** and **fixed salt solely for test vectors**, to confirm implementations produce or verify identical outputs under deterministic parameters. This is invaluable when upgrading libraries or runtimes. **Never use fixture static salts in production.**

Test vectors should cover:

1. Argon2id PHCs across fleet-supported versions/`m/t/p`.
2. Valid bcrypt prefixes/costs, the 72-byte boundary, and Unicode inputs.
3. scrypt `N/r/p` and PBKDF2-HMAC PRF/iterations/salt/tag with custom schemas.
4. NFC/NFD, Vietnamese diacritics, emoji, whitespace, and malformed inputs.
5. Mismatches, corrupted records, unsupported schemes, resource-limit errors, and KMS outages.

**Do not compare hash outputs alone** when APIs use random salts: for new hashes, compare **policy metadata, salt uniqueness, and cross-verification**. For fixed-salt fixtures, compare expected digests to catch encoding or algorithm behavior changes.

### Practical Scenario: Intermittent Logins After Autoscaling

**Hypothetical scenario:** a multi-region system has six auth replicas. Security decides to migrate current policy from bcrypt to Argon2id `m=65536 KiB, t=3, p=1`. During rollout:

- Nodes A/B run the new release, creating Argon2id PHCs and normalizing passwords to NFC.
- Nodes C/D run the old release, understanding only bcrypt; they still create low-cost bcrypt on password reset.
- Nodes E/F run new code with stale env vars, creating Argon2id `m=32768` and rehashing to node defaults.
- Region B lacks read permission on the new pepper key version (some older records require pepper).
- Region B's DB reads from an asynchronous replica, occasionally lagging several seconds after reset.
- Gateway rate limits apply by IP, yet legacy mobile endpoints bypass via another gateway.

An account can log in on A, get rejected for wrong password on C, be downgraded to lower cost through E, and sometimes still verify with an old password right after a reset in region B.

#### Layer-by-Layer Analysis

| Symptom | Root Cause | Fix |
| --- | --- | --- |
| C cannot verify Argon2id PHC | Creation enabled before read compatibility | Deploy verifiers fleet-wide first |
| E creates `m=32768` hashes | Env/config drift | Policy snapshot + epoch/digest + cutover gate |
| E rehashes down to lower cost | Missing transition allowlist | Prevent downgrades, CAS, monitor policy ID |
| NFC diverges from raw UTF-8 | Inconsistent text-profile input path | Version text profile on records, cross-runtime vectors |
| Region B lacks pepper key | KMS permissions not distributed | Provision/verify keys before enabling new write policy |
| Logins succeed with old password after reset | Data replication lag | Read credential version from sufficiently consistent source |
| Mobile API allows different guess counts | Incomplete gateway/rate-limit coverage | Cover all entry points, share/enforce budgets |

#### Ordered Remediation Plan

**Step 1 — Stop creating incompatible records:** temporarily disable the new creation policy on non-compliant nodes or steer traffic per approved policy, without lowering the security of already-issued hashes.

**Step 2 — Upgrade verification capability:** every node permitted to handle logins must understand the new Argon2id, supported legacy bcrypt, and matching text profiles.

**Step 3 — Standardize config:** use rollout epochs, policy IDs, signed/controlled distribution, startup validation, and non-secret digest comparisons; tier capacity profiles by hardware.

**Step 4 — KMS/pepper:** ensure all nodes serving peppered records hold permissions for required key versions. Never drop pepper on key errors; set alerts.

**Step 5 — Protect credential reads/writes:** rehash only after verification, use CAS against reset races, and require sufficient read consistency before issuing sessions when credential versions change.

**Step 6 — Load benchmark:** keep creation-policy cost identical, adjusting KDF slots/queues to each node's RAM. Unify rate limiting and guard all login/reset paths.

**Step 7 — Canary/cutover:** enable new policy hash creation only once the entire fleet is read-compatible, monitoring effective hash creation, login errors, latency, blocked downgrades, and per-region drift.

#### Discussion Questions

- Do two Argon2id hashes with different salts and the same `m/t/p` prove drift? Why or why not?
- If B only has a bcrypt verifier while A just created Argon2id, in what deployment order should this be fixed?
- Why can comparing `check_needs_rehash` only against local defaults cause a downgrade loop?
- Does a missing pepper key version in KMS cause a **secret configuration** issue or a cost-parameter issue?
- Why is read replica lag after a reset a different problem from policy epoch drift?
- Why must `memory_cost` never be lowered when a pod nears OOM?
- Which metrics prove a policy is effective in **actually created** records rather than just sitting in a config file?

## 22. Misconceptions, Checklist, and Self-Check

### Common Misconceptions

**"Every node must generate the same hash for a password."** False. Unique CSPRNG salts make new hashes differ; what must match are the scheme/policy and cross-verification capability.

**"Changing default cost on all nodes automatically upgrades old hashes."** No. Verifiers read salt/cost from old records; rehashing requires a verified password and a fresh salt.

**"Having Redis/Kubernetes/ConfigMaps guarantees all nodes are consistent."** No. Caches, feature flags, releases, secret permissions, and propagation delays still create drift.

**"Current creation policy is the same as verification policy."** No. A system may create new Argon2id hashes while still verifying legacy bcrypt/scrypt/PBKDF2 under a bounded allowlist.

**"Lowering cost on small nodes makes the system flexible without hurting security."** No. Hashes created on small nodes have weaker offline resistance; manage **concurrency/capacity** instead.

**"Updating the policy epoch means password records have been migrated."** No. An epoch is deployment governance metadata, not an operation that rehashes all records.

**"Enabling `check_needs_rehash` on every release always improves security."** No. Older nodes can rehash down to lower costs without a transition order.

**"Different hashes between two nodes mean an encoding bug."** No. Distinguish random salts from byte-encoding mismatches; compare fixed-salt test vectors **only in test environments** when needed.

**"Matching config digests guarantee matching secrets and libraries."** No. Digests over non-secret policy do not verify KMS access, binary behavior, or DB data.

**"Using Argon2id removes the need to limit concurrent verifications."** No. Memory-hardness makes each guess expensive for offline attackers **and** consumes server RAM under floods.

**"GitOps prevents logins with old passwords after a reset."** No. That is a data consistency / credential version and session issuance problem.

**"If KMS fails in one region, we can skip pepper."** No. Fail closed for key-dependent methods and maintain safe operational/recovery procedures.

**"Rolling back the image rolls back new password hashes."** No. Committed records remain, so rolled-back software must still read them or follow a compatibility plan.

**"Once config is consistent, per-node rate limiters are global."** No. Distributed request counters need shared state or deliberate allocation.

### Implementation Checklist

- [ ] A single **current creation policy** or time-bounded approved canary policies?
- [ ] An explicit list of **accepted verifier profiles**, separated from permission to create new hashes?
- [ ] Do password records store complete scheme/version, salt, cost, tag, text profile, and pepper key ID if applicable?
- [ ] Do all nodes verify **using record metadata** without recomputing old hashes with new default costs?
- [ ] Are salts generated uniquely per record with a **CSPRNG**, never shared across nodes or accounts?
- [ ] Are Argon2id `m/t/p`, bcrypt cost/72 bytes, scrypt `N/r/p`, and PBKDF2 PRF/iterations validated and benchmarked?
- [ ] Are **policy version, rollout epoch, immutable snapshots**, schema validation, and authenticated/authorized config sources in place?
- [ ] Is **desired / observed / effective** policy observed, separating the security digest from the capacity profile?
- [ ] Is **verifier-first** deployed before enabling new hash formats or pepper strategies?
- [ ] Do read-incompatible nodes have readiness/routing gates rather than guessing fallback algorithms?
- [ ] Are all nodes/regions needing old/new keys properly provisioned/authorized in KMS/secret manager?
- [ ] Do text/Unicode normalization and UTF-8 use exact record profiles, backed by cross-runtime golden vectors?
- [ ] Are **no-downgrade** policies, transition allowlists, and rehashes after verified matches enforced?
- [ ] Is CAS / record versioning used so rehashes never overwrite concurrent resets/changes?
- [ ] Does session issuance validate credential version / revocation status with adequate consistency?
- [ ] Are KDF in-flight slots, queues, RAM/CPU, and pre-KDF rate limits enforced separately from creation-policy cost?
- [ ] Are last-known-good / expiry rules and fail policies clear when config/KMS/Redis/DB fails?
- [ ] Can rolled-back binaries still verify newly written records, or is a tested compatibility plan in place?
- [ ] Are metrics/audits free of passwords, raw hashes, OTPs, reset tokens, pepper, or personal identifiers as labels?
- [ ] Have partial deployments, multi-region partitions, stale reads, Unicode mismatches, key rotations, CAS races, and OOMs been tested?
- [ ] Is there a plan to retire legacy verifiers and handle accounts needing safe password resets?

### Self-Check Questions

1. Why does identical configuration across all nodes not mean every record shares the same historical salt/cost?
2. How does **creation policy** differ from **verification policy** during a bcrypt-to-Argon2id migration?
3. One node has `memory_cost=65536` and another has `memory_cost=32768`: when is this unsafe drift, and when is it valid historical records?
4. Why must an application rollback account for records already written under a new scheme?
5. What does a config SHA-256 digest detect, and what does it **not** prove about trustworthiness?
6. Why must a pepper key ID be provisioned to all nodes **before** new nodes issue records requiring that key?
7. Why should a RAM-constrained node reduce KDF slots rather than lowering Argon2id cost when creating hashes?
8. How can `check_needs_rehash` trigger a downgrade loop between two releases?
9. What race does CAS on `password_record_version` prevent when login and reset occur concurrently?
10. Why can reading hashes from an asynchronous replica allow an old password right after a reset, even with identical creation policies?
11. Why must `NFC`/UTF-8/emoji and bcrypt's 72-**byte** limit be tested across multiple runtimes?
12. What should a pod that does not recognize a new PHC scheme do instead of trying bcrypt or treating the record as a wrong password?
13. Which configs should match across nodes, and which may vary by capacity and require separate tracking?
14. Why must clients never specify `algorithm`, `memory_cost`, or `iterations` on a login endpoint?
15. What is the difference between a **config distribution** incident, a **pepper key access** incident, and a **credential database replication** incident?
16. How do you confirm an **effective** rollout completed rather than just reading desired config in Git?
17. Which controls are still needed against **online** guessing even after the entire cluster properly adopts Argon2id?
18. Does distributed rate limiting slow down an attacker cracking hashes from a leaked database dump?

**Remember:** in a distributed password hashing system, **configuration consistency means consistency of the security contract and order of change**, not forcing every hash or node to have identical bytes, latency, or worker counts. Separate **current hash creation policy** from **historical record metadata and verifiers**; use unique CSPRNG salts, policy versioning, controlled config distribution, explicit text profiles, and pepper key versions. Deploy **read capability before new writes**, prevent rehash downgrades, use CAS/credential versions and consistency checks on password changes, and measure actual resources and drift. These practices ensure **Argon2id, bcrypt, scrypt, and PBKDF2** operate properly alongside rate limiting, MFA/passkeys, and safe account recovery.
