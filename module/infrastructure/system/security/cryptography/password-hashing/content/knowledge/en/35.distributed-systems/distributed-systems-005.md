# Caching Password Verification

An authentication cluster has 12 instances behind a load balancer. A user logs in with password and MFA on instance A, then changes their password on instance B. For the next few seconds, instance C still holds the old password verifier in its cache. If instance C accepts the replaced password and issues a new session, **the cache has turned credential revocation into an unreliable operation**. The risk is even greater if the old password was leaked: an attacker can try logging in through an unsynchronized node even after the password change succeeded in the database.

**Caching password verification** is not a simple technical step like "store `true` from `verify()` in Redis". You must distinguish **caching the verifier record**, **caching password verification results**, **caching authentication/session state**, **caching account metadata**, and **caching rate-limiting data**. Each has its own consistency, security, and lifecycle requirements. In particular, **never treat a cache hit as sufficient evidence to issue a login session** when credentials or authentication factors may have changed.

The article **"Caching Password Verification"** belongs to the **Distributed Systems** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module teaches how to store and verify passwords securely against offline guessing, distinguish password hashing from general encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, and apply salts, work factors, hash upgrades, and login protections. This article focuses on **caching decisions in distributed authentication systems—especially post-change/reset consistency, avoiding improper caching of secrets or verification results, protecting the KDF against overload, and integrating with sessions/MFA**.

## 1. What Does Caching Help With, and Why Is the Problem Hard?

A password login typically involves:

```text
Client
  -> HTTPS / ingress / WAF
  -> rate limiter / abuse checks
  -> look up account and credential record
  -> read password verifier (algorithm, salt, cost, hash)
  -> password KDF verify (Argon2id/scrypt/bcrypt/PBKDF2)
  -> account state, forced-change, MFA, or step-up
  -> create session or reject
```

Caching can reduce **DB query latency** or metadata read load, yet the most expensive step is often the **password KDF**—intentionally designed to be slow/memory-hard to resist offline guessing. A DB read taking 1–5 ms in one environment and an Argon2id call taking tens or hundreds of milliseconds in another are **hypothetical examples**, not universal benchmark figures. Therefore:

- Caching the verifier record **does not eliminate** `verify()` cost if the KDF must still run.
- Caching `verify(password) == true` may be "faster", yet is **very dangerous unless tightly bound to credential/version/account/session**, and is usually not worth designing.
- Caching a fully authenticated session is a **session/token management** problem, not a reason to skip the password KDF on a fresh login.
- Caching rate-limit counters helps curb abuse, provided **consistency semantics, TTLs, and failure modes** are explicit.

**Prioritized optimizations:** measure the true bottleneck first, bound concurrent KDF executions, optimize DB read paths, and eliminate redundant re-verifications caused by endpoint design—rather than trying to cache a security answer as a boolean.

## 2. Five Things Commonly Lumped Together as "Password Verification Cache"

| Cached Object | Example | Performance Value | Primary Risk | Recommendation |
| --- | --- | --- | --- | --- |
| **Credential/verifier record** | `argon2id PHC + input_policy + credential_version` | Reduces DB queries in some designs | Stale passwords, hash leaks for offline guessing | Only with clear justification, TTL/invalidation, and **version freshness** |
| **Password verification result** | `password_ok=true` for account A | Avoids running KDF | Replay, bypassing change/reset, context/credential confusion | **Do not cache across requests** for normal login decisions |
| **Full auth/session state** | Session ID and `auth_epoch` post-password + MFA | Avoids re-entering passwords continuously | Old tokens/sessions keep working post-revoke | Use a session service enforcing revocation/epochs |
| **Account/identity metadata** | Account lookup, role, status, security policy | Reduces DB reads | Stale `disabled`, `force_change`, role, MFA requirement | Set freshness by sensitivity; never use stale state to grant access |
| **Rate-limit/abuse counters** | Attempt counts per identifier and source | Effective multi-node admission | Lost counters, skewed distribution, bypass on Redis failure | Atomic counters, multi-layer limits, explicit failure policy |

Also distinguish: **caching a dummy verifier** for non-existent accounts may hold a long-lived static configuration, yet is not a user credential. Dummy KDFs still consume RAM/CPU and must be bounded pre-KDF.

### Things That Must Never Be Cached

**Never cache plaintext passwords**, "normalized passwords", MFA codes, pepper, reset tokens, recovery codes, or full request bodies just to save hash computations. Never cache `SHA-256(password)` as a fast lookup key: that creates a **password-equivalent identifier** whose store can enable offline guessing or common-password matching, especially without secret keys and strict scoping.

An Argon2id verifier string is not plaintext, yet **remains sensitive**: anyone holding it can run offline password guessing. Putting verifiers into a distributed cache **expands where sensitive security data resides**, not merely lowering latency.

## 3. Threat Model in a Multi-Node System

To select a caching strategy, enumerate scenarios an adversary can exploit:

| Threat | Example | What Must Hold |
| --- | --- | --- |
| **Stale credential** | Node A holds old verifier after user changed it on node B | Never issue new sessions from revoked credentials |
| **Stale security state** | Cache holds `mfa_required=false` after MFA was enabled | Never skip MFA due to stale data |
| **Stale forced-change flag** | Password leaked; DB sets `password_change_required=true`, cache holds `false` | Never grant full access from a compromised password |
| **Cache poisoning** | Cache key missing tenant/account or client-controlled value | Never verify against another account's verifier |
| **Cache exfiltration** | Redis snapshot/backup contains millions of PHCs | Protect verifiers like sensitive cryptographic data |
| **Rate-limit bypass** | Nodes A and B count locally, or Redis failure drops limits | Never open online brute-force / KDF DoS |
| **Replay positive result** | `verified=true` outlives password changes | Never treat a cached boolean as a credential |
| **Stale session/token** | Old JWT stays valid past revocation | `auth_epoch` or revocation check actually enforced |
| **KDF resource exhaustion** | Bot floods non-existent accounts | Admission control, concurrency/queue budgets |
| **TOCTOU** | Credential changes between verification match and session issuance | Check version/epoch and bind sessions to current state |

A new request can hit any node, over different connection paths, right before a cache is invalidated. Hence **"eventually consistent after a few seconds" is not an appropriate default for every authorization decision**.

## 4. Safe Starting Point: Do Not Cache Credentials for Login Unless Needed

In many applications, **reading password verifiers directly from the authoritative credential store** on login is the simplest and safest choice. Password KDFs are already far costlier than an indexed DB query in many environments; measure before adding complexity.

```mermaid
flowchart TD
    A[Login request arrives at any node] --> B[Distributed rate limiting and local KDF budget]
    B --> C[Read credential from authoritative DB]
    C --> D[Validate algorithm, PHC, cost, input policy]
    D --> E[Verify password with stored salt + cost]
    E --> F{MATCH?}
    F -->|No| G[Generic rejection, no session issued]
    F -->|Yes| H[Check credential_version / auth_epoch / account state]
    H --> I[MFA/step-up and forced-change]
    I --> J{Conditions met?}
    J -->|No| K[Restricted context or reject]
    J -->|Yes| L[Issue session bound to auth_epoch]
```

In this flow:

1. **No positive caching of `verify()==true`**. Passwords are verified on every password-based auth initiation.
2. Account/security state checks must use a source fresh enough per policy. If reading an asynchronous replica, **replicas can still be stale even without Redis**.
3. A valid password is just one factor; MFA, account status, and anti-account-takeover controls still apply.
4. If the password changes during login, handle **session issuance races** via version/epoch mechanisms and session usage controls, not just an initial `SELECT`.

**Recommendation:** start with this architecture, measure DB/KDF latency, and add verifier caching only with clear proof of benefit and well-defined freshness/revocation guarantees.

## 5. Why Not Cache `verify(password)==true`?

An anti-pattern:

```python
# WRONG: caching password verification results as login decisions.
cache.set(f"password-ok:{account_id}", True, ex=300)

# Another request, or an attacker's request:
if cache.get(f"password-ok:{account_id}"):
    issue_session(account_id)  # BYPASSES current password and MFA!
```

The flaw is not merely the 300-second TTL. A boolean on its own omits:

- **The specific candidate password** verified—keying a boolean by account lets another request reuse the outcome.
- **The credential version** verified—if the password changes, old results are invalid.
- **Authentication purpose/path**—login, step-up, reset, and forced change are distinct actions.
- **MFA factors and auth context**—a password MATCH is not full authentication.
- **Single-use and lifetime binding**—reused results are unbound to challenges/sessions.
- **Current account state checks**—account locks or compromise events must still apply.

Even if the cache key used `HMAC(server_key, password)` instead of a plain fast hash, a cached `true` still risks staleness, replay, cache-key leakage, and expanded secret scope—plus requiring HMAC key/rotation management and binding to credential versions. **Never invent a new secret verification layer solely to save one Argon2id call**, unless backed by deeply reviewed protocol design.

### Handling Duplicate Requests During Network Faults

Do not solve retries with a shared `password_ok=true` cache. If the application needs **idempotency** for a login transaction, bind state to **a random, short-TTL authentication challenge or flow ID tied to the identified client/session, account, credential version, and purpose**, and replay only the response of **that exact transaction** within permitted bounds. When credentials/epochs change, reject old flows.

**Never take flow A's outcome to authenticate flow B**, and never skip MFA in a flow simply because the password previously matched.

## 6. Caching Verifiers: Real Benefits and Security Costs

A password verifier record may hold:

```text
account_id
password_verifier = "$argon2id$v=19$m=65536,t=3,p=1$..."
input_policy = "utf8-nfc-v1"
credential_version = 12
auth_epoch = 9
password_change_required = false
updated_at
```

**Never return `password_verifier` in profile APIs or logs**; never store plaintext password copies. Moving this record into Redis or an in-memory cache requires solving **two independent problems**:

1. **Data protection:** ACLs, TLS between Redis client and server, encryption/storage/backup policies, tenant isolation, no unguarded debug/snapshots; minimize TTLs and places holding verifiers.
2. **Freshness guarantees:** invalidate on change/reset/reissue/recovery/compromise, track versions, and verify current state before issuing sessions.

**TTL is not revocation.** Setting `ex=30` only means a record can be stale for up to ~30 seconds under ideal TTL mechanics without refreshes or clock anomalies. During those 30 seconds, an old password can still verify. For sensitive permissions, even a few seconds may violate policy.

### Cache Lookups Are an Optimization, Not a Security Authority

A viable pattern if an organization **must** cache verifiers:

- Cache is a performance read layer; the **authoritative DB** governs credentials/versions/epochs.
- Cached values bind to account/tenant, credential version, algorithm/input policy, and bounded TTLs.
- When changing credentials, the DB transaction commits the new version and emits an outbox event to delete cache entries.
- **Before issuing a session from a password MATCH**, the system must prove the verified credential is still current per consistency requirements.
- If the freshness/version source **cannot be checked**, **never fail open** by trusting stale cache.

Note: checking the version against the primary DB on every login can **shrink DB read savings**. That is not a design failure; it indicates verifier caching may **not be worth its cost/complexity** in sensitive login paths. Never trade a security guarantee for an assumption that "Redis will probably invalidate in time".

## 7. Timeline Example: Stale Cache After Password Change

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth node A
    participant B as Auth node B
    participant DB as Primary DB
    participant C as Shared cache
    participant X as Attacker/Node C
    U->>A: Log in with old password P0
    A->>DB: Read verifier H0, version=7
    A->>C: Cache H0/v7
    U->>B: Valid password change to P1
    B->>DB: Commit H1/version=8, auth_epoch=9
    B-->>U: Password change succeeded
    Note over C: Cache still holds H0/v7 due to delayed event
    X->>C: Lookup H0/v7
    C-->>X: Old verifier
    X->>X: Verify P0 MATCH against H0
    X->>DB: Check current version/epoch
    DB-->>X: version=8, epoch=9
    Note over X: Must reject stale result, do not issue full session
```

In practice, attackers send requests through an auth node rather than reading caches directly; the diagram is simplified to emphasize that **a cache hit + password MATCH can still be invalid evidence**.

### Relevant Consistency Levels

| Level | What Is Guaranteed | Suitable for Accepting Old Passwords Post-Reset? |
| --- | --- | --- |
| **Eventual consistency** | Updates reach replicas after an unbounded delay | **No**, if immediate revocation is required |
| **TTL-based freshness** | Cache expires after an interval | Only if policy **explicitly accepts** that stale window; rarely for credentials |
| **Read-your-writes in one session** | User who changed data sees their update | Does not ensure **an attacker on another node** won't read stale state |
| **Version guard from authority** | Compares credential version/epoch against current state | Detects staleness, yet still requires handling guard-to-issuance races |
| **Transactional/linearizable decision path** | Credential/revocation decisions ordered cleanly with commits | Suitable for security operations needing immediate effect, depending on datastore |

Never call Redis pub/sub or cache invalidation "strongly consistent" merely because it is usually fast. Messages can lag, be missed during subscriber disconnects, or arrive before a cache entry is repopulated from a lagging replica.

## 8. Versioning: What Do `credential_version` and `auth_epoch` Do?

These two versions are related yet **not identical**:

| Field | When It Changes | What It Protects |
| --- | --- | --- |
| `credential_version` | Verifier replaced: password change/reset, rehash, or migration | CAS, detecting stale verifier records |
| `auth_epoch` or `session_version` | Event requiring invalidation or downgrade of active sessions | Blocking tokens/sessions belonging to revoked auth epochs |
| `factor_set_version` | MFA/passkey/recovery factor added/removed/changed | Detecting challenges/flows built on old factors |
| `security_event_id` | Compromise/forced-change flags set or cleared | Preventing old tasks from clearing newer incident signals |

**Never increment `auth_epoch` indiscriminately when only raising the cost of the same password** if that logs out every user on lazy rehashes without policy justification. Conversely, on **password change/reset or suspected compromise**, advancing the epoch may be needed to revoke sessions; this policy must be clear and consistent.

**Never rely solely on wall-clock timestamps instead of `credential_version`** where timestamps risk coarse resolution, node clock skew, or overwrites. Monotonic version counters with DB transactions/CAS are easier to reason about under concurrent updates.

### Races Still Exist After a Version Check!

```text
T1: Node A verifies P0/H0/version=7 -> MATCH.
T2: Node A asks DB: version is still 7.
T3: Node B changes password -> H1/version=8, epoch=9 commits.
T4: Node A issues session under version=7.
```

A `SELECT` at T2 **does not by itself guarantee** the password remains current at T4. You need an appropriate mechanism: a serializable/locked decision path, transactionally coordinated session issuance, or **tokens/sessions bound to the epoch where every usage validates against a sufficiently fresh authoritative state**. Under the epoch approach, a session just issued from stale state **must fail at authorization checks post-commit**; if resource servers trust a stale epoch cache, the gap simply moves to the session layer.

## 9. Invalidation on Password Change: Never Rely on a Single Notice

A typical implementation aims for:

```text
BEGIN TRANSACTION
    verify change/reset authorization and current state
    UPDATE credential -> H1, credential_version=v+1
    UPDATE account auth_epoch=epoch+1 if policy requires
    consume reset grant and clear forced-change matching event
    INSERT audit + outbox event
COMMIT

Post-commit:
    publish "credential-changed(account_id, new_version)"
    delete/invalidate Redis verifier cache
    revoke refresh/sessions per policy
    notify user and monitor
```

In an outbox model, **writing the event to an outbox table in the same transaction** lets workers retry failed publishes. Yet **outboxes remain asynchronous**: they cannot guarantee no node uses H0 while messages are in flight. If old passwords must be blocked immediately post-commit, the login decision path **must check the authority/version or use a synchronous protocol meeting that requirement**.

Specifically:

- **Delete post-commit:** reduces stale windows, not an absolute guarantee; concurrent requests can still refill H0 from a lagging replica.
- **Delete pre-commit:** if the transaction rolls back, cache was evicted while DB remains H0; mostly a performance hit, and still fails under post-commit fill races.
- **Pub/sub:** usually an optimization signal for invalidation, not a source of truth.
- **TTL:** a safety net for leaked invalidations, not strong proof of authorization.
- **Write-through:** even updating cache in the same request, **DB and Redis do not share a transaction** by default; design for partial failures.

Without a strong enough consistency strategy when immediate revocation is required, **skipping verifier caching in the login path** is strongly preferred.

## 10. Redis Cache Keys, TTLs, and Preventing Tenant Mixing

A verifier cache (if permitted) needs explicit keys and values:

```text
key:
    credential-record:v1:{tenant_id}:{opaque_account_id}

value:
    schema_version
    account_id / tenant_id
    credential_version
    input_policy
    verifier_format / PHC
    cached_at

TTL:
    chosen per threat model/capacity
    DOES NOT replace version freshness
```

Never use client-supplied emails directly as keys without tenant scoping if collisions, Unicode/case-folding differences, or cache poisoning are possible. Account identities and tenants must be normalized and resolved server-side via repositories before accessing credentials. Protect keys from cross-tenant operations; **an account ID is not an authorization proof**.

### Technical Requirements

1. **Never give clients access to the Redis credential namespace.** Only auth services with service identity and least-privilege ACLs may read/write.
2. **Never trust client-supplied values** as stored verifiers. Load from trusted repositories with strict serializer/schema validation.
3. **Protect cache networks, snapshots, swap/disk, backups, and logs**, especially when storing PHC verifiers.
4. **Bound memory/eviction** so verifier caching cannot exhaust Redis memory and break rate limiters/challenge stores.
5. **Never use shared `password_ok:{email}` keys**; caching verification booleans creates bypass paths.
6. **Never let cache act as the authoritative store during DB outages** if doing so loses confirmation of current credentials/epochs.
7. **Never trust client-suggested TTLs.** Configure TTLs server-side using risk criteria and measurements.

**Ordinarily separate namespaces/instances by sensitivity and failure domain**: credential caches, rate limiters, session stores, and public content caches have differing ACL, persistence, and eviction needs. They need not always be separate clusters, yet eviction in a catalog cache must never wipe out all rate-limit counters.

## 11. Cached Architecture That Preserves Authority at Login

If DB queries truly are a bottleneck, one pattern maintaining **credential freshness** treats the cache as an optimized copy guarded by an **authoritative version check**. This trades a small DB read to avoid transferring large PHCs every time:

```mermaid
flowchart TD
    A[Login request] --> B[Rate limit + KDF budget]
    B --> C[Resolve account at authority]
    C --> D[Read latest metadata/version from primary]
    D --> E[Lookup verifier cache by account+version]
    E --> F{Cache hit with matching version/schema?}
    F -->|Yes| G[Use cached verifier for exact version]
    F -->|No| H[Read fresh verifier from primary]
    H --> I[Cache under immutable versioned key, short TTL]
    I --> G
    G --> J[Validate format/cost + verify KDF]
    J --> K{MATCH and version/epoch still valid?}
    K -->|No| L[Reject / bounded primary retry]
    K -->|Yes| M[MFA + session issuance bound to epoch]
```

This path **still requires post-check race protection** as analyzed earlier: bind tokens/sessions to epochs and enforce authoritative epoch checks on resource servers. Checking the version only at the start still leaves a race while Argon2id runs.

### Caching by Immutable Version

One pattern preventing **stale overwrites** stores:

```text
credential:{tenant}:{account}:v7 -> H0
credential:{tenant}:{account}:v8 -> H1
```

Once access checks fetch `current version = 8` from the authority, nodes never fetch the v7 key. Old keys can expire via TTL without affecting **official decisions**, provided every auth path enforces the version guard. However, v7 keys still keep old hashes in cache, creating **residual data exposure**; delete promptly post-commit and keep TTLs short.

**Never obtain the "current version" from the same eventually consistent cache** and treat it as a guarantee. Reading `credential:current-version` from stale Redis and `credential:v7` from the same Redis recreates the exact bug of caching the whole record.

## 12. Python Illustration: Reading Verifiers With a Version Guard, Never Caching Password Outcomes

This is **integration pseudocode** using hypothetical `repo`, `verifier_cache`, `limiter`, `kdf_pool`, and `session_service` interfaces. It demonstrates **security constraints**, not a copy-paste production endpoint.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class PasswordStep(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    STALE = "stale"
    DENIED = "denied"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class CurrentCredentialMeta:
    tenant_id: str
    account_id: str
    credential_version: int
    auth_epoch: int
    security_event_version: int
    account_status: str


@dataclass(frozen=True)
class CredentialSnapshot:
    account_id: str
    tenant_id: str
    credential_version: int
    verifier_phc: str
    input_policy: str


hasher = PasswordHasher()  # Production: inject approved policy.


def verify_password_with_cache_guard(
    tenant_id: str,
    account_id: str,
    candidate_password: str,
    *,
    repo,
    verifier_cache,
    limiter,
    kdf_pool,
) -> tuple[PasswordStep, CurrentCredentialMeta | None]:
    # account_id/tenant_id must be resolved from trusted identity store.
    if not limiter.allow_before_kdf(tenant_id, account_id):
        return PasswordStep.DENIED, None

    # Metadata/version must be read with strong consistency from authority.
    # Never read this from eventual Redis or lagging replicas.
    meta = repo.read_current_security_meta_from_primary(
        tenant_id, account_id
    )
    if meta is None or meta.account_status != "ACTIVE":
        return PasswordStep.DENIED, None

    # Cache key includes immutable credential version.
    cache_key = (
        f"cred:v1:{meta.tenant_id}:{meta.account_id}:"
        f"{meta.credential_version}"
    )
    snapshot = verifier_cache.get(cache_key)

    if (
        snapshot is None
        or snapshot.tenant_id != meta.tenant_id
        or snapshot.account_id != meta.account_id
        or snapshot.credential_version != meta.credential_version
    ):
        snapshot = repo.read_credential_version_from_primary(
            tenant_id, account_id, meta.credential_version
        )
        if snapshot is None:
            return PasswordStep.STALE, None
        verifier_cache.set(cache_key, snapshot, ttl_seconds=30)

    # Policy must match record: NFC/raw UTF-8/legacy.
    # External repo/services must bound input and PHC m/t/p
    # BEFORE running KDF; never pass through tampered verifiers.
    if not repo.verifier_preflight_approved(snapshot):
        return PasswordStep.UNAVAILABLE, None
    try:
        prepared = repo.apply_stored_input_policy(
            candidate_password, snapshot.input_policy
        )
    except ValueError:
        return PasswordStep.DENIED, None

    # Bounded worker pool runs KDF, preventing unbounded KDF execution.
    try:
        with kdf_pool.acquire():
            hasher.verify(snapshot.verifier_phc, prepared)
    except VerifyMismatchError:
        return PasswordStep.MISMATCH, None
    except (InvalidHashError, VerificationError):
        return PasswordStep.UNAVAILABLE, None

    # RECHECK version/epoch after potentially slow KDF computation.
    latest = repo.read_current_security_meta_from_primary(
        tenant_id, account_id
    )
    if (
        latest is None
        or latest.credential_version != meta.credential_version
        or latest.auth_epoch != meta.auth_epoch
        or latest.security_event_version != meta.security_event_version
        or latest.account_status != "ACTIVE"
    ):
        return PasswordStep.STALE, None

    # MATCH is only the password step, NOT full login.
    # MFA/forced-change/session continue in the orchestrator.
    return PasswordStep.MATCH, latest
```

### Non-Negotiable Assumptions

- `read_current_security_meta_from_primary` must provide adequate freshness; if primary DB/authority is unavailable, **fail closed** rather than using stale cached metadata.
- `read_credential_version_from_primary` must ensure the record matches the exact account/version without reading lagging replicas. Metadata and credential snapshot fetched in two reads can **race**; code handles this via version checks, though production may need proper transactional/snapshot consistency.
- `verifier_cache` never stores plaintext, candidate passwords, MFA sessions, or `MATCH` outcomes. It acts purely as a copy of the verifier record.
- `repo.verifier_preflight_approved` must check algorithm allowlists, PHC format, cost/resource bounds, and sizes prior to Argon2id. `hasher.verify()` extracts salt and cost from the PHC automatically without generating a new salt.
- `repo.apply_stored_input_policy` must enforce the credential's exact normalization/encoding (e.g., `utf8-nfc-v1`); never arbitrarily call `strip()/lower()`.
- `kdf_pool.acquire()` represents an admission semaphore; **every** verify/dummy/hash/rehash path must obey real concurrent KDF budgets.
- `MATCH` after the final check can still race with a subsequent password change. **The session service must bind tokens to epochs, and resource servers must reject old epochs promptly**; never interpret the return value as "full session granted".
- The example uses default `PasswordHasher()` for brevity. Production must **pin and benchmark configurations**, rather than relying on library defaults across upgrades.

### Should We Switch Local Cache to Distributed Redis to Prevent Staleness?

**Not sufficient.** Moving from local cache to shared Redis ensures nodes see a single shared copy, yet until Redis receives post-commit invalidation, **all nodes still see the old value**. Strong consistency is a property of the **authorization protocol and authority**, not an automatic property of a centralized cache.

## 13. SQL and Transactional Outbox for Password Change/Reset

Password changes require **consistent writes** before caches reflect updates. Minimal illustrative PostgreSQL schema:

```sql
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    input_policy VARCHAR(40) NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE account_security_state (
    account_id BIGINT PRIMARY KEY,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    security_event_version BIGINT NOT NULL DEFAULT 1,
    password_change_required BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE auth_outbox (
    event_id UUID PRIMARY KEY,
    account_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    credential_version BIGINT NOT NULL,
    auth_epoch BIGINT NOT NULL,
    published_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Note:** this schema omits account/tenant tables, reset grants, MFA factors, audit ACLs, batch indexes, and retention policies. Production requires foreign keys / tenant binding, unique constraints, event publishing protocols, and strict access controls. Outbox rows should contain **metadata only**, never plaintext passwords, verifiers, or recovery tokens.

### Illustrative Password Change Transaction

```sql
-- Pseudocode coordinating statements inside ONE transaction.
BEGIN;

-- Orchestrator already verified change/reset authorization and
-- hashed the new password with a KDF + fresh salt; NEVER write plaintext to DB.

SELECT credential_version
FROM password_credentials
WHERE account_id = :authorized_account_id
FOR UPDATE;

-- Must check version, recovery grant, account state, forced-change
-- events, and valid proof INSIDE transaction prior to UPDATE.

UPDATE password_credentials
SET password_verifier = :new_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE account_id = :authorized_account_id
  AND credential_version = :expected_version
RETURNING credential_version;

UPDATE account_security_state
SET auth_epoch = auth_epoch + 1
WHERE account_id = :authorized_account_id
RETURNING auth_epoch;

-- Consume grant/reset token for exact account/purpose and record audit/outbox
-- IN THE SAME transaction; check row counts and roll back on error.

INSERT INTO auth_outbox (
    event_id, account_id, event_type, credential_version, auth_epoch
) VALUES (
    :event_id, :authorized_account_id,
    'PASSWORD_CHANGED', :new_credential_version, :new_auth_epoch
);

COMMIT;
```

If CAS/UPDATE returns **0 rows**, roll back and **never reuse** old proofs/grants as if the operation succeeded. Post-commit, an outbox worker can delete old verifier cache keys, revoke refresh tokens, and send notifications idempotently. Still, **never depend on the worker having run to block old passwords**: authoritative versions and session epochs must govern security decisions.

### Lock Ordering Matters

If one transaction locks `password_credentials` then `account_security_state`, while another locks in reverse order, deadlocks can occur under load. Standardize a **consistent lock order** with safe retries on transaction errors, ensuring **retries never reuse an already-consumed recovery grant without rechecking** or overwrite newer credentials.

For **lazy rehashes during login** (not real password changes), transactions normally CAS only `password_verifier`, `input_policy`, and `credential_version`. Never bump `auth_epoch` or `password_changed_at` unless policy requires it; this distinction prevents logging users out whenever work factors upgrade.

## 14. Redis Invalidation: Pub/Sub, Streams, TTLs, and Versions

Systems can combine several mechanisms to shrink stale windows:

| Mechanism | Benefit | Limitation |
| --- | --- | --- |
| `DEL key` after password change | Simple, removes known entries | Misses local caches and post-DEL stale refill races |
| Redis Pub/Sub | Near real-time invalidation to subscribers | Offline subscribers miss messages; not a durable log |
| Redis Streams / queues with consumer state | Supports retries/acks per design | Still has lag/duplicates/reordering; not transactional with DB |
| Transactional outbox | DB change and event insert commit together | Post-commit publish/consume remains asynchronous |
| Short TTL | Bounds lifetime of un-deleted keys | Does not immediately close stale windows |
| Immutable keys by `credential_version` | Blocks stale entries from overwriting newer version keys | Needs authoritative current-version check; old keys still hold verifiers |
| Monotonic versions/tombstones | Allows discarding late stale events | Requires defined authority and handling lost updates |

### Invalidate–Populate Race

```text
T1: Node A cache misses, reads lagging replica -> H0/v7.
T2: Node B changes password on primary -> H1/v8.
T3: Worker gets v8 event, runs DEL key in Redis.
T4: Node A executes SET cache=H0/v7 after worker's DEL.
T5: Node C keeps getting H0/v7 from Redis until TTL expires.
```

**Cannot be solved merely by "deleting cache faster".** Remedies include immutable versioned keys with authoritative current-version metadata, version-checked compare-and-set, reading from primary when freshness is required, or **not caching verifiers in auth decision paths**.

With unversioned cache keys, guard against **stale fills** (prevent old entries from overwriting newer events). Redis Lua scripts or CAS can check versions/tombstones within **one Redis transaction**, yet if Redis's version state lags due to lost events, it still is not an authority. **Never equate internal Redis atomicity with consistency against an external DB transaction.**

## 15. Read Replicas and Multi-Region: Replicas Are Caches in Consistency Terms

In multi-region setups, a common optimization reads password verifiers from a read replica near the user. This feels less risky than Redis, yet **replicas can lag behind the primary**:

```text
Region A primary:
    Password P0 -> P1 committed, version=8, epoch=9.

Region B replica:
    Still sees verifier H0, version=7 for 400 ms.

Login from Region B:
    Verifies P0 against H0 -> MATCH if unguarded.
```

Never assume "reading from SQL" always implies strong consistency. Verify:

- Does the DB driver read the **primary**, a read replica, a cache layer, or a follower?
- Are **read-after-write** or **linearizable reads** available for credential/security state in this environment?
- Do cross-region failovers or split-brain topologies allow two sources to accept password writes?
- How do staleness and lag behave during network partitions or replication backlogs?
- Are tokens issued in region B rejected promptly once region A commits a new auth epoch?

**Rule:** security decisions requiring immediate revocation must anchor to an **authority with matching consistency semantics**. You may designate one home region/leader for credentials and security epochs, or use a verified synchronous protocol. Never promise "global instant revocation" with asynchronous replication and everywhere-offline token verification.

### Partitions and Safe Choices

If region B loses connectivity to the authority while holding cached credentials, two goals conflict: **availability** and **rejecting revoked credentials**. When security requires freshness, **never fail open from stale cache** merely to keep logins running. Return temporary errors, ask users to retry, or route to paths with an available authority; document availability/security trade-offs per account tier.

## 16. Session Caches and JWTs: Related, Yet Distinct From Password Verification

After password and MFA succeed, systems do not force users to run Argon2id on every HTTP request. That is the role of **sessions/cookies or access tokens**, not caching password verification outcomes to log in again.

An illustrative session token may carry:

```json
{
  "sub": "opaque-account-id",
  "sid": "opaque-session-id",
  "auth_epoch": 9,
  "amr": ["pwd", "otp"],
  "iat": 1000,
  "exp": 1300
}
```

These timestamp numbers are **illustrative placeholders**, not meaningful production Unix times. Tokens must be signed/verified per approved protocols; this is never license for clients to craft JSON and log in.

When a password changes:

1. Decide **which sessions must be revoked** and when `auth_epoch` increments.
2. Update or revoke refresh tokens / session stores per policy.
3. Resource servers must validate tokens/sessions, including epoch/revocation checks where required.
4. If resource servers cache epochs for 60 seconds, they may accept old tokens within that window. **Never claim instant revocation if the architecture only guarantees eventual revocation.**

**Stateless JWTs do not self-destruct when a user changes their password.** If resource servers only verify signatures and `exp`, unexpired tokens keep working until expiry. Solutions balance short TTLs, introspection/state checks, revocation lists, epoch checks, and availability.

### Password Changes and In-Flight Access Tokens

Even when password verification / epoch checks occur close to token issuance, a password change can commit right afterward. **Binding sessions to epochs** ensures requests using old-epoch tokens post-commit are rejected at authorization checks—provided epoch lookups are fresh enough. A stale epoch cache at the gateway recreates the exact same flaw in the token layer.

## 17. MFA, Step-Up, and Password Hashing Are Three Separate Steps

Caching password verifiers or password MATCH results must **never**:

- Turn `password_verified=true` into `mfa_verified=true`.
- Skip TOTP/passkeys because the user "logged in recently" when an action requires **fresh step-up**.
- Let someone holding a leaked password remove a second factor via weak reset paths.
- Treat a valid email recovery token as automatic authorization to skip MFA when policy demands independent factors.
- Clear `password_change_required` merely because a lazy rehash raised Argon2id cost.
- Skip checking whether a session was just revoked due to an incident or disabled account.

A full-access session must represent **every verified authentication context element**: account, purpose, freshness, completed factors, step-up timestamps, security epoch, and scope limits. Caching session metadata is permitted only if consistency and revocation match required assurance.

### Challenge/OTP Stores Are Not Password Verifier Caches

TOTP may require preventing code reuse within the same time step; WebAuthn needs challenge/transaction state; reset tokens are single-use. This state may live in Redis or a DB, yet requires **TTLs, atomic consumption, and account/purpose binding**—never sharing TTL/eviction semantics with credential verifiers. When Redis fails, never default to skipping OTPs and accepting passwords alone.

## 18. Work Factors, Cache Hits, and KDF Budgets

Password KDFs like Argon2id/scrypt intentionally consume RAM. If caching speeds up verifier reads while KDF call volume stays unchanged, **verification RAM costs remain**:

```text
Memory cost per Argon2id call: 64 MiB
Concurrent KDF verifications: 40

Estimated working RAM:
    40 × 64 MiB = 2560 MiB = 2.5 GiB
```

This is **estimated algorithmic working memory**, excluding process heaps, DB clients, thread stacks, cache clients, or OS overhead. If 200 requests arrive together, Redis cache hits do not stop 200 concurrent Argon2id calls from running.

Necessary protective layers:

| Layer | Enforcement | Why Needed |
| --- | --- | --- |
| **Pre-KDF rate limits** | By trusted IP/prefix, account/attempted identifier, tenant/global | Stops bots from triggering unbounded KDF runs |
| **KDF semaphore / worker pool** | Bounded concurrency by RAM/CPU and cluster totals | Prevents OOM and event-loop blocking |
| **Bounded queues** | Throttle/reject as backlog grows | Avoids holding unbounded password requests in memory |
| **Input sizes** | Byte limits after Unicode policy and on request bodies | Stops huge payloads from costing normalization/encoding work |
| **Verifier preflight** | Algorithm/version allowlist, `m,t,p` or `N,r,p`/iterations | Stops tampered PHCs from forcing huge RAM allocations |
| **Rehash quotas** | Throttle lazy rehashes under high load per policy | Stops verify + new hash from causing rehash storms |
| **Metrics and load tests** | p50/p95/p99, peak RAM, queue depth, KDF in-flight | Ground costs/concurrency in evidence |

**Never cache verification outcomes to dodge KDF concurrency design.** To avoid re-entering passwords on subsequent requests, use secure sessions properly protected—never a cached `password_ok` boolean.

### Distributed Rate Limiting and Atomicity

A Redis limiter should use atomic increments/expiries or tested token-bucket/sliding-window algorithms. If every node tracks a local 5-attempt counter, a bot spreading requests evenly across 12 nodes gets far more attempts than intended. Conversely, an overly strict cluster-wide limiter keyed solely on shared NAT IPs can lock out legitimate users.

A Redis outage must never lead to `if redis_down: allow_every_login()`. Design a **degraded-mode policy** with hard KDF bounds, request budgets, and appropriate temporary responses; sensitive reset/MFA flows may need to reject until the store recovers.

## 19. Caching and Lazy Rehashes: Avoiding Verifier Rollbacks

When raising Argon2id memory cost or migrating bcrypt/PBKDF2 to Argon2id, a valid login can generate a new verifier. If caches still hold H0, rehashing requires care:

```text
T0: DB H0/v10; cache H0/v10.
T1: Node A reads H0/v10 and verifies MATCH.
T2: Node B changes password, DB H2/v11.
T3: Node A rehashes old password into H1.

WRONG:
    UPDATE password_credentials SET verifier=H1 WHERE account=A;
    -> H2 overwritten, old password comes back to life!

RIGHT:
    UPDATE ... SET verifier=H1, version=11
    WHERE account=A AND version=10 AND verifier=H0;
    -> 0 rows; H1 discarded, stale cache invalidated.
```

### SQL CAS for Storage Upgrades

```sql
-- Lazy rehash: run only after password verified MATCH.
UPDATE password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :authorized_account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_phc
RETURNING credential_version;
```

**Never update `password_changed_at` during a lazy rehash** merely for raising `m` or switching algorithms when the actual password did not change. Never auto-clear forced-change flags, auto-revoke all sessions unless policy demands it, or needlessly advance `auth_epoch` causing unwanted logouts.

In caches:

- Version v10 may remain until TTL expires, yet **must never count as current proof** once the DB is at v11.
- Eviction/invalidation is an optimization; **DB CAS** stops stale writers.
- If one node writes a new PHC with `m=128MiB` while another's preflight allows only `m<=64MiB`, logins will fail by node. Rollouts must **enable every node to verify new hashes before enabling new hash creation**.

**Never cache salts/derived hashes in alternative formats bypassing verifier creation policy.** When a legacy raw UTF-8 record upgrades to NFC post-verify, `input_policy` and hash must update atomically via CAS.

## 20. Pepper and Caching: System Secrets Must Not Replicate Arbitrarily

Pepper is an optional secret participating in password hashing schemes, managed outside the DB (e.g., secret manager/HSM) with least-privilege access. If the service uses pepper:

1. **Never store pepper inside Redis credential caches** alongside PHCs.
2. Never build a shared `pepper_cache` lacking access controls, dump protection, and rotation.
3. Never drop pepper when the secret manager fails and verify via a "pepperless" path.
4. Explicitly track key version/ID and input normalization so all nodes share the approved scheme.
5. Plan key rotation/availability; **changing pepper differs from changing salts or costs**.

Buggy example:

```text
if key_manager_unavailable:
    verify_without_pepper(password, stored_hash)  # WRONG: fail-open/downgrade
```

An in-memory pepper cache inside a specific KMS/HSM client design may exist in certain products, yet its lifecycle, rotation, and permissions must be evaluated; **never default to spreading secrets to every node merely to trim network latency**.

## 21. Protecting Credential Caches From Leaks and Cache Poisoning

If keeping password verifiers in cache is truly necessary, treat them as **sensitive cryptographic data** even though hashes are not plaintext.

### Data Protection

- Only authorized services may read/write credential keys; enforce Redis ACLs, TLS/mTLS as needed, network segmentation, and service identity.
- Configure backups/snapshots/RDB/AOF/logging per threat model; avoid retaining cached credentials longer than the source DB. Remember Redis persistence can keep hash copies after key TTLs expire.
- Never include full PHCs in error monitoring, distributed tracing, request-body captures, or debug endpoints.
- Never cache plaintext passwords, normalized passwords, OTPs, reset tokens, recovery codes, or secret pepper.
- Never place verifiers in a cache shared with analytics/reporting or broadly accessible tenants.
- Enforce TTLs and memory eviction so refresh bugs cannot keep stale records cached indefinitely.

### Integrity Controls

- Cache keys must bind tenant/account/version; values must also self-describe and be validated upon read.
- Never trust clients modifying headers, cookies, or query params to pick `credential_version`, algorithm, salt, or work factor.
- Restrict writes: only the auth/repository layer may populate caches from authoritative sources.
- Prevent **stale event reordering**: never let a v7 invalidation overwrite v8 state or reinstate key v7 as current.
- If cache returns a malformed schema, missing metadata, wrong tenant, or cannot verify freshness, **discard the cache hit** and query the authority—never fail open.

**An attacker exfiltrating a Redis credential cache gains another password verifier database to crack offline.** Strong KDFs and unique salts remain essential, yet never remove the duty to minimize where hashes live.

## 22. Safer Performance Optimizations Than Caching Verification Outcomes

Before investing in a credential cache protocol with many proofs to uphold, review lower-risk alternatives:

| Option | When Helpful | What Still Requires Verification |
| --- | --- | --- |
| **DB connection pooling** | DB connects/handshakes bottleneck | Primary read freshness, transactions, and timeouts |
| **Better account lookup indexing** | Queries by identifier are slow | Avoid exposing usernames/emails in arbitrary indexes/caches |
| **Fewer redundant non-sensitive queries** | Repeated profile/config fetches | Security state still requires adequate freshness |
| **Coalescing within one internal request** | One request calls the same repository repeatedly | Never share `verified=true` across requests |
| **Bounded KDF pool and admission** | CPU/RAM overwhelmed by bursts | Never reduce work factors uncontrollably |
| **MFA-completed sessions** | App re-prompts passwords on every API | Revocation/epochs, cookie security, step-up |
| **Read replicas for low-sensitivity metadata** | Profile/settings tolerating slight lag | Never use stale replicas as reset/MFA authorities |
| **Separate KDF workers** | Event loop blocked by synchronous hashing | Never push plaintext to durable queues; cap RAM |
| **Benchmark and tune costs** | Latency exceeds budget | Never drop cost due to bot load; balance security/capacity |
| **Throttle lazy rehashes under high load** | Post-work-factor-rollout double KDF | Never skip forced changes due to secret leaks |

### Request-Scoped Memoization Differs From Authentication Caching

A handler may read `CurrentCredentialMeta` once and pass that object between functions **within one request**. That optimizes internal data passing, yet **does not keep the data authoritative until the end of the request**. After a slow KDF call, still check for races with credential/security epoch changes before granting access.

If two coroutines in the same request call an identical verification, **request-scoped single-flight** can avoid running the KDF twice; however, storing plaintext candidates in maps, sharing outcomes across requests, or bypassing policy variants introduces risk. For most apps, simplifying orchestration so **each password step calls the KDF once** is easier to verify.

### Where Does Caching "Password Verification Success" Make Sense?

After authentication succeeds, **the issued session represents full authentication completion** for a bounded duration. That is session design—using tokens/cookies, scopes, MFA state, expirations, and revocation—not caching a `verify()` result to mint arbitrary new sessions later.

## 23. Observability: Measuring Cache Hits Does Not Prove Security

A dashboard showing `cache_hit_ratio=99%` looks great even while old passwords remain accepted in one region after reset. Measure **correctness and cost**, not merely throughput.

| Metric / Event | Value | Never Collect |
| --- | --- | --- |
| `verifier_cache_hit/miss` | Shows whether cache actually reduces DB reads | Plaintext / candidate passwords |
| `stale_credential_detected` | Counts stale cached versions caught | Full PHCs or hashes |
| `credential_version_guard_latency_ms` | Cost of freshness checks | Secret tokens/sessions |
| `auth_epoch_mismatch_total` | Measures revoked sessions hitting gateways | Full JWT contents |
| `credential_invalidation_lag_ms` | Measures post-commit event lag | Credential values |
| `outbox_queue_lag` / `outbox_retry` | Catches slow/failing workers | Reset grants / OTPs |
| `rehash_cas_conflict_total` | Detects change/reset/rehash races | Old/new verifiers |
| `kdf_inflight` / `kdf_queue_depth` | CPU/RAM budgets | Passwords in queue snapshots |
| `password_verify_duration_ms` by policy | Benchmark Argon2id/legacy | Raw/normalized secrets |
| `rate_limit_denied_total` | Curbing online abuse | Unneeded explicit identifiers |
| `redis_auth_error/unavailable` | Identifies failure domains | Sensitive Redis payloads |
| `login_after_reset_denied` | Confirms stale credentials cannot open sessions | Old password contents |

**Metric labels must limit cardinality and personal data.** Never place `account_id` or email as default per-request Prometheus labels; use an audit store with proper ACLs/retention for account-specific investigations.

### Security-Linked SLOs

Example objectives defined per organizational policy:

- "Zero full sessions issued from revoked credentials under approved synchronization and concurrency test models."
- "Zero KDF requests exceeding configured memory/CPU/concurrency budgets."
- "Post password reset, resource servers enforce `auth_epoch`/revocation per documented mechanisms, verified by tests."
- "Cache outages never downgrade the system to passwordless auth or skip MFA."
- "Zero plaintext passwords or full PHCs in logs/tracing."

These objectives must **be verified** via testing, audits, and telemetry; they cannot be inferred from p99 latency or cache hit ratios.

## 24. Deployment and Rollback Design

If the team confirms credential DB reads are genuinely a bottleneck and proves a safe caching strategy, roll out in sequence:

1. **Define the consistency contract:** when must password changes, resets, account disables, and MFA revocations take effect? Is any stale window acceptable?
2. **Measure cacheless baseline:** DB latency, Argon2id/scrypt cost, request sources, p95/p99, peak RAM, and actual query counts.
3. **Define authority and epochs:** primary credential store, where `credential_version` and `auth_epoch` live, and session usage rules.
4. **Define cacheable data:** ideally non-sensitive metadata; if caching PHCs, obtain security approval, ACLs, and TTLs.
5. **Deploy version guards and fail-closed paths first:** test stale verifiers, DB outages, Redis outages, and delayed events.
6. **Canary on a traffic/region slice**, measuring stale detections, Redis/DB load, p99, and KDF in-flight, not just cache hits.
7. **Run chaos/concurrency tests**, including cache poisoning, reordered invalidations, read replica lag, cross-region partitions, and password-reset vs. login races.
8. **Expand rollout** once session epoch/revocation holds as designed, monitoring anomalous events.
9. **Safe rollback:** disable verifier cache reads and revert to authoritative DB reads. Never change verifier parsers/costs/algorithms or let old sessions bypass policy.

### Rollbacks Must Not Leave Weird Auth Paths

If a new cache fails, rollback should **revert to direct verifier reads** while shedding load within DB capacity. Never replace it with:

```python
# WRONG: fallback when Redis fails.
if cache_unavailable:
    return password_ok_from_last_attempt
```

If the primary DB fails while Redis still holds entries, policy must govern whether **new logins** are allowed per security needs. For systems requiring immediate revocation, **do not issue new sessions from unverified cached verifiers**. Previously issued sessions may follow separate availability policies, yet never to bypass credential/reset revocations.

## 25. Consistency and Security Test Suite

Tests should run across multiple nodes with tools simulating network delay and races, rather than testing a single `get/set` cache helper.

```text
01. Cache miss -> reads primary credential, KDF verifies properly.
02. Cache hit matching version -> still runs KDF, never uses cached boolean.
03. Cache hit stale verifier after password change -> detects STALE.
04. Old password after committed reset -> never issues full session.
05. New password after reset -> verifies accurately on all supported nodes.
06. Cache hit valid PHC while account disabled -> no session issued.
07. Password-change-required flag newly set -> not skipped by stale cache.
08. MFA newly enabled on another node -> password MATCH does not skip MFA.
09. Old token/session epoch -> resource servers actively reject.
10. Unexpired JWT after epoch bumped -> rejected if policy revokes.
11. Login verifying password while reset commits -> stale login cannot grant usable session.
12. Two concurrent password resets -> at most one valid transaction commits.
13. Lazy rehash concurrent with password change -> CAS never overwrites.
14. Delayed invalidation -> version guard still rejects H0.
15. Offline pub/sub subscriber -> never turns stale cache into authority.
16. Redis DEL followed by stale SET from replica -> no session issued on old version.
17. Event v9 arrives before v8 -> never rolls back current-version metadata.
18. Redis reconnect -> never trusts old cache if freshness is unproven.
19. Read replica lag after reset -> never acts as primary auth authority.
20. Cross-region partition -> never fails open against policy.
21. Credential cache mismatched tenant/account -> rejected, never misverified.
22. Malformed cache schema/PHC -> fails closed.
23. PHC m/t/p exceeds budget -> blocked pre-KDF, no OOM.
24. KDF pool saturated -> bounded wait/reject, no unbounded workers.
25. Redis limiter unavailable -> fallback policy bounds load.
26. Bot floods non-existent identifiers -> dummy KDFs remain bounded.
27. Cache holds full PHCs -> ACLs/backups/networks protected per policy.
28. Logs, tracing, metrics -> zero plaintext, PHCs, pepper, reset tokens.
29. Cache eviction under memory pressure -> auth stays accurate via authority.
30. TTL expiry -> reloads current entry, never replays old events.
31. Logout or session revocation -> cached session loses access.
32. MFA challenges/recovery codes -> atomic single-use, never mixed with cached booleans.
33. Legacy Unicode input -> verified per stored input_policy, never silently altered.
34. Legacy bcrypt/PBKDF2 -> dispatched to exact algorithm, no SHA-256 fallback.
35. Rollback verifier cache -> primary login path remains functional.
36. Multi-node canary -> cache correctness does not rely on lucky node routing.
```

### How to Make Race Tests Reproducible

An integration test can insert **barriers** between steps:

```text
1. Create account with password P0, H0, version=7, epoch=8.
2. Have node A look up verifier H0 from cache and pause right before verify.
3. Have node B complete password change to P1: commit H1/version=8, epoch=9.
4. Let node A resume verifying P0 (MATCH against stale H0).
5. Node A must detect stale version/epoch and ISSUE NO ACCESS.
6. If a v8 token had already been created pre-commit, resource servers must
   reject its use once epoch=9 takes effect per policy.
7. Node C verifies P1 successfully and completes valid MFA.
```

**No real passwords are needed** for testing: use synthetic test-only passwords. Distinguish UX races requiring user retry from **security bugs** where the system grants access from a revoked credential.

## 26. Real-World Scenarios

### Scenario A — Caching `password_ok` by Account

A developer caches `password_ok:user42=true` after user42 logs in. Another request sending only `user42` hits the cache and receives a session.

**Analysis:** verification results lack candidate/context binding, enabling replay and password bypass. **Delete this mechanism**; every password login must verify the candidate, or use authenticated sessions with independent tokens and revocation.

### Scenario B — Password Reset While Redis Still Holds Old Verifier

User resets P0 to P1; DB updates. Redis still holds H0 on a node that missed invalidation.

**Analysis:** never rely on TTL alone. The login path must verify authoritative credential versions/epochs; when freshness cannot be guaranteed, read the primary directly or reject temporarily.

### Scenario C — Cache Deleted, Then Repopulated by Stale Fill

Node A reads H0 from a read replica before reset, then stalls. Node B resets and deletes cache. A resumes and writes H0 back.

**Analysis:** deletes do not prevent stale populates. Use immutable versioned keys + authoritative versions or conditional/transactional updates, and never grant access from stale data.

### Scenario D — Redis Shared Between Rate Limits and Catalog

Catalog cache spikes trigger heavy Redis evictions; password attempt counters disappear too. Bots continue guessing.

**Analysis:** separate failure domains, namespaces, and eviction policies by sensitivity; protect limiters and bounded KDF pools. Never let public content caches disrupt login controls.

### Scenario E — Session Epoch Cached Too Long

Auth advances `auth_epoch` after password reset, yet the gateway caches epochs for 5 minutes. Old JWTs keep calling APIs.

**Analysis:** revocation guarantees are only as strong as what the gateway checks. Use authoritative checks or approved bounds; never promise instant logout while gateways accept stale epochs.

### Scenario F — DB Replica Serves Logins Near Users

Region A primary commits a new password; replica B lags 700 ms. User logs in to region B with the old password.

**Analysis:** staleness is not exclusive to Redis; replicas also lack immediate freshness. Where immediate revocation is required, anchor authorization decisions to primary/strongly consistent authorities.

### Scenario G — Cache Hit Rate Rises While p99 Stays Flat

After caching PHCs, DB QPS drops noticeably, yet login p99 barely moves. Argon2id still dominates latency.

**Analysis:** caching optimized the wrong bottleneck while adding verifier-exposure risk. Consider removing the cache and optimizing admission/KDF concurrency, DB profiles, and session architecture using real measurements.

### Scenario H — Lazy Rehash Overwrites New Password With Old PHC

Node A verifies H0 and computes H1 to raise work factor; node B resets to H2. Node A writes H1 without CAS.

**Analysis:** a race independent of caching. Enforce CAS on credential version and old verifier; never write H1 once a new password has committed.

### Scenario I — Pepper Stored Alongside Verifiers in Redis

To avoid calling the secret manager, the app stores pepper next to PHCs in Redis. A Redis backup leaks.

**Analysis:** two security layers were collapsed into one failure domain. Pepper must stay separate under secret/HSM policies and rotation. Never cache pepper beside verifiers.

### Scenario J — MFA Added While Account State Cache Stays Stale

User enables TOTP. Node A holds `mfa_required=false` in local cache for a minute and permits password-only login.

**Analysis:** MFA status is security state, never eventually consistent profile metadata if policy requires immediate enforcement. Factor/version checks need fresh sources and matching session flows.

### Scenario K — Dummy Verifier DoS After Raising Work Factor

To prevent account enumeration, the API runs dummy 128 MiB Argon2id verification on every unknown email. Bots flood thousands of fake identifiers.

**Analysis:** caching a dummy verifier does not reduce its compute memory cost; enforce pre-KDF limits, bounded worker budgets, availability/timing tests, and avoid unbounded allocations.

### Scenario L — Cache Outage Causes Service to "Skip Password Check"

When Redis disconnects, code falls back to `verified=true` to reduce login disruption.

**Analysis:** severe fail-open bug. Fall back to authoritative DB reads within budget or reject temporarily; never turn cache outages into authentication bypasses.

## 27. Pre-Production Architecture Checklist

| Question | Passing Condition |
| --- | --- |
| Are credential cache, auth-result cache, and session store separated? | Cached `password_ok` never used to issue sessions |
| Was DB bottleneck measured vs. password KDF? | Clear evidence whether cache benefit justifies risk |
| Are password verifiers treated as sensitive data? | ACLs/TLS/backups/retention enforced and excluded from logs |
| Are plaintext/normalized passwords and HMAC secrets kept out of caches? | No password store or password-equivalent digests created |
| Is there an explicit authoritative credential source? | Eventual Redis never treated as current version authority |
| Is `credential_version` enforced on every change/reset/rehash? | Stale reads caught, CAS prevents overwrites |
| Are `auth_epoch`/revocations enforced on sessions when required? | Resource servers reject old-epoch tokens |
| Have verify–reset–issue races been tested? | No access granted from stale credentials |
| Are primary/strongly consistent reads used for security state? | Replica lag never mistaken for current state |
| Does invalidation have outbox/retry/idempotency? | Delayed/lost events never break correctness |
| Are DEL–SET races and out-of-order events handled? | Versioned/tombstoned cache or no cache |
| Are tenant/account/version isolated in cache keys? | No cache poisoning or cross-tenant leaks |
| Are algorithm/cost/input policies checked pre-KDF? | Tampered PHCs cannot trigger OOM |
| Are rate limits and cluster KDF worker caps enforced? | Cache hits do not replace resource protection |
| Are dummy verifier strategy and limits in place? | No account leaks or KDF DoS |
| Are MFA/forced-change/security event states protected? | Password MATCH never skips MFA |
| Does rehash use CAS and preserve compromise flags? | Storage upgrades never restore old passwords |
| Does Redis/DB/KMS unavailability fail closed? | Never skips passwords, pepper, MFA, or epochs |
| Were cross-region/replica lag chaos tests run? | Consistency semantics known under network partitions |
| Are stale, invalidation lag, and epoch mismatch metrics tracked? | Consistency measured, not just cache hits |
| Is rollback to authoritative DB available? | No cache-only auth path left active on faults |
| Is the guaranteed session revocation window documented? | Never promises instant revocation if eventual |

## 28. Takeaways

- **Caching a password verifier is fundamentally different from caching a password verification result.** Reusing `verify()==true` across requests is not valid login evidence and normally **should not be cached**.
- **Password verifiers remain sensitive data**, even though salts are not secret. Putting PHCs in Redis widens hash-leak and offline-guessing surfaces, requiring ACLs, network security, log sanitization, snapshot protection, and TTLs.
- **TTLs and pub/sub do not guarantee immediate revocation.** After password change/reset, cached verifiers or read replicas can be stale; immediate guarantees require authority/version/epoch enforcement rather than asynchronous invalidation alone.
- **Credential version protects verifier consistency; auth epoch protects sessions/tokens.** Checking right before token issuance can still race; token-accepting services must enforce revocation/epochs per policy.
- **Cache hits do not bypass Argon2id/scrypt verification.** Salts, work factors, and memory costs still apply; bounding KDF concurrency and pre-KDF rate limiting are what curb online resource abuse.
- **Rehash after MATCH with a fresh salt and CAS**, preventing stale logins from overwriting changed passwords or clearing forced-change flags. Re-hashing a leaked password does not make it secret again.
- **MFA, reset grants, and sessions have distinct lifecycles.** Password MATCH never permits skipping MFA or issuing full sessions on restricted accounts.
- **Prefer lower-complexity designs:** read verifiers straight from the authoritative DB when costs are acceptable, optimizing DB/admission/sessions first; cache PHCs only with measured justification and a verifiable consistency model.

### References

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): protecting login flows, reauthentication, anti-enumeration, and rate limiting.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password verifiers, salts, pepper, Argon2id/scrypt/bcrypt/PBKDF2, and hash upgrades.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session identifiers, lifecycles, invalidation, and cookie protection.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, single-use, session revocation, and safe recovery.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, step-up, and backup factors.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): managing credentials, verifiers, authenticators, and sessions.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): memory cost, time cost, and parallelism in Argon2id.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): memory-hard scrypt and `N,r,p` parameters.
- [Redis Documentation — Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): message delivery characteristics and limits when subscribers disconnect.
- [Redis Documentation — Streams](https://redis.io/docs/latest/develop/data-types/streams/): event streams, consumer groups, acknowledgments, and handling delays/duplicates.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction isolation levels, read/lock consistency, and transaction behavior.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()`, `check_needs_rehash()`, salts, and PHC verifiers.
