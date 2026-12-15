# Cross-Service Versioning in Distributed Password Hashing Deployments

## 1. One System, Multiple Versions: Why Is This a Security Problem?

An application starting out as a single login process might simply call `bcrypt.checkpw` and write bcrypt verifiers to a database. As it grows, the system typically spans multiple **authentication services**, API gateways, password-change/reset services, account import workers, session stores, caches, database replicas, and deployment regions. These components are not always updated simultaneously.

Suppose service A upgrades to **write Argon2id**, while service B in another region only knows how to verify **bcrypt**. A user changes their password on A, and their next login request is load-balanced to B: the right password is reported as wrong. Conversely, if B retains permission to **write bcrypt** after A raised policy, a password reset routed through B could **downgrade the storage** of an already-migrated account.

This topic, **"Cross-Service Versioning"**, in the **Distributed Systems** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, focuses specifically on resolving these version discrepancies. The module's objective is understanding how to store and verify passwords securely against **offline guessing**, distinguish password hashing from general encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply salts, tune cost, upgrade hashes, and protect the login flow.

**Core challenge:** a password verifier is data **written by one service version** that may need to be **read by another service version**, while an account's credential can be **changed, reset, or revoked concurrently**. The system must guarantee both **data compatibility** and **correctness of login authorization**, not merely that APIs return HTTP 200.

> **Principle:** Decouple **capability to read old verifiers**, **permission to write new verifiers**, **credential state versions**, and **mandatory security policy**. Deploy compatible readers before enabling new writers; never use code rollback as an excuse to silently downgrade algorithms or restore changed passwords.

### Learning Outcomes

After this lesson, you will be able to:

1. Classify the types of versions in a distributed authentication system and explain why they are **not interchangeable**.
2. Build a compatibility matrix across reader services, writer services, hash formats, and KDF parameters.
3. Design an **expand → migrate → contract**, or **dual-reader/single-writer**, rollout verified at each stage.
4. Prevent **credential overwrite** bugs using CAS/transactions and separate real password changes from format-only rehashes.
5. Handle caches, replicas, message buses, delayed/duplicate events, and multi-region setups without accepting revoked credential versions.
6. Version pepper/keys, schemas, and API contracts while avoiding **downgrades** when a service or dependency fails.
7. Plan canaries, rollbacks, observability, mixed-version testing, and incident response during uneven deployments.

## 2. Types of "Versions" to Distinguish

Never rely on a single generic `version=3` field and assume every component is on generation 3. There are at least **seven independent versioning axes**:

| Axis | Example | What It Governs | Do Not Confuse With |
| --- | --- | --- | --- |
| **Service/image version** | `auth-service 4.8.2` | Deployed code and dependencies | Stored format of individual users |
| **API contract version** | `/auth/v2` or message `schema_version=2` | Request/response/event structure | KDF work factor |
| **Verifier format** | `argon2id-phc-v19`, `bcrypt-2b`, `pbkdf2-v1` | Parser, algorithm, and encoding to read | System-wide new-write policy |
| **KDF algorithm/metadata version** | Argon2 `v=19`, bcrypt prefix; `m/t/p`, iterations | How to compute and verify a specific record accurately | Microservice SemVer |
| **Hash policy version** | `password-policy-2026Q4` | Target algorithm, cost, lengths, migration rules | Whether the credential itself actually changed |
| **Pepper/key version** | `pepper-key-v3` | Secret/version used in the password verifier scheme | Per-account salt |
| **Credential state version** | `verifier_revision=17`, `credential_epoch=6` | Concurrent write control and session revocation | Library version or policy version |

**Especially important:** changing from bcrypt to Argon2id **does not mean** the user changed their password. Rehashing the same password at a new cost **should not necessarily revoke all sessions**. Conversely, changing/resetting a password may keep the same algorithm, yet must advance the **credential epoch** to apply session invalidation policies.

### 2.1. Stored Verifiers Are Read in the Future

An encoded Argon2id verifier might look like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded_salt>$<encoded_digest>
```

This is an **illustrative string with placeholders**, not a verifiable value. It demonstrates that the **record carries its own metadata so verifiers read the exact salt and cost used at creation**. Reading services must never substitute new policy `m/t/p` values to compare against an old digest.

With bcrypt, prefix/cost and salt sit inside the string; with PBKDF2/scrypt, many applications store parameters in separate columns or custom formats. Formats must have explicit **allowlists**, versions, and resource bounds enforced before running the KDF.

### 2.2. New Application Version Does Not Mean All Records Are New

Even after 100% of Pods run the new service version, the DB can still hold **old bcrypt or PBKDF2** records for accounts that have not logged in yet. An application can simultaneously have **new service code**, an **Argon2id write policy**, and **stored data spanning multiple versions**. All three statements hold true at once.

## 3. Practical System Model

Consider a deployment with these components:

- **Auth API:** accepts login requests, enforces rate limits, verifies passwords, and coordinates MFA.
- **Password-change/reset API:** verifies change/reset authorization and creates new verifiers.
- **Credential store:** stores encoded verifiers, format IDs, and credential state.
- **Session service:** issues or revokes sessions per account/session rules and credential epoch.
- **Worker/import:** sometimes creates or activates credentials for imported accounts.
- **Cache/replica:** reduces latency but may hold stale state.
- **Secret manager/KMS:** provides pepper operations or keys per authorized version.
- **Event bus:** propagates credential-change events to consumers.

```mermaid
flowchart TD
    C["Client / password manager"] --> G["API Gateway + HTTPS"]
    G --> A["Auth service — reader/verify"]
    G --> R["Password reset/change — writer"]
    I["Import/admin worker — writer"] --> P["Credential API / single-writer policy"]
    R --> P
    P --> DB[("Credential DB — verifier, revision, epoch")]
    A --> DB
    A --> M["MFA / Account policy"]
    M --> S["Session service"]
    S --> SC[("Session/epoch cache")]
    DB --> O["Transactional outbox"]
    O --> E["Event bus / consumers"]
    E --> SC
    A --> K["Secret manager/KMS — pepper version"]
    P --> K
```

**Splitting into many services is not mandatory.** Some organizations combine Auth and Password APIs to reduce inconsistency risks and preserve single **credential ownership**. Whether deployed as a monolith or microservices, any node or version able to read or write verifiers must obey the same contract.

### 3.1. Which Services Actually Need to See the Password?

Prefer **minimizing services that receive plaintext passwords**:

- Clients send passwords over HTTPS to an **authorized authentication entry point**; other services receive verified auth claims/results or properly issued protocol tokens.
- Never send passwords, intermediate hashes, or pepper over an event bus for "other services to re-verify".
- Gateways must not log request bodies containing passwords; tracing must use field allowlists.
- A password-change service needs the **new** plaintext password to hash it, but must never pass plaintext through a queue for an asynchronous worker to process later.

Keeping service A free of plaintext passwords is an independent security benefit beyond versioning compatibility.

## 4. Compatibility Matrix Between Writers and Readers

Imagine two formats coexist for a period:

- **F1:** legacy bcrypt with stored parameters.
- **F2:** current Argon2id PHC format.

Consider these service types:

| Service Type | Reads F1 | Reads F2 | Writes F1 | Writes F2 | Rollout Role |
| --- | :---: | :---: | :---: | :---: | --- |
| **S0 — legacy** | Yes | **No** | Yes | No | Must leave the read path before F2 is issued |
| **S1 — compatible** | Yes | Yes | Per transition policy | Per policy, initially off | Deploy compatible reader |
| **S2 — new-writer** | Yes | Yes | **No** | Yes | Issue F2 while still reading F1 |
| **S3 — legacy-closed** | Login denied | Yes | No | Yes | Cutoff after handling remaining F1 accounts |

This matrix describes **capabilities**, not yet whether a rollout is safe. You must know **which nodes can receive traffic, which writers hold write access**, whether DR regions can fail over, and what caches/replicas hold.

### 4.1. Fundamental Compatibility Rule

If **any active reader** can be routed an F2 record, that reader must **support F2** before writers begin writing F2. Otherwise, login success depends on which Pod the load balancer picks.

Concisely:

```text
Every record an active writer can produce
    must be readable by every reader that can receive it.

For all active writer outputs W:
    W ⊆ intersection(read_capabilities of reachable readers)
```

This condition can be met via **a centralized auth service capable of reading the new format**, or **strictly controlled partitioning/traffic routing**. If using routing to isolate zones, you must prove failover, caches, background jobs, replicas, and DR cannot route F2 to an old reader. Relying on "sticky sessions will always route users to the right node" is usually **insufficient as a security invariant**.

### 4.2. Separate Policies Per Service Are a Form of Split-Brain

If `reset-service` writes Argon2id while `admin-tool` still writes bcrypt, **an account can regress along the migration path** whenever the user contacts support. All verifier-creating paths must therefore enforce a **single writer policy** via ownership, API contracts, and DB write permissions, rather than merely sharing an unchecked config file.

**Prefer a single authority for credential writes.** Grant password verifier write access only to a credential service or governed storage layer. If multiple services write directly, all must enforce the same **server-enforced policy version**, never choosing algorithms independently.

## 5. Safe Rollout Sequence: Expand → Migrate → Contract

Changes require **multiple phases** because every reader, writer, worker, and deployment region cannot update simultaneously.

```mermaid
flowchart TD
    A["S0: legacy reader/writer only"] --> B["EXPAND: deploy readers understanding F1 and F2"]
    B --> C{"Do all reachable/DR readers understand F2?"}
    C -- "No" --> D["Do not enable F2 writes; measure and fix coverage"]
    D --> C
    C -- "Yes" --> E["MIGRATE: F2-only writer, readers still F1/F2"]
    E --> F["Rehash on MATCH; reset/change uses F2"]
    F --> G["Inventory legacy + handle dormant accounts"]
    G --> H{"Cutoff / recovery readiness met?"}
    H -- "No" --> G
    H -- "Yes" --> I["CONTRACT: legacy login rejected, safe recovery"]
    I --> J["Remove old reader/dependency, isolate history policy if needed"]
    J --> K["Manage backups/retention and regression tests"]
```

### Phase A — EXPAND Reader

1. Ship adapters reading **F1 and F2** to every node capable of handling logins, including standby regions.
2. During this phase **do not enable the F2 writer**, as older nodes not yet drained from traffic still lack F2 support.
3. Enforce format/algorithm allowlists and bounds on `m/t/p`, bcrypt cost, PBKDF2 iterations, and scrypt `N/r/p` **pre-KDF**.
4. Deploy schema changes holding new metadata without breaking old binaries, if using dedicated version/format columns.
5. Prove the new version understands both **real library-generated verifiers** and permitted legacy data, not just placeholder strings.

### Phase B — MIGRATE Writer

1. After confirming reader coverage, set writer policy to **F2-only** across all registration, change, reset, admin, and import flows.
2. F1 accounts can still log in during transition via approved adapters.
3. Upon `MATCH` against F1, the service **rehashes the just-verified plaintext password** with F2 and a fresh salt, updating DB via CAS/version.
4. Record `hash_created_format` after **commit**, not merely on entering a code branch.
5. Alert immediately if **any new F1 write** appears.

### Phase C — CONTRACT Reader

1. Inventory all **current F1 verifiers** and inactive accounts; never assume readiness simply because 30 days of logs showed no F1 logins.
2. Prepare **safe recovery/reset** for unmigrated accounts, or disable password credentials where another valid method exists.
3. Enable **server-side cutoff**: reject F1 verification on login; public responses must not leak that an account uses F1.
4. Monitor recovery rates, support load, KDF saturation, and post-cutoff legacy attempts.
5. Only after no valid dependency remains, remove F1 login code/libraries. Any remaining **history-only verifier** must be isolated with explicit retention.

**Never invert the order:** enabling the F2 writer before readers are ready breaks logins; disabling the F1 reader before recovery is ready locks out accounts; leaving an F1 writer active under the new policy can **downgrade** already-upgraded data.

## 6. API Contract Version vs. Verifier Version

When an auth endpoint uses `/v2/login`, that **does not require** it to support only Argon2id. The API version describes **how clients talk** to the service; the verifier format is determined by **server-side data** and internal policy.

Example:

```http
POST /auth/v2/login HTTP/1.1
Content-Type: application/json

{
  "identifier": "demo@example.invalid",
  "password": "<password-entered-by-user>"
}
```

This is an **illustrative request**, not a real password. Clients must never pass `algorithm=sha1`, `allow_legacy=true`, `pepper_version=1`, or `skip_mfa=true` to steer the server.

### 6.1. Public Responses and Internal Contracts

| Component | Contract Should Include | Must Exclude |
| --- | --- | --- |
| **Client login** | Generic outcome, MFA challenge, or secure session | Raw password hash, salt, cost, key ID, `account_exists` |
| **Auth service → credential repository** | Internal user ref, encoded verifier + format metadata + row revision | Client-supplied verifier from request |
| **Auth → session service** | Verified auth context, `credential_epoch`, and protected policy outcome | Plaintext password or pepper |
| **Credential → event consumers** | `event_id`, `user_ref`, `credential_epoch`, event schema/version, timestamp | Candidate password, PHC string, reset token |
| **Metrics/analytics** | Counts by format/policy/outcome group, latency buckets | Email/password/hash as metric labels |

If a downstream service needs to "know whether the password was valid", pass it a **trusted verified authentication assertion**, rather than repeating password checks in every microservice. This also avoids maintaining every KDF library everywhere.

### 6.2. Using Versions to Evolve Event Schemas

Example of a **secret-free** event:

```json
{
  "schema_version": 2,
  "event_type": "auth.credential.changed",
  "event_id": "example-evt-9a",
  "user_ref": "internal-user-ref-17",
  "credential_epoch": 12,
  "verifier_revision": 31,
  "change_kind": "password_reset"
}
```

These values are **synthetic samples**, not production events. `schema_version` selects the message parser; `credential_epoch` marks a real credential change; `verifier_revision` governs DB writes. Consumers must version events for **forward/backward compatibility**, enforce policies for unknown versions, and ignore late-arriving stale events.

## 7. Two Special Counters: `verifier_revision` and `credential_epoch`

In distributed systems, a single `version` column invites logic bugs. Consider **two distinct concepts**:

- **`verifier_revision`**: increments whenever stored credential content changes, including format/cost rehashes and password changes/resets. Used for **CAS**, detecting concurrent writes, and preventing overwrites.
- **`credential_epoch`**: increments when **password usability or authentication state changes substantively**, such as password changes, resets, or policy-driven credential revocation. Used in session checks, revocation events, and preventing sessions issued from stale state.

### 7.1. Illustrative Table

| Operation | `verifier_revision` | `credential_epoch` | Explanation |
| --- | :---: | :---: | --- |
| New account registration | Initialized | Initialized | Sets initial state |
| **Rehash-on-login**: bcrypt → Argon2id, same password | **Incremented** | Normally **unchanged** | Storage representation changed, not the user's password |
| **Raise Argon2id cost** after MATCH | **Incremented** | Normally **unchanged** | Work factor changed, no new grant issued |
| Valid **password change** | **Incremented** | **Incremented** | Old credentials should be invalidated per policy |
| Valid **password reset** | **Incremented** | **Incremented** | Evaluate revocation of prior sessions/tokens |
| **Disable password login** | May increment | **Incremented** or separate auth state version | Authentication policy changed |
| **Issue new session** | Unchanged | Unchanged | Session records current epoch |

This is a recommended model, not a universal requirement across all systems. Some systems name these `credential_generation`, `security_stamp`, `password_changed_at`, or dedicated epoch integers. What matters is **defining invariants** and testing them. Using timestamps alone risks coarse resolution, clock skew, and races; counters incremented **atomically at the authority** are easier to reason about.

### 7.2. Why Not Increment `credential_epoch` on Rehash Alone?

If a user logs in through region A and A raises cost, and then region B raises cost under another policy, incrementing the epoch on every rehash can trigger **mass logouts of legitimate sessions** even though users never changed passwords. A "storage optimization" turns into a disruptive security event.

Separate changes in **verifier representation** from changes in **authentication authority**. If a rehash event actually carries another security implication in an organization, policy can mandate different handling—explicitly documented, not emerging accidentally from a shared version column.

### 7.3. Why Sessions Must Track `credential_epoch`

A session or auth flow may be created under `epoch=7`. When the user resets their password, the DB advances epoch to 8. If the session service or resource server keeps accepting `epoch=7` sessions **without checking revocation policy**, the user changed their password yet old sessions remain unexpectedly valid.

For self-contained JWTs, epoch checking may require querying revocation/epoch state from an authority or accepting a **defined invalidation window** until token expiry; no magic makes a token simultaneously 100% stateless and immediately revocable everywhere without a state/check channel.

## 8. Suggested Storage Schema and CAS Transactions

Simple illustrative schema, **not a drop-in production migration SQL**:

```sql
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    encoded_verifier TEXT NOT NULL,
    verifier_format VARCHAR(64) NOT NULL,
    verifier_revision BIGINT NOT NULL DEFAULT 1,
    credential_epoch BIGINT NOT NULL DEFAULT 1,
    policy_version VARCHAR(64) NOT NULL,
    pepper_key_version VARCHAR(64),
    password_changed_at TIMESTAMP NOT NULL,
    last_rehashed_at TIMESTAMP
);
```

Column names are illustrative. If an account has **multiple login methods** (password, passkey, SSO), model identity/credentials separately and define epochs per **revocation scope** for each method.

### 8.1. CAS When Rehashing the Same Password

```sql
-- PSEUDOCODE SQL: new hash computed from candidate verified as MATCH.
UPDATE account_credentials
SET encoded_verifier = :new_encoded_argon2id,
    verifier_format = 'argon2id-phc-v19',
    policy_version = :current_policy_version,
    verifier_revision = verifier_revision + 1,
    last_rehashed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision
  AND credential_epoch = :observed_epoch;

-- Updated rows = 1: rehash succeeded.
-- Updated rows = 0: concurrent write occurred; DO NOT blindly overwrite.
-- Do not increment credential_epoch merely for a format/cost rehash.
```

**Critical condition:** values used in `WHERE` must come from a trusted snapshot; counters are incremented atomically at the **writer authority**. If a node in region A updates only a local copy while two regions independently accept writes, CAS on a local replica **is insufficient** for global ordering.

### 8.2. Password Change/Reset Must Increment Epoch

```sql
-- PSEUDOCODE SQL: within an authorized change/reset transaction.
UPDATE account_credentials
SET encoded_verifier = :new_encoded_verifier,
    verifier_format = :new_format,
    policy_version = :policy_version,
    verifier_revision = verifier_revision + 1,
    credential_epoch = credential_epoch + 1,
    password_changed_at = :now
WHERE user_id = :user_id
  AND verifier_revision = :observed_revision;

-- Within compatible transaction / atomic boundary:
--   consume valid reset token (if reset);
--   add previous verifier to password_history per retention;
--   record outbox intent to revoke sessions / notify user;
--   COMMIT.
```

If the session store or email provider sits outside the database transaction, **outbox + retryable/reconcilable processing** is needed. Never report "all sessions revoked" while the event has not yet been processed per the architecture's guarantees.

### 8.3. Two Requests Arriving at Different Service Versions

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth S2
    participant B as Reset S2
    participant DB as Credential authority
    U->>A: Login with current password
    A->>DB: Read F1, revision=10, epoch=4
    DB-->>A: Verifier F1 snapshot
    Note over A: Verify F1 MATCH; prepare F2 rehash
    U->>B: Valid reset to new password
    B->>DB: Change password; revision=11, epoch=5
    DB-->>B: Commit OK
    A->>DB: Rehash CAS expected revision=10, epoch=4
    DB-->>A: Conflict — 0 rows updated
    Note over A: Do not resurrect old password
    A->>DB: Re-check epoch/state before issuing session
    DB-->>A: Epoch=5
    A-->>U: Require reauthentication per policy
```

This is why "the new service version runs fine" is never enough. **Credential correctness** requires consistency mechanisms and conditional writes even when every service uses the same library.

## 9. Choosing a Single Authority for Credentials in Multi-Region

### 9.1. The Eventual Consistency Problem

If regions A and B read/write password verifiers to **two eventually converging copies**, this can occur:

1. A accepts a password reset from P1 to P2 and increments the epoch.
2. B still has the stale snapshot P1; continues verifying P1 and issuing sessions.
3. B concurrently rehashes P1 or updates a local version.
4. When replication converges, the system must resolve conflicts between P1/P2. Timestamp-based last-write-wins can **resurrect P1**.

For credentials and access revocation, "eventual last write wins" conflict resolution **should not be considered safe by default**. Clock skew, replication lag, and failovers complicate reasoning about "the latest version".

### 9.2. Viable Architectures

| Architecture | Advantage | Must Control |
| --- | --- | --- |
| **Single primary/leader credential store** | Clear write order, strong CAS | Failover, quorum, and cross-region latency |
| **Per-user home region** | Single writer/authority per user | Routing/fencing when moving home region and handling region outages |
| **Distributed strongly consistent DB** | Linearizable read/write semantics by design | Latency cost, availability, and deployment limits |
| **Eventual replicas for cache/read only** | Lower latency/DB load | Never use stale verifiers to issue sessions violating policy |
| **All-region active-active writes** | Broad availability | Strict conflict resolution needed; local CAS is insufficient |

**Design recommendation:** maintain **one consistently ordered source of truth** per account/credential and **read-freshness rules** at session issuance. Read replicas serve less-sensitive data well, yet **reading a stale password verifier** or **stale `credential_epoch`** can defeat change/reset policies.

### 9.3. Fencing During Failover

In a leader-based system, if an old leader has not yet learned it lost authority, it may briefly continue accepting writes. Use **fencing tokens/terms** or database/consensus mechanisms so writers holding an old leadership epoch **cannot commit** once a new leader is elected.

Never use application-host timestamps as absolute proof that one writer is newer. Clocks drift; credential ordering requires authority-supplied ordering or proper transaction semantics.

## 10. Caching Verifiers and Sessions: Stale Data Is a Security Issue

### 10.1. Password Verifier Caching Is Rarely a Free Optimization

Caching `encoded_verifier` across services creates additional sensitive copies and can allow logins with an old password **after a user resets**, if caches are not invalidated. Even with strong Argon2id, **running the KDF on a candidate matching the old cached verifier** still yields `MATCH`.

If caching is required:

- Define **explicit TTLs** and accepted stale-credential risk (if any).
- Use **revision/epoch** to validate cache entries rather than reading blindly.
- Actively invalidate after password change/reset via events and/or authority checks.
- For high-sensitivity actions, require a **strong read** from the credential authority instead of relying solely on cache.
- Do not share verifier caches broadly with services that do not verify passwords; protect RAM, dumps, logs, and access controls.

### 10.2. Event-Driven Invalidation Does Not Mean Instant Revocation

An `auth.credential.changed` event can be delayed, delivered **at least once**, arrive out of order, or miss a downed consumer. If the session service relies solely on events to update a local cache, a **stale window** exists.

Options to state honestly:

1. **Introspection / authoritative epoch check** when making access decisions: increases freshness at the cost of latency/dependency.
2. **Short-lived tokens + eventual revocation:** shrinks the window, though not instant revocation.
3. **Push invalidation + periodic reconciliation:** reduces staleness in normal operation, while still handling lost events/outages.
4. **Transactional authority session DB** for especially sensitive decisions.

Never claim "resetting a password immediately revokes every JWT" solely because an asynchronous event was published.

### 10.3. Pseudocode: Idempotent and Monotonic Consumer

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CredentialChanged:
    event_id: str
    user_ref: str
    credential_epoch: int
    schema_version: int


def apply_epoch_event(event: CredentialChanged, epoch_store) -> str:
    # epoch_store is an atomic adapter using verified schemas and
    # authenticated event sources; not a production in-memory dict.
    if not isinstance(event, CredentialChanged):
        return "invalid"
    if event.schema_version != 2 or event.credential_epoch < 1:
        return "unsupported"
    if not event.event_id or not event.user_ref:
        return "invalid"

    # atomic_max is an atomic/monotonic operation on the same
    # user_ref key, preventing stale events from rolling back newer epochs.
    applied = epoch_store.atomic_max(
        user_ref=event.user_ref,
        new_epoch=event.credential_epoch,
        idempotency_key=event.event_id,
    )
    return "applied" if applied else "duplicate_or_old"
```

**Limitations:** the example only illustrates the consumer and the **non-decreasing epoch** invariant. It does not implement transport authentication, authorization, replay windows, transactional outbox, or session invalidation. Trusting an event from a bus must rest on authorized source identity, not an arbitrary client-supplied `schema_version=2`.

## 11. Policy Versioning Across Services: Preventing Configuration Drift

Even when every service reads Argon2id, they may have **different cost policies**:

- A writes `m=65536,t=3,p=1`, B writes `m=32768,t=2,p=1`.
- A automatically rehashes up to its cost; B sees a hash "different from policy" and rehashes **down to lower cost**.
- Requests bouncing between A and B cause **rehash ping-pong**, wasting CPU/RAM and increasing CAS conflicts.

You must distinguish **readers compatible with multiple valid costs** from **writers bound to a single target policy**.

### 11.1. Non-Downgrade Invariant

One way to specify the rules:

```text
Reader:
    verify(stored_format, stored_parameters) per allowlist + cost bounds

Writer:
    create_hash(candidate, approved_active_policy)

Rehash decision:
    only when verified MATCH
    and stored verifier is eligible for upgrade to active policy
    never rehash to a policy known to be weaker or retired
```

Never use `check_needs_rehash` across differently configured instances as the arbiter of policy **recency**. A library's `check_needs_rehash` compares parameters against local config and **has no knowledge of system-wide security policy**. Rehash only when the target policy version is explicitly authorized.

### 11.2. Policy Authority and Drift Detection

| Requirement | Implementation |
| --- | --- |
| Every writer knows the target | Signed/authenticated policy source, approved deployment |
| No old formats written on config regression | Storage/credential API rejects retired writer policies |
| Support old versions without downgrading | Separate reader allowlist from writer allowlist |
| Old service returns via rollback | Startup/health checks validate **minimum writer policy** |
| Uneven multi-region rollout speed | Report coverage per region/worker/DR, not just one global dashboard |
| FIPS needs / differing library capabilities | Target algorithm per applicable regulation; never assume identical setups |

**There is no single "universally safe cost number".** Argon2id/bcrypt/scrypt/PBKDF2 require memory/latency/load benchmarking and compliance with current standards. The crux of this lesson is that **every writer service enforces the same active policy**, never tweaking costs independently.

## 12. Pepper and Key Versions Under Uneven Deployments

Some systems add **pepper or HMAC operations** to protect password verifiers under their threat model. Pepper differs from salt: **per-verifier random salts are usually non-secret**, whereas pepper must live in a secret manager/KMS/HSM with separate permissions and lifecycles.

### 12.1. Separating Key Usage Capability From Writer Policy

| State | Reader | Writer |
| --- | --- | --- |
| Transition from key K1 to K2 | May need to verify K1 and K2 schemes per policy | **Only create verifiers using K2** once ready |
| Post-K1 cutoff | K1 no longer used for login; unmigrated accounts use recovery | K2 only |
| Pepper/KMS outage | `ERROR/UNAVAILABLE`, approved fallback without bypassing key | Never create hashes using a weaker scheme |
| History/backup store still has K1 | Plan retention and dedicated history readers | Never re-enable K1 logins automatically |

**Never enable the K2 writer while any required auth node cannot verify K2.** Conversely, never let a node still on K1 **write new records with K1** merely because it has not been updated.

### 12.2. Designing Explicit Key Versioning

- Record a **non-secret key ID/version** in the record per approved scheme, never raw key material.
- If a scheme applies pepper **pre-KDF**, adapters must execute the **exact scheme of the old verifier**; never alter operation order and expect verification to succeed.
- When using KMS/HSM for HMAC, evaluate whether key material exports into the process or operations run inside the key management service.
- Secret rotation requires **readiness, key access, migration, recovery, and cutoff** just like format migration.
- Restrict read/verify permissions by key version; do not let arbitrary services fetch every historical key.

**Never assume "pepper in KMS" means the process never sees secrets or sensitive inputs.** That depends on specific APIs and cryptographic designs.

## 13. Security When Old or Compromised Services Try to Downgrade

During distributed rollouts, an old service—**accidentally** or **if compromised**—can create weak verifiers, emit old-schema events, or accept revoked tokens. The defense model cannot rely solely on assuming "the team deployed the right version".

### 13.1. Downgrade Paths to Block

| Path | Example | Countermeasure |
| --- | --- | --- |
| **Writer downgrade** | Old reset worker writes bcrypt after user upgraded to Argon2id | Writer authority enforces target policy + least-privilege write access |
| **Weak reader fallback** | F2 parse fails, tries MD5/SHA-1 | Format allowlist, `ERROR`, and recovery; no guessing |
| **Rehash downgrade** | Low-cost node overwrites high-cost hash | Policy authority and upgrade-only rule |
| **Event downgrade** | Epoch-8 event arrives after epoch 9, rolling back cache | Atomic max / monotonic state + idempotency |
| **Credential rollback** | Restoring DB snapshot from before reset | Reconciliation and fencing; never resurrect old passwords |
| **Key downgrade** | KMS error drops pepper/HMAC | Fail-safe per scheme, no bypass |
| **Auth bypass** | Old node issues session after password MATCH without MFA | Session service enforces minimum assurance/policy |
| **Client-driven version** | Client sends `format=md5` | Ignore/reject request; server is source of truth |

### 13.2. Never Send Passwords/Hashes Over a Service Bus to Solve Versioning

An anti-pattern is publishing a message:

```json
{
  "type": "verify",
  "user": "demo",
  "password": "<actual-secret>",
  "stored_hash": "<database-verifier>",
  "pepper": "<secret-key>"
}
```

This is an **anti-pattern**. Queues/buses can persist messages in retries/DLQs, consumer debug logs, traces, snapshots, and backups; it multiplies places holding secrets and forces all consumers to keep KDF versions synced. Centralize verification in a trusted service, emit verified authentication outcomes, and never broadcast cryptographic material over event streams.

## 14. Python Compatibility Gate Mechanism

The example below **does not implement real Argon2id/bcrypt**, instead gating **when writer format F2 may be activated** once all readers that could reach F2 are compatible. This is configuration/capability validation logic for rollouts; production must pull from a **trusted deployment inventory** accounting for routing, DR, workers, replicas, health, and real image versions.

```python
from dataclasses import dataclass
from enum import Enum


class Readiness(str, Enum):
    READY = "ready"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ReaderDeployment:
    name: str
    reachable_for_auth: bool
    supported_formats: frozenset[str]
    ready: bool


@dataclass(frozen=True)
class WriterPolicy:
    active_format: str
    minimum_policy_generation: int


LEGACY_FORMAT = "bcrypt-2b"
CURRENT_FORMAT = "argon2id-phc-v19"


def can_activate_writer_format(
    readers: tuple[ReaderDeployment, ...],
    candidate_policy: WriterPolicy,
) -> Readiness:
    if not readers or candidate_policy.minimum_policy_generation < 1:
        return Readiness.BLOCKED
    if candidate_policy.active_format != CURRENT_FORMAT:
        return Readiness.BLOCKED

    for reader in readers:
        # Inventory must cover every reader that could receive an F2 verifier,
        # including standby regions, canaries, and reachable rollback instances.
        if reader.reachable_for_auth:
            if not reader.ready:
                return Readiness.BLOCKED
            if candidate_policy.active_format not in reader.supported_formats:
                return Readiness.BLOCKED

    return Readiness.READY


before_rollout = (
    ReaderDeployment("region-a", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
    ReaderDeployment("region-b", True,
                     frozenset({LEGACY_FORMAT}), True),
)
after_rollout = (
    ReaderDeployment("region-a", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
    ReaderDeployment("region-b", True,
                     frozenset({LEGACY_FORMAT, CURRENT_FORMAT}), True),
)
target = WriterPolicy(CURRENT_FORMAT, minimum_policy_generation=2)

assert can_activate_writer_format(before_rollout, target) == Readiness.BLOCKED
assert can_activate_writer_format(after_rollout, target) == Readiness.READY
```

**Four mandatory caveats to remember:**

1. This is an **illustrative gate**, not a source of truth for other services. An **incomplete node inventory** can falsely return `READY`; full discovery coverage must be proven.
2. It checks **format support**, not correct library verification, cost bounds, KMS pepper, Unicode handling, or protocol versions.
3. If history-only readers or alternative write paths exist, check them separately; one `frozenset` capability is not enough for the entire topology.
4. `minimum_policy_generation` must be **enforced at the writer authority** and persisted/audited properly. An integer field alone does not stop an old Pod.

### 14.1. Ensuring Writers Cannot Write Below Policy Authority

API-level pseudocode:

```text
PSEUDOCODE — request from an authenticated service identity:

write_credential(command):
    authorize_service_identity(command.caller)
    active_policy = policy_authority.current()
    if command.format != active_policy.writer_format:
        reject("unsupported_writer_format")
    if command.policy_generation < active_policy.minimum_generation:
        reject("retired_policy_generation")

    bound_metadata = validate_format_and_kdf_parameters(command.verifier)
    if not bound_metadata.matches(active_policy):
        reject("verifier_policy_mismatch")

    db.transaction:
        enforce_expected_verifier_revision_or_fencing()
        write_verifier_and_revision()
        if command.kind in [PASSWORD_CHANGE, PASSWORD_RESET]:
            increment_credential_epoch()
            insert_outbox_event()
        commit()
```

These checks must execute **in a trusted service**, not just on the frontend or inside client-side API callers. If a worker holds direct DB write permissions, API-level policies can be bypassed; restricting write privileges and auditing DB paths are part of the design.

## 15. Deployment, Dependencies, and Schema Versions

### 15.1. Differing Argon2id/bcrypt Library Versions Across Nodes

Node A may run a library that parses PHCs and handles long inputs differently from node B; PBKDF2 backends may differ in limit behavior; newer Python bcrypt versions may reject inputs over 72 bytes while older versions behaved differently. Such differences can cause the same password/hash to yield **different results**.

To control this:

- Pin approved dependency versions and OS crypto backends; test a matrix by **library/runtime**, not only service name.
- Run verifier test vectors using synthetic valid/invalid passwords, Unicode, whitespace, long inputs, and legacy formats/versions.
- Test bcrypt 72-byte behavior and legacy pre-hashing **against data produced by old versions**.
- Update parsers/cost bounds across nodes before enabling new formats.
- When a parser sees an unknown encoded format, return a **safe internal error**, never falling back to SHA-1/MD5 or "wrong password".

### 15.2. Expand–Contract Schema Migrations

When changing schema:

1. **Expand:** add `verifier_format`, `verifier_revision`, `credential_epoch`, and `policy_version` columns with clear defaults/backfills; older services keep running under supported contracts.
2. **Backfill:** populate metadata from **trusted records**, with idempotency and anomaly checks; never guess algorithms from digest length alone.
3. **Switch:** new services write the new schema/policy; confirm all readers can parse it.
4. **Contract:** only after no old binaries remain and data is aligned, drop obsolete columns/fields.

Never execute `DROP COLUMN old_password_hash` before verifying all readers, writers, and DR instances use the new structure and recovery is ready. Conversely, keeping two independent hash columns as dual sources of truth long-term breeds **split-brain credentials**; maintain one authoritative current verifier field, using old columns solely during controlled migration.

### 15.3. Rolling Deployment Nuances

A Kubernetes cluster updates Pods one by one. At the same instant:

- Old Pods are draining in-flight requests;
- New Pods are ready with cold caches;
- Another region has not yet updated;
- Background/cron/DR jobs still run old binaries;
- Load balancers may still route to terminating Pods.

This is why **readiness gates, draining, deployment inventory, canaries, and post-deploy observability** are necessary; a green CI build is never proof that the entire system transitioned versions.

## 16. Version Differences Can Cause Account Enumeration and DoS

### 16.1. Account Enumeration From Format Errors

If HTTP returns "Legacy account uses bcrypt, please change password" for an existing identifier, versus "Account does not exist" for an unknown one, attackers can classify accounts and discover security posture.

Principles:

- Return neutral public messages for **bad identifier, wrong password, and legacy recovery needed** before ownership is proven.
- Never expose `stored_format`, `policy_generation`, or `pepper_key_id` in client responses.
- During recovery, provide specific instructions only after verifying the user via a trusted channel.
- Check for differences in **timing, HTTP status, and MFA/challenge rendering**, not just text.

Do not promise identical absolute latency across all flows; the goal is preventing **easily exploitable differences** under the evaluated threat model.

### 16.2. DoS From Multiple Policies and Differing Costs

One login may run Argon2id with a large memory cost. If hundreds of requests arrive across nodes, **picking the exact stored cost** is necessary yet can exhaust RAM unless concurrent KDF executions are bounded.

Controls:

- Validate **password/verifier lengths** and **KDF parameters** before invoking libraries;
- Rate-limit by source, account/flow, and risk signals, not IP alone;
- Enforce **memory-budgeted** semaphores/queues and backpressure on every node, paired with shared quotas as needed;
- Throttle **rehash-on-login**, since one request can pay **verify + new hash**;
- Monitor p95/p99, peak RAM, KDF queues, concurrency, and timeout errors by policy/version;
- Never lower work factors to mitigate active brute-force/DoS; use proper load protections.

When a node lacks support for the active format/pepper, **never forward plaintext passwords across multiple services to try algorithms sequentially**. Handle it as a compatibility/dependency error while protecting the authentication flow.

## 17. Canaries, Feature Flags, and Rollbacks

### 17.1. Feature Flags Must Only Switch Already-Prepared Behavior

A flag can enable the **new writer policy** once reader capability is deployed. Yet flipping `write_argon2id=true` in one region while another still has bcrypt-only readers produces unreadable records.

Flags must therefore be:

1. **Controlled solely by server/operational authority**, never by clients.
2. Tied to **policy generation and readiness preconditions**.
3. Audited with who changed them, when, which region, duration, and reason.
4. Unable to automatically downgrade from Argon2id to bcrypt/SHA-1 when a new API errors.
5. Checked against failover/DR before canarying new-format writes; an F2-written account could fail over to an old reader.

### 17.2. Code Rollback Differs From Credential Rollback

| Rollback Target | Safe to Perform? | Primary Risk |
| --- | --- | --- |
| **UI form changes** | Yes, if server-side policy unchanged | UX/recovery bugs |
| **Auth binary** | Only if old binary still reads **all existing formats** | Reader unaware of F2 breaks logins |
| **Writer policy** | Only per security procedure, no arbitrary downgrade | Writes weak new verifiers |
| **Database snapshot** | Requires credential/epoch/token reconciliation | **Reset passwords may come back to life** |
| **Pepper key** | Only per key rotation/recovery plan | Accounts fail verification or pepper bypassed |
| **Event consumer** | Requires schema compatibility and monotonic epochs | Cache/session rolled back by stale events |

**Protective rule:** once an account holds an F2 verifier, reverting to an F1-only binary **is not a compatible rollback**. And once password P1 changes to P2, restoring a snapshot holding P1 **is not merely a UX glitch**—it can restore a revoked credential.

### 17.3. When a Canary Fails

Example: 1% of accounts were rehashed to F2 before a bug is spotted in the new service release. The safe action is **not** deleting F2 and telling other nodes to use F1. Instead:

- Pause **further F2 writes** if needed, while keeping **F2-capable readers** for records already created;
- Patch/hotfix a reader/writer build that preserves anti-downgrade rules;
- Inspect F2-written accounts without losing current passwords;
- Use verified recovery where genuinely required, rather than restoring old verifiers;
- Monitor un-updated regions, canaries, and DR before reopening traffic.

## 18. Observability: Measuring Version Drift Without Leaking Secrets

A rollout must observe **capabilities, stored formats, and authentication decisions**.

### 18.1. Suggested Metrics and Events

| Metric / Event | Meaning | Must Never Contain |
| --- | --- | --- |
| `auth_reader_supported_format` | Capability by release/region | Password, raw verifier |
| `credential_writer_policy_generation` | Active generation per writer | Pepper material, account ID |
| `credential_hash_created_total` | Successful hash writes by format/policy | Full hash and salt |
| `credential_verifier_format_count` | Inventory of current verifiers by format | Email/password as labels |
| `auth_verify_outcome_total` | MATCH/MISMATCH/ERROR, bounded algorithm family | Candidate password |
| `auth_rehash_cas_conflict_total` | Races between rehash and credential change | Raw tokens / PHC strings |
| `auth_credential_epoch_lag` | Propagation delay of epoch/events to caches | Bearer tokens |
| `auth_legacy_after_cutoff_total` | Legacy login attempts post-cutoff | Real identifiers in metric labels |
| `auth_kdf_memory_pressure` | KDF CPU/RAM/queues by policy generation | Request body |
| `deployment_auth_version_coverage` | Reachable images/versions | Environment secrets |

### 18.2. Periodic Inventory Matters More Than a Log Window

Seeing zero bcrypt logins over 30 days can still leave **current bcrypt verifiers** on dormant accounts. Aggregate format counts and password-login status directly from the credential DB alongside deployment-region inventory. Additionally, a migrated account can still retain bcrypt in **password history or backups**: that is a **storage surface**, distinct from active login exposure.

Never log full verifiers or pepper keys into analytics just to determine formats. Where parsers or stored fields provide metadata, record only **format/version categories and counts**.

### 18.3. Essential Alerts

- A writer creating a retired format.
- An active reader lacking target format support after the new writer is enabled.
- Two regions reporting different target policy generations outside a rollout window.
- Spikes in `unsupported_format`, `pepper_key_unavailable`, or `invalid_cost`.
- Unusual CAS conflicts or rehash ping-pong.
- Elevated rejected logins following rollback/failover, correlated by region.
- Epoch events rolling backward, un-deduplicated duplicates, or session revocation lag exceeding policy.
- Replicas/DR restoring credential epoch data older than safe thresholds.

An alert is not proof of an attack; it is a signal for triage. Never expose passwords or verifiers for "richer diagnostic detail".

## 19. Multi-Version Service Integration Testing

### 19.1. Minimum Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| S0 bcrypt-only reader encounters F2 | **F2 writer must not be enabled** while S0 remains reachable |
| S1 F1/F2 reader with F1-only writer | Safe to deploy during EXPAND phase |
| All readers S1/S2 ready, F2-only writer | F1 still logs in during transition; F2 readable on every node |
| An import job still creates F1 | Writer policy / DB authority rejects and alerts |
| F1 password MATCH and rehash to F2 | Writes F2 with fresh salt, CAS succeeds, session still obeys MFA/policy |
| F2 rehash hits CAS conflict with reset | No overwrite; `credential_epoch` rechecked |
| F2 rehash changes cost only | Increments `verifier_revision`, does not needlessly revoke sessions |
| Password reset P1→P2 | Increments `credential_epoch`, session policy rejects/handles old epochs |
| Consumer receives epoch-8 event after epoch 9 | Does not roll back cache/session state |
| Duplicate event delivery | Idempotent, no erroneous side effects |
| Region B uses stale verifier cache after reset | Does not issue sessions violating revocation policy |
| JDWP/inspector/debug logs on old nodes | Zero leaks of plaintext, verifiers, pepper, or tokens |
| Pepper K1 unavailable | Safe `ERROR`, never drops pepper |
| Legacy bcrypt input > 72 bytes | Verification matches historical version behavior, no arbitrary truncation |
| PHC format with abnormal `m/t/p` | Does not run KDF past resource bounds |
| Rollback to F1-only auth image | Blocked if DB already contains F2 |
| Restore DB snapshot from old epoch | Never makes revoked passwords valid again |
| Disable F1 reader while dormant accounts exist | Safe reset/recovery flow and anti-enumeration responses |
| Password history holds F1 post-cutoff | Does not silently bypass reuse checks; separate retention/adapter |

### 19.2. Time-Ordered Integration Test

```text
T0: Deploy reader R1 understanding F1 + F2; writer still writes F1.
T1: All readers/DR on R1; verify capabilities and sample F2.
T2: Enable F2-only writer policy on all write paths.
T3: User logs in with F1 in region A; begins rehash.
T4: User resets to P2 in region B; epoch increments.
T5: Stale rehash tries to commit => CAS conflict; P1 cannot resurrect.
T6: New epoch event arrives late or duplicated at session/cache.
T7: Session authority still enforces revocation; cache never rolls back.
T8: Roll back one region: binary must still read F2.
T9: Readiness met; cut off F1 login, enable recovery.
T10: Remove F1 login adapter; manage history/backups per retention.
```

Run this suite in a **test environment with synthetic passwords/identities**, never real users. Actively inject **latency, duplicate events, replica lag, failovers, rolling deploys, and worker retries** to surface distributed bugs.

### 19.3. Testing Session Consistency

- Login verified the password at epoch `e`, then epoch incremented before session issuance: how does the session service behave?
- An access token issued before reset has not expired: does policy allow it until TTL or require introspection/deny lists?
- If a `credential.changed` event is lost or delayed, does a reconciliation mechanism catch it?
- User has MFA/passkeys/SSO: does a password epoch change revoke all credentials or only password-derived sessions?
- How do you avoid **issuing a new session from a stale verifier** after a reset when failing over to another region?

A client-supplied `session_valid=true` flag is never an answer. Design the **authority source**, check timing, and acceptable revocation latency per threat model.

## 20. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Update one Auth Pod, immediately turn on Argon2id writer | Other Pods fail to verify | Expand readers across all regions before writer |
| Inspecting only binary versions | DB still contains legacy verifiers | Inventory current/history and rollout state |
| Conflating API version with KDF version | Assuming `/v2` clients always have Argon2id | Separate API contract from stored verifier metadata |
| Writers pick costs from local config | Argon2id ping-pong / downgrade | One-way policy authority |
| Calling `check_needs_rehash` unaware of policy generation | Rehashes down to stale node's cost | Gate against active target policy |
| Single `version` for both CAS and session revocation | Rehashes unnecessarily revoke sessions | Separate revision from epoch |
| Rehashing without CAS | Old password resurrects after reset | Transaction/version + revalidation |
| Local CAS on two eventual regions | Two writes both "succeed" | Authority with ordering/fencing |
| Caching verifiers without invalidation | Old password remains verifiable | Epoch/freshness/strong read per policy |
| Treating event-bus publish as instant session revocation | Unmeasured stale window | Introspection/reconciliation, state guarantees |
| Consumer processes old event and rolls back epoch | Restores revoked access | Atomic max + idempotency |
| Blindly restoring DB snapshots | Restores revoked credentials/reset tokens | DR reconciliation and fencing |
| New pepper key missing on some readers | Logins fail by region | Key readiness and key-version planning |
| KMS error drops pepper | Scheme downgrade | Fail-safe, error monitoring/recovery |
| Client chooses `algorithm=md5` | Opens weak path | Server-driven allowlist |
| Sending passwords/hashes over message bus | Secrets leak into retries/DLQ | Centralize verification, secret-free events |
| Issuing full session right on password MATCH | Skips MFA / account policies | Complete auth flow and session commit |
| Turning off legacy adapter while history still uses it | Silent reuse bypass | History-only policy or retention |
| Treating "30 days without F1" as proof to shut down | Dormant/DR accounts unmigrated | DB aggregates + rollout inventory |
| Logging full PHCs to compare versions | Creates a verifier dump for offline cracking | Log format family/policy/outcome |

## 21. Case Study Exercises With Solutions

### Case 1 — Un-Updated Readers

**Prompt:** There are 10 Pods. Four S2 Pods read bcrypt and Argon2id; six S0 Pods read only bcrypt. Product wants to enable the Argon2id writer today. Is that allowed?

**Solution:** Not yet. Once F2 is written, subsequent requests can hit S0 Pods that do not understand F2. Update **every reachable reader** (including failover/DR), verify parser and cost bounds compatibility, and only then enable the F2 writer under shared policy.

### Case 2 — API Version and Verifiers

**Prompt:** A client calls `POST /auth/v2/login`, yet the DB holds bcrypt for a user who rarely logs in. Must API version 2 reject them immediately?

**Solution:** Not necessarily. **API version** describes the protocol; accepting a bcrypt verifier depends on **server migration policy**. During transition, readers can verify bcrypt and rehash. After cutoff, reject legacy verification and route to safe recovery.

### Case 3 — Rehash and `credential_epoch`

**Prompt:** A user logs in with a valid bcrypt password. The service converts it to Argon2id for the same password; must `credential_epoch` increment to terminate all sessions?

**Solution:** Usually **no**, if only encoding or KDF cost changed. Increment `verifier_revision` for CAS protection; reserve `credential_epoch` for revocation-significant events like password changes/resets. Document the rule clearly for your architecture.

### Case 4 — Race During Reset

**Prompt:** A verifies an old password and prepares a rehash. B succeeds in resetting to a new password; A commits the old password's hash afterward. What went wrong?

**Solution:** Missing CAS/fencing. A must update conditioned on its snapshot `verifier_revision` (and epoch as needed). Once B increments the version, A must not overwrite. Before issuing a session, recheck current credential state per policy.

### Case 5 — Out-of-Order Events

**Prompt:** The session cache holds epoch 9, then a late epoch-8 event arrives. The consumer writes 8 back and accepts old sessions. Fix?

**Solution:** Use a **monotonic update** such as an atomic max on authority-issued epochs, idempotency by `event_id`, and authenticated event sources. Never let an older event roll back newer state.

### Case 6 — Using a Replica for Verification

**Prompt:** A user resets P1→P2 on the primary. Region B reads a replica still holding P1, verifies P1 successfully, and issues a session. Core issue?

**Solution:** **Stale credential read** at authentication decision time. Guarantee freshness/authority or validate epoch/current credentials with sufficient consistency before issuing a session; bare eventual replicas do not guarantee immediate revocation.

### Case 7 — Rehash Ping-Pong

**Prompt:** Node A has a high Argon2id cost, B has a low cost. Both invoke `check_needs_rehash` against local config and write a new hash on every login. What can happen?

**Solution:** Hashes bounce back and forth, even **downgrading** on B. Use a single **policy authority** and upgrade-only rules; writers must never write retired formats/costs, as library helpers do not know cluster-wide policy.

### Case 8 — Long Legacy Bcrypt Inputs

**Prompt:** A newer bcrypt runtime rejects inputs over 72 bytes, whereas the old version accepted/truncated them. Why is "both use bcrypt" not enough for compatibility?

**Solution:** Libraries, versions, and **legacy encoding behavior** can diverge. Test vectors against old-runtime outputs, plan migration/recovery accordingly, and never silently truncate user input without verifying the contract.

### Case 9 — Pepper Key K2

**Prompt:** The reset service created verifiers under scheme K2, yet region B lacks permission to use K2. What must be done?

**Solution:** Before enabling a K2 writer, prove **every reachable reader** can verify scheme K2 per policy, KMS, and key permissions. On failure, use safe errors/recovery—never drop pepper or fall back to K1.

### Case 10 — Binary Rollback

**Prompt:** After 2% of users have F2, the team wants to roll back to S0 (F1-only) due to a UI bug. Is this safe?

**Solution:** Not if S0 could encounter F2. Roll back the **UI** or an auth build that still includes an F2 reader; halt further F2 writes if needed, but never delete or overwrite existing F2 records. Provide authorized recovery if necessary.

### Case 11 — Client Feature Flag

**Prompt:** The frontend passes `legacy_mode=true` so the server falls back to bcrypt or SHA-1 when login fails. Risk?

**Solution:** Clients get to pick weaker verification paths, creating **downgrade/oracle risks**. Format and scheme must come solely from **server-side stored verifiers** and policy allowlists; handle errors safely without cycling through arbitrary algorithms.

### Case 12 — Valid Login, Broken MFA

**Prompt:** A newer auth service verifies an Argon2id MATCH, and an older session service issues a token without enforcing MFA. Is this a KDF bug or a contract bug?

**Solution:** An **inter-service auth contract bug**: password MATCH is only one factor; the session service needs trusted assurance context and policy, never inferring full login completion from password verification alone.

### Case 13 — Pre-Cutoff Inventory

**Prompt:** A dashboard shows 0 successful bcrypt logins over 60 days. Can we shut down the old verifier immediately?

**Solution:** Not proven yet. Inventory **current legacy records**, dormant accounts, history, old DR/workers, recovery readiness, and post-cutoff checks. Zero traffic does not prove zero data.

### Case 14 — Writing Hashes via a Queue

**Prompt:** A team proposes sending new passwords and pepper into Kafka so workers compute Argon2id asynchronously, avoiding version skew. State the risks.

**Solution:** Queues, retries, DLQs, and telemetry can retain **plaintext secrets** for long periods, widening access exposure. Keep hashing/verification inside trusted boundaries while passwords are live in request context; use **secret-free** events to sync post-commit state.

### Case 15 — Backup Restore and Credential Version

**Prompt:** Yesterday's snapshot had epoch 11 and password P1; today the user reset to P2/epoch 12. DR restores the snapshot and issues sessions for P1. What failed?

**Solution:** **Credential state was rolled back**, not just a format mismatch. DR reconciliation/fencing is needed to ensure epochs and revocations never regress, potentially requiring valid recovery/reset before re-enabling login.

### Case 16 — Capability Gate Misses Standby Region

**Prompt:** The compatibility gate checked all Pods taking traffic in the primary region, forgot the failover DR cluster, and reported READY. Is that trustworthy?

**Solution:** No. Reader coverage must span every **reader that might see F2 records**, including DR, batch jobs, rollback images, and special routes. Incomplete inventory makes gates falsely report READY; add full discovery and failover testing.

## 22. Implementation Checklist and Completion Criteria

- [ ] Distinguished **service versions**, API/event schemas, verifier formats, KDF parameters, policy generations, pepper/key versions, and credential states.
- [ ] Verifier formats store sufficient algorithm/version/salt/cost to verify against the record as created.
- [ ] **Reader allowlist** and **single-writer policy** enforced at an authority, independent of client flags.
- [ ] Reader support for the target format deployed/tested on **every node that could receive credentials**, including multi-region, DR, and rollback images.
- [ ] Target writer enabled only after an **evidence-backed compatibility gate**, not based on a single region or release number.
- [ ] No new legacy verifiers created by registration, reset/change, admin, import, workers, or batch jobs.
- [ ] During transition, legacy verification enforces cost bounds, rate limits, policy deadlines, and rehash on MATCH.
- [ ] Rehashes use **fresh salts, new policy, and CAS/version**, never hashing old hashes or resurrecting reset passwords.
- [ ] Defined **`verifier_revision`** distinct from **`credential_epoch`**, with tests covering rehash vs. password change/reset.
- [ ] Session/MFA/step-up completes only after auth context and credential state are verified per policy.
- [ ] Authority/ordering/fencing in place for multi-region writes; local CAS on eventual replicas is not treated as global.
- [ ] Verifier/`credential_epoch` caches define freshness/invalidation/reconciliation, never bypassing revocation with stale data.
- [ ] Events include `schema_version`, `event_id`, and `credential_epoch`, handling duplicates/reordering via monotonic updates.
- [ ] Pepper/KMS key versions have capability/readiness checks and independent rotation; dependencies outages never bypass secrets.
- [ ] Matrix tests cover KDF library versions, Unicode, bcrypt 72-byte behavior, PHC parsing, and PBKDF2/scrypt metadata.
- [ ] APIs/clients cannot pick algorithms, skip MFA, force legacy paths, or discover an account's hash format.
- [ ] Input/verifier/cost bounds and KDF concurrency protect CPU/RAM across distributed workloads.
- [ ] Metrics and audits capture format/policy/outcome/latency without plaintext, encoded verifiers, tokens, or pepper.
- [ ] Rollout uses **expand → migrate → contract**, canaries, go/no-go gates, recovery, and **non-downgrading** rollbacks.
- [ ] Dormant legacy accounts have safe reset/recovery channels; history/backups have dedicated retention and plans.
- [ ] Matrix tests cover S0/S1/S2/S3, rolling deploys, failovers, replica lag, delayed/duplicate events, CAS conflicts, and DR restores.
- [ ] Post-cutoff regression tests prevent legacy login writers/readers from returning via old releases or misconfiguration.

**Completion criteria:** You can design a **cross-service versioning** strategy for distributed password hashing: readers support new formats before writers issue them, a single authority enforces write policy, rehashes are CAS-protected, `credential_epoch` cannot regress via caches/events/restores, pepper and API versions are never conflated with KDF formats, and multi-region rollouts/rollbacks **never weaken security, never restore revoked passwords, and never leak secrets**.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salts, costs, pepper, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication, error handling, and session protection.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycles, tokens, and access controls.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): safe resets and avoiding token reuse.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): keys/pepper and secret lifecycles.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifiers, access protection, and lifecycles.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `verify`, `hash`, `check_needs_rehash`, and policy differences.
- [Martin Fowler — Expand and Contract](https://martinfowler.com/bliki/ParallelChange.html): phased contract evolution applied as an engineering pattern.
