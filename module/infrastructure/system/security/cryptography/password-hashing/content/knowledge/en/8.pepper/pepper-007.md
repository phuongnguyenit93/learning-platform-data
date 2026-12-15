# Pepper in Multi-Node Systems

## 1. Goal: One Shared Secret, Multiple Login Handlers

Across the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the overarching goal is storing and verifying passwords securely against **offline guessing**, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, computational cost, hash upgrades, and login flow protection. The **Pepper in Multi-Node Systems** topic adds an operational question: *how do multiple servers authenticate the same account when a pepper secret is required that the database must not hold?*

Suppose a service has three nodes `auth-a`, `auth-b`, and `auth-c` behind a load balancer. A user registers via `auth-a`, and a later login may hit `auth-c`. If each node had a different pepper while sharing one hash table, verification would fail randomly depending on which node receives the request. If the pepper were stored directly in the DB next to the hash, stealing the DB would simultaneously capture the pepper, nullifying the added protection a pepper is meant to provide.

A sound design must satisfy all of these requirements simultaneously:

1. **Consistency:** every node serving logins can verify records created by any active node.
2. **Secret isolation:** the pepper stays out of the hash DB, images/containers, repositories, and logs; each node is only granted permission to use the required pepper versions.
3. **Upgradability:** roll out nodes non-simultaneously, change pepper versions, and raise KDF cost without unexpectedly locking out accounts.
4. **Fail-safe behavior:** when the secret store or HSM is unavailable, the service does not skip the pepper, downgrade algorithms, or issue unverified sessions.
5. **Observability and recoverability:** visibility into when rehashing is needed, accounts still on older versions, KDF/KMS costs, and procedures when a pepper is compromised or lost.

A pepper is an **additional defense measure**, not mandatory for every service. Systems should not deploy a pepper without corresponding capability to manage, distribute, rotate, and recover secrets.

## 2. How Does a Pepper Differ from a Salt and an Encryption Key?

A **salt** is randomly generated **uniquely per hash** and may be public. It typically resides inside the hash string itself, ensuring accounts with the same password have different hashes and preventing shared precomputed tables. When verifying, the library reads back the stored salt.

A **pepper** is an **additional secret**, typically shared per key version for a group of accounts or an entire service. It must be kept **separate from the database storing hashes**, for instance using a secret manager, KMS, or HSM. In a peppered design, verification requires both the user-supplied password and permission to use the corresponding pepper version.

| Property | Salt | Pepper |
| --- | --- | --- |
| Must remain secret | No | Yes |
| Scope | Unique per hash, freshly generated | One key used per policy and version |
| Storage location | Inside the hash string or related field | Secret store/HSM, separate from the DB |
| Primary effect | Limits duplicate hashes and shared computation across salts | Adds another barrier when **only the hash DB is stolen** |
| On rehash | Generate a new salt | Select pepper version per active policy |
| If lost | Stored with the hash, so verification still works | Can render accounts unverifiable until the key is recovered or passwords are reset |
| If exposed | Not a "salt key leak" incident | Secret incident; assess scope and rotate |

Nor is a pepper a **key to decrypt passwords**. Password hashing does not store passwords in decryptable form. A pepper can serve as an HMAC key or participate in a clearly designed peppering mechanism; it does not turn a hash into symmetric ciphertext.

### What Does a Pepper Protect?

A pepper helps when an attacker **reads the hash DB without having the pepper**. When properly designed, a DB copy alone is insufficient for them to verify candidate passwords offline.

If application hosts, the secret store, or the HSM usage path are also compromised, an attacker can obtain or abuse the pepper. A pepper does not prevent phishing, malware, session theft, or credential stuffing via APIs, and does not replace hard-to-guess passwords or MFA/passkeys. Therefore, clearly distinguish the **trust boundaries** of the DB, authentication nodes, and key management system.

## 3. Multi-Node Architecture: Who Holds and Uses the Pepper?

A typical architectural pattern:

```mermaid
flowchart TD
    U["User"] --> LB["Load balancer / API gateway"]
    LB --> A["Auth node A"]
    LB --> B["Auth node B"]
    LB --> C["Auth node C"]
    A --> DB[("DB: PHC hash + pepper_key_id")]
    B --> DB
    C --> DB
    A --> S["Secret manager / KMS / HSM"]
    B --> S
    C --> S
```

Nodes read the same record format and apply the **same pepper version associated with the account**, per permissions granted via service identity. Never manually duplicate peppers into the DB, source code, or committed config files. The load balancer does not need to know pepper contents.

### 3.1. Three Distribution Approaches

| Approach | How It Works | Advantages | Risks / Conditions |
| --- | --- | --- | --- |
| Secret manager provisions key to nodes | Authorized nodes fetch pepper versions into process memory over a secure connection | Local HMAC on node, low latency with caching | Node compromise can expose in-memory key; must restrict permissions and cache lifetime |
| KMS/HSM **performs MAC on behalf of nodes** | Nodes send data to be MAC'd to the key service; key never leaves protected boundary | Reduces raw key leakage onto nodes | Higher latency, network dependency, quotas/costs; passwords cross an extra boundary that needs protection |
| Centralized authentication service | App nodes call a dedicated auth service holding permission to use the pepper | Narrows the number of components allowed to access keys | Central service becomes a critical dependency; needs HA, load limits, and data-flow isolation |

No single approach is automatically "most secure" in all contexts. If provisioning key bytes to nodes, treat those servers as sensitive components; if using an HSM for remote HMAC, protect the transport channel and govern call volumes. Systems must weigh **availability, latency, and threat models**.

### 3.2. Node Secret Access Permissions

- Use distinct **workload identities** or host identities per service/environment. Production nodes must not implicitly read staging peppers.
- Permit reading or MAC operations only for **approved key versions**; separate key admin/rotation permissions from verification permissions.
- Transmit data over TLS with service authentication; apply infrastructure-appropriate internal protections.
- Avoid putting raw peppers in container images, image layers, logged environment variables, command-line flags, public configs, or DB backups.
- Never write raw peppers, passwords, HMAC inputs/outputs, full hashes, or auth tokens to logs, traces, crash reports, or analytics.

If keys reside in worker RAM, restrict OS access, core dumps, and process scope. In memory-managed runtimes, complete immediate erasure of every secret copy from RAM generally **cannot be guaranteed**; acknowledge that limitation and rely on process isolation, access controls, short lifetimes, and security patching.

## 4. Algorithm Design: The Pepper Must Truly Block DB-Only Offline Guessing

An evaluable design for new applications uses a **pepper-keyed HMAC before the KDF**:

```text
input        = UTF8(password)        # under consistent normalization policy
intermediate = HMAC-SHA256(key=pepper, message=input)
encoded      = Base64(intermediate)  # stable representation, not secret encryption
stored_hash  = Argon2id(encoded, random_salt, cost)

DB stores: pepper_key_id + stored_hash
Secret store holds: key bytes or ability to compute HMAC using pepper_key_id
```

Argon2id still generates a **random salt per hash**. The DB record only contains the PHC string of the **pepper-HMAC'd value**; it does not contain the pepper key. Anyone stealing the DB cannot simply compute Argon2id over candidate passwords without knowing the corresponding HMAC output.

This is an **intentionally illustrative design**, not advice to invent cryptographic algorithms. For production, choose libraries/KMS supporting standardized primitives, document exact input encoding, storage format, key versioning, and parameter checks, and conduct a security review. Specifically, never replace Argon2id with direct SHA-256.

### 4.1. Caution with Post-Hash Pepper Schemes

Some systems use `HMAC(pepper, KDF(password, salt))` instead of pre-KDF HMAC. Crucially, **do not store both the raw KDF result and its protecting HMAC in the DB**:

```text
FAILS the DB-only protection goal:
  DB stores raw_kdf = KDF(password, salt)
  DB stores tag = HMAC(pepper, raw_kdf)
```

When the DB still contains `raw_kdf`, an attacker can use `raw_kdf` directly to guess passwords offline without needing the pepper. A post-hash mechanism only resists DB-only guessing if the DB **provides no standalone pepperless verifier**. Store salt/cost/version in a way that enables recomputation during verification without exposing raw KDF output; choose thoroughly reviewed schemes and libraries.

Never casually concatenate pepper onto password (`password + pepper`) and assume all libraries handle bytes, length limits, or Unicode identically. Especially with **bcrypt**, many implementations impose byte-length limits; inspect these before building pre-hashing or migration paths. The example in this lesson uses Argon2id to avoid depending on bcrypt's input truncation behavior.

### 4.2. Salt and Cost Remain Independent Requirements

HMAC with a pepper does not turn a weak password into a strong one. If the pepper leaks, hashes still need **unique salts** to prevent shared computations and **sufficient KDF cost** to make each guess expensive. For Argon2id, `memory_cost`, `time_cost`, and `parallelism` must be benchmarked on multi-node infrastructure. scrypt, bcrypt, and PBKDF2 have their own cost profiles and constraints; select based on technical needs, policy, and operational capacity, never assuming a pepper replaces those measures.

## 5. Data Design: Store Version References, Not Keys

A minimal record schema could be:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    pepper_key_id VARCHAR(64) NOT NULL
);
```

`password_hash` holds the hash string containing algorithm, salt, and parameters. `pepper_key_id` is a **version identifier**, such as `auth-pepper-v3`, not the pepper bytes. Knowing `pepper_key_id` must never allow recovering the key; this identifier can be stored and protected alongside account data.

When verifying, the server **uses only key IDs in a server-controlled allowlist**. Never let clients submit `pepper_key_id` or choose the KDF/cost. A DB column is not unconditionally trusted: if a key ID is corrupted, never accept a weak default or fall back to pepperless verification.

Operationally, distinguish two values:

- **Active version for creating new hashes** (`active_key_id`): shared cluster-wide configuration, updated in a controlled manner.
- **Stored hash version** (`pepper_key_id`): read per record to fetch the right legacy key during verification.

An older hash record may need pepper v1 even after the system switches to v2. Never delete v1 from the secret store before dependent accounts are upgraded or have a reset plan.

## 6. Python Example: Identical Logic Across All Nodes

The sample below illustrates *pre-hash HMAC* with Argon2id and **secret-store dependency injection** into handler functions. All nodes must run matching code versions, normalization rules, and key policies. This is a core verification example, not a complete login endpoint.

```bash
pip install argon2-cffi
```

```python
import base64
import hashlib
import hmac
from collections.abc import Callable

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Illustrative values; benchmark on real nodes.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

# load_pepper is provided by the secret manager/HSM adapter layer.
# Must reject unapproved key IDs and raise when the key is missing.
LoadPepper = Callable[[str], bytes]


def peppered_input(password: str, pepper: bytes) -> str:
    # Do not trim or lowercase; keep uniform Unicode policy.
    mac = hmac.new(
        pepper,
        password.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii")


def create_hash_record(
    password: str,
    active_key_id: str,
    load_pepper: LoadPepper,
) -> tuple[str, str]:
    pepper = load_pepper(active_key_id)
    value = peppered_input(password, pepper)
    # Argon2id generates a fresh salt and embeds metadata in the PHC string.
    return hasher.hash(value), active_key_id


def verify_and_plan_rehash(
    password: str,
    stored_phc: str,
    stored_key_id: str,
    active_key_id: str,
    load_pepper: LoadPepper,
) -> tuple[bool, tuple[str, str] | None]:
    # If key ID is invalid/key unavailable, load_pepper MUST raise.
    # Never replace infrastructure errors with pepperless verification.
    old_key = load_pepper(stored_key_id)
    try:
        hasher.verify(stored_phc, peppered_input(password, old_key))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    # check_needs_rehash checks Argon2id parameters, not pepper_key_id.
    if (
        stored_key_id != active_key_id
        or hasher.check_needs_rehash(stored_phc)
    ):
        new_phc, new_key_id = create_hash_record(
            password, active_key_id, load_pepper
        )
        return True, (new_phc, new_key_id)

    return True, None
```

When node A creates `(PHC, key_id)`, node B can verify it provided it has permission to access the **exact same key bytes for `key_id`** and uses identical input encoding. `load_pepper` is a critical security boundary: it must look up against an allowlist and authenticate via workload identity, never taking keys from clients, the DB, or uncontrolled environment variables.

**Error handling:** a wrong password or corrupted hash is a verification failure; inability to obtain the pepper is a system dependency error and must **fail closed**, returning an appropriate user response while recording technical metrics/alerts without leaking secrets. Do not lump missing-key errors into "login failed, try again repeatedly" if doing so adds load or masks an outage.

### 6.1. Safely Saving Rehashes Under Concurrent Multi-Node Updates

After valid verification, if a new hash is produced, update **conditionally** so a concurrent password change is not overwritten:

```sql
UPDATE users
SET password_hash = :new_phc,
    pepper_key_id = :new_key_id
WHERE id = :user_id
  AND password_hash = :old_phc
  AND pepper_key_id = :old_key_id;
```

If zero rows are updated, another request likely changed the password or rehashed first. Do not overwrite blindly. **Recheck authentication/session state per policy** before issuing a session from a stale verification; a concurrent password change must never turn into a path that accepts the old password.

### 6.2. Testing Uniformity Across Nodes

Unicode normalization, UTF-8 byte encoding, HMAC (algorithm, encoding), Argon2id, salt formatting, and `pepper_key_id` mapping must all be defined identically. If even one node silently calls `trim()`, hashes a different HMAC payload, or loads the wrong pepper version, the same account can log in on one node and fail on another.

Ideally, share a pinned version of an authentication library/package across nodes, paired with cross-version compatibility tests during rolling deployments.

## 7. Rolling Deployments and Pepper Rotation

Suppose a three-node cluster currently creates hashes with `pepper-v1`. To migrate to `pepper-v2` without disrupting logins, **rollout ordering is critical**.

```mermaid
flowchart TD
    A["V1: all nodes read/write pepper-v1"] --> B["Provision pepper-v2 in secret store"]
    B --> C["Deploy all nodes to read both v1 and v2; still write v1"]
    C --> D{"Do all serving nodes support v2?"}
    D -- "No" --> C
    D -- "Yes" --> E["Switch shared active_key_id to v2"]
    E --> F["New hashes use v2; verification still supports v1"]
    F --> G["Valid v1 login -> rehash with v2 and fresh salt"]
    G --> H{"Any accounts still relying on v1?"}
    H -- "Yes" --> I["Keep supporting v1 or reset per plan"]
    I --> H
    H -- "No" --> J["Revoke v1 read rights, retire key per procedure"]
```

### 7.1. Phased Procedure

1. **Prepare:** inventory existing hash/pepper versions, measure the share of accounts still using v1, and confirm key backup and recovery procedures are approved. Never include key values in tickets or change logs.
2. **Create v2:** generate a sufficiently random secret in the key management system; configure node permissions and verify usability in a test environment.
3. **Deploy read capability:** deploy code able to read **both v1 and v2** while still writing v1 hashes. Verify every serving node behind the load balancer, not just one instance.
4. **Switch write version:** only once zero serving nodes remain unaware of v2, update `active_key_id` to v2 via controlled shared configuration.
5. **Gradual migration:** new hashes use v2; valid logins against v1 verify with v1 and conditionally update to a v2 hash with a fresh salt.
6. **Handle inactive accounts:** retain v1 for a policy-defined window or require a secure password reset for remaining dependent accounts. You cannot convert an old hash into a new hash of the original password without that password.
7. **Remove v1:** revoke, disable, or destroy the key only after proving no valid records still need v1, or once a lockout/reset plan and user support are in place.

Changing a pepper is a **verifier compatibility problem**, not just editing an environment variable per node. Switching nodes to v2 out of order can allow a new node to write v2 hashes that an older node cannot verify.

### 7.2. What If a Rollback Is Necessary?

A code rollback is only safe if the rollback version **can still read v2 hashes** already written. If old code does not understand v2, rolling back locks out users who just changed passwords. Keep rollback targets compatible with the **latest format and key versions present in the DB**.

Never "roll back" by relabeling v2 as v1 in the DB. Pepper v1 and v2 differ; editing `pepper_key_id` breaks verification. Never store plaintext passwords to facilitate rollbacks.

## 8. Behavior When Secrets or Key Services Are Unavailable

A pepper introduces an **operational dependency**. Design for it before deploying to multi-node production.

| Incident | Correct Behavior | What to Avoid |
| --- | --- | --- |
| One node cannot reach secret manager | Temporarily stop serving key-dependent verifications; report dependency error, alert, and shift traffic if possible | Skipping the pepper or falling back to raw Argon2id verification |
| Old pepper version deleted prematurely | Restore via approved key management recovery or use password reset flow | Editing `pepper_key_id` in the DB to "match" the new key |
| Old node unaware of new version | Ensure v2 readers deploy before v2 writers; drain incompatible old nodes from traffic | Switching active version while v1-only nodes remain active |
| KMS/HSM slow or rate-limited | Bound concurrency, monitor latency, select appropriate cache/call policies | Letting requests trigger unbounded calls to KMS or KDF |
| Pepper suspected compromised | Trigger incident response, restrict permissions, rotate, and remediate affected accounts | Assuming "just rotating the key makes old hashes safe immediately" |
| Network outage to secret store | Fail closed; apply timeouts and controlled recovery | Falling back to a hardcoded backup key |

### 8.1. Is Caching the Pepper Safe?

Caching secrets in node RAM reduces latency and avoids excessive secret-manager calls. However, caching extends how long the pepper stays in memory and prolongs the window during which a node can use a revoked key. Decide on **TTL, usage scope, invalidation mechanisms, scope limits, expired-cache behavior, and when to drain a node from the cluster**.

A stale pepper cache during a secret manager outage may provide a bounded grace mechanism **only if** pre-designed and approved with explicit safety boundaries. Never silently extend expired or revoked keys indefinitely; particularly under suspected pepper compromise, prioritize revoking access safely over keeping all requests succeeding at any cost.

### 8.2. Capacity Planning for Both KDF and Secret Store

Suppose each Argon2id computation is configured for roughly `64 MiB` of working memory. If a node handles 50 concurrent verifications, KDF working memory alone reaches roughly `50 × 64 MiB = 3.125 GiB`, excluding runtime and application overhead. If every verification also calls a remote HSM, total latency includes network round-trips, quotas, and queuing.

Benchmarks must therefore measure at least **p50/p95/p99** of the entire verification path, per-node CPU/RAM, KDF task caps, calls/sec and latency of the secret manager/HSM, plus scenarios where a node is drained from the cluster. Costs can rise over time, but must be evaluated realistically; a pepper adds no entropy to passwords.

## 9. Handling Pepper Compromise or Loss

### 9.1. Compromised Pepper

If an attacker holds **both the hash DB and the corresponding pepper**, the extra protection from the pepper is effectively lost for those records. Proper salts and KDFs still increase offline guessing costs, yet you must assess leak scope, KDF cost, weak passwords, and signs of exploitation.

Typical response procedure:

1. Identify affected key versions, environments, and accounts; separate a **key compromise** incident from a **key unavailability** incident.
2. Restrict permissions or isolate compromised components; investigate DB, nodes, secret manager, HSM, and logs.
3. Create a new pepper version inside a restored, trusted key management system, rolling out readers before writers as outlined above.
4. Evaluate requiring **password resets** for affected accounts, because old hashes cannot be converted into hashes of original passwords under the new pepper without plaintext passwords; rotating the key without replacing old hashes does not eliminate historical risk.
5. Revoke sessions or apply extra controls as needed, monitor anomalous logins, and fulfill notification obligations per applicable regulations.

Never promise that rotating the pepper immediately fixes all exposure: an attacker may still possess both the old DB and old pepper and continue cracking old hashes offline.

### 9.2. Lost Pepper with No Recoverable Copy

Losing a pepper differs from a salt leak. If hashes were created under a scheme that genuinely requires the pepper and zero access to that version remains, the application **cannot verify old passwords** from the DB and submitted passwords alone. An **identity-verified password reset** workflow is required; never enable a temporary pepperless login path.

Before going to production, design key lifecycle management, secret manager/HSM recovery plans, periodic restore drills, and clear operational ownership.

## 10. Testing a Multi-Node Cluster

| Test Case | Expected Result |
| --- | --- |
| Node A creates hash with v1, Node B verifies | Verifies accurately because both nodes fetch the same key version |
| Same password on two accounts | Two different hashes thanks to unique random salts |
| Node A reads v1, Node B reads v1 and v2, system still writes v1 | No v2 hashes emitted that Node A cannot verify |
| All nodes read v2, switch active version to v2 | Registration/password change writes v2 hashes; all nodes verify |
| Hash v1, valid login after v2 is active | Verifies with v1, rehashes to v2 with fresh salt, conditional update |
| Hash v1, wrong password entered | No v2 hash created, no session issued |
| Two nodes concurrently rehash one account | One conditional update succeeds; newer change is not overwritten |
| User changes password concurrently with an older login request | No session issued from stale verification per session/auth rules |
| Key ID missing from allowlist or key unavailable | Safely rejected, technical alert triggered; no fallback to pepperless verification |
| KMS/HSM slow, timeout, quota exceeded | Load shed, controlled error, recovery per policy |
| Code rollback deployed after v2 hashes exist | Rolled-back code still verifies v2 |
| DB copied while pepper store stays uncompromised | DB copy contains no standalone verifier testable without the pepper |
| Pepper v1 suspected compromised | Triggers incident response, rotation, and reset assessment for v1 records |
| Logs/traces during error tests | Contain no passwords, key bytes, intermediate HMACs, full hashes, or tokens |

**Measure the right outputs:** login success/failure rates are only part of the picture. Track per-node key version state, secret-store error rates, secret manager/HSM latency, verification latency, KDF load, rehash progress, and recovery behavior when a node leaves the cluster.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Each node should have its own pepper for extra security." | If all nodes verify the same accounts, they must use **the exact key version bound to the record**, independent of which node receives the request. |
| "Putting the pepper in the DB next to hashes is easiest to sync." | A DB-only leak then exposes the pepper too, defeating the isolation goal. |
| "With a pepper, we don't need salts." | Salts must still be random and unique per hash. |
| "Since the pepper is secret, we can use direct SHA-256." | A dedicated KDF and proper cost remain essential, especially if the pepper risks exposure. |
| "Every node must call KMS on every request." | You can use a secret manager with proper caching/authorization or HSM remote MAC; evaluate performance and risks for each option. |
| "Just replacing key v1 with v2 converts all hashes." | Legacy hashes verify with v1; v2 hashes are only created when the password is known at login or after a reset. |
| "If a key isn't found, try verifying without a pepper." | That is a dangerous downgrade; secret-store errors must fail closed. |
| "Keeping raw Argon2id in the DB plus an HMAC tag is enough pepper protection." | If the raw verifier can still be used to guess passwords, the pepper is bypassed in a DB-only attack. |
| "A pepper stops credential stuffing via APIs." | It mainly adds an offline-guessing barrier when the DB leaks; APIs still need MFA, attempt limits, and monitoring. |
| "The pepper leaked, so switching to v2 is enough—no need to check old hashes." | Old DB+v1 copies can still be attacked; assess resets and respond per scope. |

## 12. Scenario Exercises with Guided Solutions

### Exercise 1 — Random Login Failures

**Prompt:** A service has two nodes behind a load balancer. Node A uses pepper `A-secret`, Node B uses `B-secret`, and no key ID is stored in records. An account registered on A sometimes logs in and sometimes fails.

**Solution approach:** The two nodes feed different inputs to the KDF even though the user submits the same password and the record uses the same salt. Adopt a cluster-wide versioned pepper mechanism with server/DB key IDs and properly authorized secret manager access. Do not fix by storing plaintext peppers in the DB.

### Exercise 2 — Rotating Pepper During a Rolling Deployment

**Prompt:** Some nodes already run new code supporting v2, while others only know v1. Operations wants to switch `active_key_id=v2` immediately.

**Solution approach:** Not yet. New nodes could create v2 hashes that older nodes cannot verify. Deploy the ability to **read both v1 and v2 to all serving nodes** first, then switch the write policy to v2 and monitor rehash progress.

### Exercise 3 — Secret Manager Outage

**Prompt:** The secret store times out for 30 seconds. Someone proposes automatically calling `Argon2id.verify(password, stored_hash)` without the HMAC pepper.

**Solution approach:** Prohibited: the stored hash was derived from **HMAC(password, pepper)**, so pepperless verification is both technically wrong and opens a downgrade design flaw. Return a safe dependency error, apply bounded timeouts/retries, shift traffic to healthy nodes if available, and inspect approved cache/HA architecture. Never store passwords to "process later."

### Exercise 4 — Pepper Compromised Alongside DB

**Prompt:** A DB backup and the v1 secret leak together. The organization switches active to v2 while leaving thousands of un-logged-in v1 records untouched.

**Solution approach:** Attackers still hold the old data for offline guessing, even though the system writes v2 for new accounts. Assess impact on v1 accounts, prioritize risk-based remediation and password resets where needed, revoke/isolate v1 permissions, upgrade hashes upon valid verification, and monitor remaining v1 records.

### Exercise 5 — Flawed Post-Hash Design

**Prompt:** A design stores `argon2_phc = Argon2id(password, salt)` and `mac = HMAC(pepper, argon2_phc)` in the **same DB**. Does this protect against a DB-only attacker testing candidates offline without knowing the pepper?

**Solution approach:** No. The `argon2_phc` field is already a standalone verifier; an attacker can test candidates using the PHC's salt/parameters without needing the MAC. Design peppering so the DB holds no KDF result usable independently to guess passwords; pick an evaluated scheme and test the DB-only leak assumption.

## 13. Implementation Checklist and Completion Criteria

- [ ] Clearly defined the threat model: DB-only leak, node compromise, secret manager/HSM compromise, and plaintext exposure.
- [ ] Selected a reviewed peppering mechanism; DB holds no verifier allowing pepperless offline guessing.
- [ ] Salts remain randomly generated per hash, KDF is chosen properly, and cost is benchmarked on real nodes.
- [ ] Every node verifies the same record with the exact pepper version and input encoding policy.
- [ ] `pepper_key_id` is stored as an identifier; key bytes stay only in the secret manager/HSM or memory protected per design.
- [ ] Workload identities, key permissions, TLS, auditing, and revocation workflows are governed.
- [ ] Readers for the new key version are deployed to all nodes before switching writers to the new version.
- [ ] Rehashing on successful login, conditional updates, and a reset plan for unmigratable accounts are in place.
- [ ] Compatible rollback plan, KMS/HSM HA/timeouts/load limits, and explicit cache policy exist.
- [ ] Missing-key errors fail closed; never skip the pepper or issue sessions without verification.
- [ ] Passwords, peppers, full hashes, intermediate HMACs, or tokens are never written to logs/traces.
- [ ] Monitoring covers pepper versions, migration progress, latency, dependency errors, and leak/loss incident runbooks.

**Completion criteria:** You can explain why a pepper must be **shared by version across authorized nodes** yet separated from the DB; implement pre-Argon2id HMAC patterns, describe reading/writing key versions during rolling deployments, build rotation and fail-closed strategies, and analyze pepper limitations against offline attacks when the DB or key is exposed.

### Further Reading

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): peppering options, salts, algorithm cost, and hash upgrades.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret governance, access controls, rotation, storage, and monitoring.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, salts, and computational parameters.
- Official documentation for your **secret manager/KMS/HSM and exact KDF library version**: check MAC operation permissions, latency limits, retries, key recovery, compatibility, and non-exportable key guarantees.
