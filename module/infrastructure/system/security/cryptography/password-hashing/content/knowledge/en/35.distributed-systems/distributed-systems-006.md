# Failover in Distributed Password Hashing Systems: Restoring Service Without Downgrading Authentication

> **Chapter:** Distributed Systems
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords safely against offline guessing risks; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; applying salts, tuning cost, upgrading hashes, and protecting the login flow.
>
> **Objective:** Understand **failover** across multi-node/multi-region authentication services, identify risks of losing password hash updates, reset tokens, and session revocations during leader transitions, and design consistency, KDF resource limits, KMS/pepper and Redis dependencies, fault tests, and safe recovery runbooks.

## 1. What Is Failover in an Authentication Service?

**Failover** is the mechanism of shifting work from a failed or untrusted component to a standby component. In an authentication application, that component can be an auth API instance, primary database, Redis primary, KMS/secret manager, session store, or an entire region.

Example: three API instances verify passwords using Argon2id, read password hashes from a PostgreSQL primary, and use Redis for rate limiting. When the primary DB dies, the system must promote a new leader. **Successfully redirecting connections** satisfies only availability; it does not prove the new leader has received the latest password changes and token revocations.

### Term Distinctions

| Term | Meaning in Authentication |
| --- | --- |
| **High availability (HA)** | The service keeps responding across selected component failure scenarios. |
| **Failover** | Switching to standby components and restoring safe processing. |
| **Replication** | Copying data to replicas; may be synchronous or asynchronous. |
| **RTO** | Target recovery time objective after an incident. |
| **RPO** | Amount or time window of updates acceptable to lose under recovery goals. |
| **Retry** | Re-sending an operation after error/timeout; does not automatically ensure idempotency. |
| **Split brain** | Two components both believe they hold leader/write authority, causing divergent state. |
| **Fail closed** | Refuse to grant access when mandatory conditions cannot be verified. |
| **Fail open** | Allow proceeding when a control breaks; can be dangerous in authentication. |

**Never turn failover into a cryptographic fallback:** if the Argon2id library, database, or pepper KMS stops working, never fall back to `SHA-256(password)`, drop pepper, accept unverified OTPs, or mint sessions merely so the system returns HTTP 200.

Good failover answers three questions simultaneously: **Is the latest data still intact? Can the standby read and verify under the exact policy? Does it have sufficient CPU/RAM for the shifted load?**

## 2. Security Invariants That Must Never Be Lost During Node Transitions

Before designing failover, state testable **invariants** explicitly.

1. **Changed passwords must never come back to life:** invalidated old password hashes must not issue new sessions merely because a replica lagged.
2. **Single-use reset/recovery tokens:** consumed or revoked tokens must not be accepted again after leader promotion.
3. **No sessions issued from stale credentials:** KDF verification results are valid only against revisions and account states still current at login decision time.
4. **Preserve exact algorithms/hash metadata:** verify with the record's scheme, salt, cost, input profile, and pepper version; never lower cost.
5. **MFA and authorization remain mandatory:** failover must never skip step-up or issue over-privileged sessions.
6. **No two unauthorized concurrent writers:** leader election, fencing, and routing must prevent split-brain.
7. **Never claim commit when uncertain:** HTTP timeouts do not prove transaction rollback; audit/outbox entries must reflect real commits.
8. **KDFs always stay within resource budgets:** concurrent Argon2id/scrypt runs must not exceed surviving machine capacity.
9. **No secret leaks:** raw passwords, reset tokens, pepper, and session secrets must never enter metrics, logs, or recovery queues.
10. **No incompatible code rollbacks:** if a standby cannot read committed new hashes, it is not ready to serve logins.

### Ranking Data Types by Consistency Sensitivity

| State | Consequence If Lost or Stale-Read | Expectation |
| --- | --- | --- |
| Password hash + revision | Re-accepts changed/reset password. | Authoritative source, proper durability, and fresh reads. |
| Reset token consumed/revoked | One-time token replayed. | Same transaction as credential update or equivalent invariant. |
| Session epoch / revoked refresh tokens | Revoked sessions regain access. | Consistent and enforced revocation. |
| MFA challenge / last-used TOTP | Re-accepts OTP or grants false assurance. | Deny if state cannot be verified. |
| IP/account rate limits | Attackers gain extra password-guessing quota. | Shared state and bounded fallback. |
| KDF worker/queue | Burst exhausts RAM/CPU. | Concurrency caps, bounded queues, and timeouts. |
| Notification outbox | Duplicate or delayed notices. | Idempotent events; no raw credentials. |

For notifications, duplicate delivery can be acceptable if deduplicated. For credentials and one-time tokens, **losing single-use state** can open account-takeover paths.

## 3. Reference Architecture and Failover Points

~~~mermaid
flowchart TD
    U["User over TLS"] --> E["Global LB / WAF / gateway"]
    E --> A["Auth API instance A"]
    E --> B["Auth API instance B"]
    A --> D["Credential DB leader"]
    B --> D
    D -. replicate .-> R["DB standby / candidate leader"]
    A --> L["Redis rate limiter"]
    B --> L
    A --> K["KMS / secret manager"]
    B --> K
    A --> S["Session / revocation state"]
    B --> S
    A --> Q["KDF local budget"]
    B --> Q
    D --> O["Transactional outbox"]
    O --> W["Audit / notification worker"]
~~~

This diagram is a **component model**, not a requirement that every product run the exact same number of services. One system may keep sessions, tokens, and outbox in the same database; another may span multiple geographic regions or managed services.

### Separate Sources of Truth From Caches

- **Credential DB** governs active password hashes, schemes, revisions, and account status.
- **Reset-token DB** needs consumed/revoked/expiry durability matching policy. Never store `consumed=true` solely in an asynchronous Redis cache and assume tokens cannot replay.
- **Session/revocation stores** require consistency matching policy; self-contained JWTs need epoch/revocation checks if invalidation before expiry is required.
- **Redis limiters** can lose counters during failover; guard this with degraded policy limits rather than dropping all limits.
- **KMS/secret managers** hold secrets/pepper versions. Database hashes and salts cannot replace unavailable secret keys.
- **API/KDF workers** are compute; verification results should grant access only while authoritative state remains valid.

Tailor RTO/RPO separately per state type. **An RPO acceptable for telemetry may be unacceptable for password resets and revocations.**

## 4. Database Failover: Risk of Resurrecting Old Passwords

A classic scenario:

~~~text
10:00:00  Leader A has credential_revision = 17, hash H_old.
10:00:01  User resets password; A COMMITs H_new, revision = 18.
10:00:02  A fails before replica B receives the commit.
10:00:03  B is promoted despite still holding revision = 17.
10:00:04  Login request with old password hits B.
10:00:05  B verifies H_old and may issue a session violating policy.
~~~

**Argon2id is not at fault here.** The failure lies in failover mechanics, data durability guarantees, and verifying against **stale** state.

### Replication Modes Have Different Trade-Offs

| Replication Mode | Characteristics | What to Verify |
| --- | --- | --- |
| **Asynchronous** | Primary can ack commit before replicas receive logs. | Replicas may lose latest updates; RPO may exceed 0. |
| **Synchronous with standby** | Commit waits for configured level of acknowledgment. | Does it wait for receipt, durable flush, or apply? Which standbys can promote? |
| **Consensus/quorum-backed** | Uses quorum leader/replication protocols. | Commit/linearizability semantics, fencing, and quorum-loss behavior. |
| **Cross-region DR** | Recovery from full region loss. | Replication lag/RPO usually differ from intra-region HA and need dedicated runbooks. |

**Never assume "synchronous" means RPO = 0 in every scenario.** Understand commit acknowledgments, log durability, promotion ordering, split-brain handling, and backup restores on your exact platform.

**If a standby region lacks confirmed credential updates**, do not quietly open full logins against stale state. Options include checking surviving logs, verifying replication positions, recovering from trusted sources, temporarily restricting logins/resets, and applying approved recovery/step-up procedures. The requirement is keeping users from using old passwords after confirmed changes.

### Leader Election and Fencing

A primary may be **network-partitioned rather than dead**. If both old and new nodes accept writes, two divergent `password_revision` and reset-token histories emerge.

Requirements:

1. Database-level **leader terms/epochs, fencing tokens, or equivalent mechanisms**.
2. Block **write** connections to deposed leaders; update routing and connection pools reliably.
3. Never promote based solely on ping or HTTP health checks.
4. Ensure candidates meet log-position/durability targets before accepting credential writes.
5. When the old node returns, rejoin/resync per procedure; never let it resume primary writes automatically.
6. Drill network partitions where two nodes both believe they are writers, verifying only one side can commit.

DNS, load balancers, and health checks **do not replace fencing**.

## 5. Read Replica Lag and Logins From Stale State

Even when the primary stays up, a **login reading a read replica** can hit replica lag.

For example, a password just changed from **`P_old`** to **`P_new`** on the leader. A lagging replica still holds `H_old`. If the API verifies `P_old` against the replica and issues a session, it granted access using an invalidated credential.

### Mitigations

- Prefer **authoritative/leader reads** on paths deciding password-based session issuance, especially alongside resets/changes/revocations.
- If replicas are required for load, build **causal reads, read-your-writes, or freshness verification** via log positions / credential revisions, not just 1–5 second TTLs.
- **Never use stale credential caches** as truth to issue sessions when resets/locks can occur on other nodes.
- KDF verification outside transactions takes time; before issuing a session, confirm **revision, session epoch, and account state remain valid**.
- With external session stores, reading state once and issuing an unbound token still leaves a race; establish a **linearization point or epoch enforced at authorization**.

### A Two-Request Timeline

~~~text
Request A: loads hash/revision 5 -> begins Argon2id verification
Request B: resets password, COMMITs revision 6, session_epoch 9
Request A: old password matches revision 5
Request A: prepares to create session

If new revision is ignored:
    session may be issued from a revoked credential.
If authoritative state is checked:
    revision 5 != 6 -> refuse session based on stale snapshot.
~~~

**A bare re-read does not guarantee an absolute invariant** if state can change right afterward. Session issuance and revocation require a suitable protocol—creating sessions inside a consistent-store transaction, or binding tokens to **epochs/revisions** enforced on protected requests.

## 6. Password Change/Reset Must Have Clear Transaction Boundaries

A safe password reset typically touches multiple pieces of state:

1. New password hashed with **Argon2id using a fresh salt and current cost**.
2. Credential record advances **`password_revision`**.
3. Reset token marked **consumed**, with other tokens/grants revoked per policy.
4. **Session epoch** incremented or session-revocation intent recorded.
5. Audit/outbox records security event without raw tokens or passwords.
6. Transaction commits **atomically**, or follows a distributed protocol proving equivalent invariants.

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant KDF
    participant DB as Credential leader
    participant Worker as Outbox worker

    Client->>API: Reset token + new password over TLS
    API->>API: Rate limit, validate input, token digest lookup
    API->>KDF: Hash new password with Argon2id and fresh salt
    KDF-->>API: PHC encoded hash
    API->>DB: BEGIN + lock user then reset token
    API->>DB: Verify expiry/consumed/current revision
    API->>DB: Update hash/revision/epoch + consume token
    API->>DB: Revoke other tokens + insert audit/outbox
    alt COMMIT succeeds
        DB-->>API: commit OK
        API-->>Client: Reset complete
        DB-->>Worker: Outbox event
        Worker->>Worker: Notify, deduplicate event ID
    else Conflict/rollback/uncertain commit
        DB-->>API: Failure/uncertain
        API->>DB: Query status by operation ID when possible
        API-->>Client: Safe error/status, never falsely report success
    end
~~~

**Compute hashes outside lock-holding transactions** because Argon2id/scrypt consume significant CPU and RAM. However, **re-verify full reset authorization, expiry, and revision inside the transaction** before committing.

### Illustrative PostgreSQL SQL

Assume tables:

- **`users(id, password_hash, credential_revision, session_epoch)`**.
- **`password_reset_tokens(id, user_id, token_digest, issued_revision, expires_at, consumed_at, revoked_at)`**.
- **`security_outbox(id, user_id, event_type, operation_id, created_at)`**.

~~~sql
BEGIN;

-- Consistent locking order reduces deadlocks across flows.
SELECT id, credential_revision, session_epoch
FROM users
WHERE id = :user_id
FOR UPDATE;

SELECT id, token_digest, issued_revision, expires_at, consumed_at, revoked_at
FROM password_reset_tokens
WHERE id = :token_id AND user_id = :user_id
FOR UPDATE;

-- Trusted code MUST verify:
-- token candidate matches digest; not expired/consumed/revoked;
-- issued_revision matches revision; account state and policy valid.

UPDATE users
SET password_hash = :new_phc,
    credential_revision = credential_revision + 1,
    session_epoch = session_epoch + 1
WHERE id = :user_id
  AND credential_revision = :expected_revision;

-- Must check affected_rows = 1, else ROLLBACK.

UPDATE password_reset_tokens
SET consumed_at = now()
WHERE id = :token_id AND user_id = :user_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > now();

-- Must check affected_rows = 1, else ROLLBACK.
-- May revoke other reset tokens in the same transaction.

INSERT INTO security_outbox (
    id, user_id, event_type, operation_id, created_at
) VALUES (
    :event_id, :user_id, 'password_reset_completed',
    :operation_id, now()
);

COMMIT;
~~~

This is **illustrative SQL, not a copy-paste stored procedure**. Coordinating code must verify the token digest and affected row counts prior to `COMMIT`; any failed condition must roll back completely. Never log raw passwords, tokens, pepper, or encoded hashes into the outbox.

**If failover loses an acknowledged transaction**, atomic SQL alone cannot fix it. Credential store RPO/durability and promotion rules are the decisive controls.

## 7. Ambiguous Commits: Timeout Does Not Prove Rollback

During a failover, the application can lose connectivity **after the DB commits yet before receiving the response**. A password change/reset command may be:

- Uncommitted and rolled back.
- Committed with a lost response.
- Acknowledged by the primary yet not persisted on the failover target.
- Confirmed to the client without complete backend event delivery.

**Never blindly retry a credential mutation merely because of an HTTP timeout.** Retrying can overwrite a newer password, issue duplicate tokens, or advance revisions unexpectedly.

### Operation IDs and Idempotency

One approach: generate a **unique `operation_id`**, store it in the same transaction as the credential change alongside a **secret-free** result record:

~~~text
operation_id
user_id
operation_kind = change_password | reset_password | rehash
result = committed
credential_revision_after
committed_at
~~~

After a timeout, the backend queries `operation_id` at the **authoritative leader** to determine the outcome. Note:

- **Idempotency does not replace durability:** if failover loses the transaction, the operation row is lost too.
- **Never store plaintext passwords** to replay responses.
- A retry computes a different Argon2id hash due to a new salt; comparing two encoded hashes cannot tell whether the password is the same.
- Never use a verification outcome from an old revision to overwrite a newer reset; enforce CAS and state checks.
- For **temporary password issuance**, if the plaintext response was lost, it cannot be "recovered" from the hash; use an authorized re-issuance workflow rather than retaining plaintext long-term.

### Transactional Outbox

Write **audit/outbox events** in the same credential-change transaction and deliver post-commit. A worker may send a notice and crash before marking it processed, so design **at-least-once delivery + deduplication by event ID**.

Notifications may deliver twice; **credential updates must never repeat** when consumers reprocess events. Events must never contain passwords, reset tokens, PHC hashes, or pepper. If a secret truly must reach a worker, build dedicated encrypted channels and lifecycles—never leave plaintext on ordinary event buses.

## 8. Redis Failover and Lost Rate-Limiting Counters

Redis commonly holds IP/account limiters, velocity counters, some challenge state, session caches, or concurrency allocations. After replica promotion, recent counters/keys may remain unreplicated.

| Redis State | If Lost During Failover | Policy Required |
| --- | --- | --- |
| IP rate-limit counter | Clients gain extra password-attempt quota. | Edge/local fallback + global KDF budget, with alerts. |
| Account-based throttle | Multiple IPs try the same account more times. | Multi-layer brute-force controls, not IP alone. |
| MFA challenge or last-used OTP state | May lose challenge or replay protection. | Never mark MFA verified when state is untrusted. |
| Reset token consumed | Token could be reused. | Never keep the sole source of truth in an unguaranteed-RPO cache. |
| Revoked refresh token | Revoked token could work again. | Protect revocation with suitable durability/consistency. |
| KDF distributed semaphore | Slots may miscount after node switch. | Always enforce local semaphores/queue caps at workers. |

### Fail-Open vs. Fail-Closed Cannot Be Applied Mechanically

- **Standard login:** can temporarily lean on gateway limiters and stricter local quotas, while never dropping memory-hard KDF resource protections.
- **Password reset, recovery, MFA changes:** when rate/nonce/one-time state cannot be proven, hold or safely reject requests per policy.
- **Privileged accounts:** never skip MFA or anti-abuse due to Redis outages.
- **Health diagnostics:** serve separate diagnostic endpoints free of credentials to assist operations.

If Redis fails and every instance falls back locally, cluster-wide quotas **no longer match a shared limiter**. Measure degraded mode and never claim full credential-stuffing protection remains intact.

**Prevent retry storms:** use short bounded timeouts, exponential backoff with jitter, circuit breakers, and bounded waiting queues. Never queue unlimited logins while Redis or DB is failing over.

## 9. KMS/Pepper Failover: Missing Keys Never Excuse Dropping Keys

**Pepper** is an optional secret added to password hashing, usually kept outside the database in KMS/secret manager/HSM. Unlike salts, pepper must stay secret and versioned.

If a credential was created with a specific pepper, verification must apply the **exact key version and designed transformation order**. When KMS goes down, never replace pepper with an empty string or default key to keep logins working.

### Decision Matrix

| Situation | Appropriate Response |
| --- | --- |
| Key available via HA KMS/secret manager in an allowed region | Use the **exact `pepper_version`**, verify per policy. |
| KMS fails to return the required key | Fail closed for affected records; route to safe errors/recovery. |
| Standby region is not authorized to hold the key | Never replicate secrets across policy boundaries merely for availability. |
| Pepper rotation in progress | Store `pepper_version`, keep compatible verifiers for old records per policy. |
| Key suspected compromised and revoked | Never cache keys indefinitely; execute incident-response/rotation plan. |

**Caching pepper** in RAM can bridge brief outages, yet increases process-memory exposure and delays key revocation. Caches need bounded lifetimes, access controls, and rotation handling. In garbage-collected runtimes, setting a variable to `null` **does not prove all secret copies were wiped from memory**.

**Never confuse KMS failover with switching algorithms:** Argon2id still needs unique random salts and benchmarked costs even with pepper. Never fall back to `SHA-256(password)` when keys are unreachable. Never use decryptable password encryption as a fallback to avoid KDFs.

## 10. Session Store, JWT, and MFA Failover

After password verification, the system must still validate account state, MFA, and permissions. A session-store fault must never open password-only logins or re-enable revoked tokens.

### Session Epochs and Self-Contained JWTs

Suppose a token was issued at session epoch 12:

~~~text
users.session_epoch = 12
access_token.session_epoch = 12
~~~

On password reset, the server advances **`users.session_epoch = 13`**. Epoch-12 tokens are rejected only if the authorization layer **actually checks epochs against authoritative state** or enforces equivalent revocation. A validly signed JWT **does not expire automatically** merely because a DB password hash changed.

After failover, reading epoch 12 from a stale replica can accept a revoked token. Therefore:

- Choose a session/revocation store with **durability and consistency** matched to risk.
- Use reasonable access-token TTLs; define revocation mechanisms for both refresh and access tokens.
- Avoid stale epoch caches where immediate revocation is required.
- Distinguish **sessions revoked at the authority** from **revocation commands merely sitting in a queue**.
- When critical session state cannot be verified, never grant permissions from invalidated session data.

### MFA State Can Be Replayed

- **TOTP:** some designs track used time-steps to limit OTP replay. Losing that state on failover lets an old OTP succeed again inside its validity window.
- **Push MFA:** region-switching workers may send duplicate notifications; guard against MFA fatigue, rate-limit, and bind transactions/challenges.
- **WebAuthn:** servers must verify challenge, origin/RP ID, signature, and user presence/verification per policy; if challenge state is lost, **never assume verified**.
- **Recovery codes:** single-use codes must be consumed on a sufficiently consistent store, avoiding reuse after storage rollbacks.
- **MFA enrollment/disabling:** changing factors is sensitive, requiring recent step-up and atomic revision updates—never stale state.

Actions like changing recovery channels or disabling MFA may need stricter outage policies than standard login.

## 11. Cross-Region Failover and DR: Apply RTO/RPO Per State

A multi-region system can choose **active/passive** or **active/active**. Key design questions:

1. **Which region holds authoritative credential write rights?**
2. If multiple regions accept writes, how are **password change/reset and token-consumption conflicts** prevented or resolved?
3. What proves a **promoted replica** received all critical password/revocation updates?
4. Can pepper be accessed in the standby region under the **right key version** and regulatory/policy constraints?
5. Can APIs in the secondary region read all issued **schemes, PHC formats, and Unicode input profiles**?
6. Does the standby region hold enough **RAM/CPU** for Argon2id when all traffic shifts over?
7. Does routing revoke write access from the old primary, preventing split-brain?
8. Can session stores and MFA providers recover without accepting revoked tokens/OTPs?

~~~mermaid
flowchart LR
    C["Client"] --> G["Global traffic manager"]
    G -->|"Normal"| A["Region A: Auth + credential leader"]
    G -. "On failover" .-> B["Region B: standby auth"]
    A -->|"Configured replication"| R["Region B: candidate DB"]
    B --> R
    A --> K["Policy-compliant secret infrastructure"]
    B --> K
~~~

**Never assume from the diagram that RPO = 0.** With asynchronous cross-region replication, losing a region can drop recent commits. If the failover target lacks recent revocations/password changes, verify and follow runbooks—potentially **temporarily restricting authentication** rather than letting old passwords work again.

### Recovery Requirements Table

| Component | Potential RPO Impact | When Tolerance Exceeded |
| --- | --- | --- |
| Credential DB | Password resets/changes may revert. | Block/restrict auth paths; safe reconciliation/recovery. |
| Reset-token store | One-time tokens replayed. | Never authorize resets from inconsistent state. |
| Session/revocation store | Revoked JWTs/refresh tokens become valid again. | Check authoritative epoch/status; block when proof missing. |
| Redis limiter | Lost quota replayed. | Rate-limit fallback, KDF budgets, and alerts. |
| KMS/pepper | Missing required verification keys. | Never drop pepper; fail closed or use approved HA. |
| Notification outbox | Events delayed or duplicated. | Deduplicate, retry post-commit, omit secrets. |
| KDF compute | Standby region lacks worker memory. | Bounded queues/rejects; scale to capacity. |

**Authentication RPO cannot rest purely on paper targets.** Verify log positions, commit acknowledgments, replication modes, candidate selection, and actual post-failover data.

## 12. KDF Compute Failover: Argon2id Still Needs RAM After Node Loss

Password hashing is intentionally resource-intensive to defeat **offline** guessing. Switching regions or losing workers does not make Argon2id cheaper.

Illustrative configuration **Argon2id `memory_cost = 65536 KiB` ≈ 64 MiB**:

| Concurrent KDF Operations | Estimated Hashing Memory |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1,024 MiB = 1 GiB |
| 32 | 2,048 MiB = 2 GiB |

This is only **memory cost multiplied by task count**, not an exact RSS guarantee: heaps, thread stacks, DB pools, native overhead, allocators, and other services add more.

Suppose 4 auth instances each cap concurrent Argon2id verifications at 8. When 2 die, cluster traffic concentrates onto the 2 survivors. Raising their cap to 16 to preserve throughput nearly doubles KDF RAM per node and risks **OOM**, triggering cascading failures.

### Preventing Overload During Failover

- Set **per-process KDF semaphores** from real RAM and verification times, not CPU core count alone.
- Enforce **global overload protection** at the gateway/cluster alongside pre-KDF input size limits.
- **Rate-limit by IP and account** before verification; never drop limits because the Redis primary failed.
- Use **bounded** queues, timeouts, and proper `429`/`503` responses rather than infinite queuing.
- Tune Node/Python/Java worker pools; avoid blocking event loops with CPU-heavy work.
- Load-test **N-1, AZ-loss, and region-loss** scenarios measuring p50/p95/p99, peak RSS, OOMs, and queue depth.
- Separate **liveness** from **readiness**; nodes low on memory or lacking auth dependencies should stop taking full login traffic.
- Keep approved hash creation policies and costs. **Never switch to `SHA-256(password)`** or lower `m/t/p` under overload.

Measure **bcrypt/PBKDF2 CPU load** and **scrypt `N/r/p` memory** too if legacy verifiers exist. During failover, some users still hold legacy hashes whose verification paths must not vanish abruptly.

## 13. Mixed-Version Deployments/Rollbacks Are Also Failover Scenarios

A rolling deployment can leave two versions running simultaneously:

~~~text
App v1:
    Verifies bcrypt and old Argon2id; unaware of new input_profile.
App v2:
    Verifies both old and new hashes; understands full PHC/metadata.
App v3:
    Starts creating Argon2id with new cost/profile.

If v3 writes new hashes while v1 still serves logins:
    Failover/load balancer routes user to v1 => login can fail.
~~~

**Read-new-before-write-new rule:**

1. Enable **reading both legacy and new formats** across the entire reader fleet, including standbys and DR regions.
2. Test Argon2id and legacy bcrypt/scrypt/PBKDF2 fixtures on the **final runtime and native binaries**.
3. Only after every necessary reader understands the new format, enable the **new writer**.
4. Canary rollout, monitoring login errors, malformed hashes, KDF latency, and peak RAM.
5. Rehash-on-login using the **just-verified** password, a new Argon2id salt, and CAS on old hash/revision.
6. Roll back only to versions that **still read** already-issued hashes. You cannot "reverse-hash" Argon2id back to bcrypt from an encoded hash.
7. Remove legacy verifiers only once no valid credentials require them or approved recovery flows exist.

Verifier libraries read old Argon2id **`m/t/p`** from the PHC; never directly edit parameters inside a PHC to fake an upgrade. With pepper and Unicode, both **`pepper_version`** and **`password_input_profile`** must stay consistent across all regions.

## 14. Pseudocode Example: Safe Login During Failover

This Python pseudocode illustrates checkpoints for **rate limits, KDF budgets, credential state, and MFA**. Not a complete application; all repository/provider interfaces are hypothetical.

~~~python
from dataclasses import dataclass
from enum import Enum


class LoginStatus(str, Enum):
    SUCCESS = "success"
    INVALID = "invalid_credentials"
    STEP_UP = "step_up_required"
    TEMP_UNAVAILABLE = "temporarily_unavailable"


@dataclass(frozen=True)
class CredentialSnapshot:
    user_id: str
    encoded_hash: str
    scheme: str
    input_profile: str
    pepper_version: str | None
    revision: int
    session_epoch: int
    account_state: str


def login_with_failover_guards(
    identifier,
    password,
    verified_client_ip,
    credential_repo,
    rate_limit,
    kdf_budget,
    verifier_registry,
    mfa,
    session_service,
):
    # verified_client_ip is determined by trusted edge, not from
    # client-spoofable X-Forwarded-For.
    if not rate_limit.allow_or_safe_degrade(
        verified_client_ip, identifier
    ):
        return LoginStatus.TEMP_UNAVAILABLE

    # Authoritative/consistency-compliant source per policy.
    snapshot = credential_repo.load_authoritative(identifier)
    if snapshot is None:
        # Generic error, never leak user existence.
        return LoginStatus.INVALID

    verifier = verifier_registry.for_allowed_scheme(snapshot.scheme)
    prepared = verifier.prepare_by_profile(
        password, snapshot.input_profile
    )

    # If pepper is used, must retrieve exact key version.
    # On KMS error, never silently drop pepper.
    pepper_handle = verifier.resolve_pepper_or_fail(
        snapshot.pepper_version
    )

    with kdf_budget.acquire_or_reject():
        verified = verifier.verify(
            snapshot.encoded_hash, prepared, pepper_handle
        )

    if not verified:
        return LoginStatus.INVALID

    if not mfa.assurance_satisfied(snapshot.user_id):
        return LoginStatus.STEP_UP

    # Abstraction requiring consistent implementation.
    # Session issuance can share the same DB transaction
    # or tokens bind to revision/epoch and are validated
    # on every protected request per policy.
    with credential_repo.authoritative_auth_decision(
        snapshot.user_id
    ) as decision:
        if not decision.state_matches(
            expected_revision=snapshot.revision,
            expected_session_epoch=snapshot.session_epoch,
            expected_account_state=snapshot.account_state,
        ):
            return LoginStatus.TEMP_UNAVAILABLE

        session_service.issue_bound_to_decision(
            user_id=snapshot.user_id,
            revision=snapshot.revision,
            session_epoch=snapshot.session_epoch,
            decision=decision,
        )

    return LoginStatus.SUCCESS
~~~

**Limitations of the example:** lacks exception/retry logic and is not standalone runnable. In production, **`authoritative_auth_decision()`** and **`issue_bound_to_decision()`** must coordinate to avoid races between revision checking and session issuance. If sessions live in another store, reading the DB then writing a session outside a transaction **is not automatically atomic**; use a state/epoch protocol with proper enforcement.

**Error Classification:**

| Error | Safe Response |
| --- | --- |
| Wrong password | Generic message and safe metric, no session issued. |
| Corrupted PHC / unsupported scheme | Fail closed, alert operations, recovery if needed. |
| KMS pepper unavailable | Never verify with empty pepper or weak scheme. |
| Credential leader/consistency unknown | Never issue sessions from stale cache. |
| Redis limiter unavailable | Degrade per policy while keeping KDF budgets and other anti-abuse controls. |
| KDF budget exhausted | Bounded queue or controlled rejection. |
| MFA challenge/session state unavailable | Never treat MFA as passed. |
| CAS / credential revision changed | Re-read state; never issue sessions from revoked passwords. |

## 15. Health Checks, Metrics, and Incident Observability

A **`/health = 200`** response may prove only that the process answers HTTP, not that the DB leader holds current state or pepper keys work.

| Check | Purpose | Note |
| --- | --- | --- |
| **Liveness** | Does the process need restarting? | Never call heavy KDFs or KMS repeatedly per second causing restart storms. |
| **Readiness** | Should login traffic route to this node? | Check minimum dependencies, KDF overload, and policy version. |
| **Synthetic KDF smoke** | Library hashes/verifies test fixtures. | Use test passwords only; never real user credentials. |
| **Leader consistency** | DB endpoint matches role/term and acceptable replica lag. | Never check TCP reachability alone. |
| **KMS availability** | Needed key versions are accessible. | Never return keys/pepper in health responses. |
| **Rate-limit degradation** | Shows normal vs. fallback mode. | Redis errors must never silently permit every request. |
| **Session revocation state** | Able to check epochs/revocations. | Never skip checks merely to pass readiness. |

### Metrics / SLOs to Track

- **Auth success/failure rates:** especially synthetic tests with **valid** passwords, not just HTTP 2xx counts.
- **KDF p50/p95/p99, queue depth, concurrent verifications, and RSS/peak memory.**
- **DB leader changes, replica lag, terms, commit uncertainty, and CAS conflicts.**
- **Reset token replay/revoke rejections, session epoch mismatches.**
- **Redis degraded mode, limiter timeouts, `429`/`503` rates.**
- **KMS key retrieval errors, key version mismatches, and failover latency.**
- **MFA challenge failures, duplicate pushes, session store availability.**
- **Outbox backlog and duplicate deliveries**, notification lag post-commit.
- **Policy version distribution** across active/standby instances.
- **Actual measured RTO/RPO from drills**, compared against approved targets.

Never place passwords, encoded hashes, salts/digests, pepper, reset tokens, session cookies, emails/user IDs, or full IPs in metric labels. Per-user tracing belongs in access-controlled audit stores with explicit retention policies.

**Quality warning:** HTTP 200 logins can jump after failover simply because the system accidentally **dropped MFA/rate limits**. Measure **mandatory control enforcement rates**, rather than optimizing availability by weakening authentication.

## 16. Operations Failover Runbook

### Before an Incident

1. Map dependencies across auth APIs, credential DB, replicas, Redis, KMS, MFA, session stores, outboxes, and KDF workers.
2. Define **RTO/RPO and security invariants** per state type.
3. Verify database **fencing, leader election, and candidate selection**.
4. Benchmark Argon2id `m/t/p` on standby nodes; load-test **N-1 and region loss**.
5. Ensure every standby **reads old and new hashes, pepper versions, and Unicode input profiles**.
6. Verify Redis degraded mode and KDF quotas when shared limiters fail.
7. Prepare synthetic accounts, test reset tokens, and session epochs **without real user secrets**.
8. Drill code rollbacks and DB recovery, recording measured RTO/RPO rather than paper goals.

### When an Incident Strikes

1. Identify the **failing layer**: DB leader, network partition, Redis, KMS, compute pool, or region.
2. For databases, **fence the old leader** before opening writes on a new candidate.
3. Check **replication position/durability** and recent password resets/token consumptions near the failure timestamp.
4. If credential/revocation state is untrusted, temporarily **hold or restrict auth/password changes** per runbook instead of serving stale state.
5. Verify standbys hold permissions for right pepper keys and matching **policy/library/PHC support**.
6. Shift traffic gradually while keeping rate-limiter fallbacks and KDF concurrency budgets active.
7. Verify session epochs and MFA state before opening sensitive access paths.
8. Record incident event IDs and status without placing raw credentials in tickets or logs.

### After Region Cutover

1. Reconcile **credential revisions, consumed reset tokens, and session epochs** in the new region.
2. Look up `operation_id`s for ambiguous commits right before/during failover.
3. Monitor login success, KDF latency/RAM, Redis degraded mode, and KMS errors.
4. Resume outbox workers, avoiding resending raw secrets and deduplicating notifications.
5. Rejoin the old primary per procedure, never letting it regain write authority without fencing.
6. Report **actual RTO/RPO**, lost/uncertain transactions, and verified invariants.
7. Conduct postmortems and upgrade infrastructure/policies if any credential rollback or session replay surfaced.

## 17. Fault Testing Matrix and Chaos Engineering

Test in controlled environments with synthetic accounts and bounded blast radius. Never kill production leaders without operational approval.

| Scenario | Outcome to Verify |
| --- | --- |
| Auth instance dies mid-password-verify | No session issued before verification finishes; bounded retry/timeout. |
| Half of KDF workers lost | No OOM cascade, bounded queue, Argon2id cost preserved. |
| Primary DB crashes after password change commit | New leader rejects old password if RPO demands zero lost updates. |
| Intentional async replication lag | Detects lag / unsafe promotion and enters policy-compliant protection mode. |
| Old primary partitioned then reconnects | Fencing blocks two writers; old primary stops writing. |
| Login reads stale hash post-reset | No session issued from old credential revision. |
| Password changes right after KDF verifies | Revision/epoch guard prevents session from revoked state. |
| Two requests submit the same reset token | At most one transaction commits; token consumed once. |
| HTTP response lost after COMMIT | Retries do not overwrite password; operation status reconciled. |
| Redis primary failover loses limiter counters | Fallback, KDF semaphore, monitoring, and guard quotas active. |
| Redis loses MFA challenge / last-used state | Stale/replayed challenges rejected. |
| KMS fails to supply pepper | Never falls back to empty pepper or weak hashes. |
| Pepper rotation overlaps failover | Exact `pepper_version` verified; key revocation obeys policy. |
| Session store loses revocation record | Revoked tokens do not revive against policy. |
| JWT verified by signature only | Test catches old tokens still working; epoch/TTL designed to requirements. |
| Standby app cannot read new PHC | Canary/readiness gate blocks incompatible login routing. |
| Outbox worker sends then crashes | Notifications may redeliver, deduplicated without leaking secrets. |
| Rehash-on-login conflicts with reset | CAS blocks overwrite and rechecks auth state. |
| Stale metrics post-failover | Snapshot freshness / leader checks catch it; no false green. |

### Testing One Reset Token Across Two Instances

~~~text
Given:
    reset_token T is valid
    password_revision = 31
    instances A and B both receive T with two different new passwords

When:
    A and B compute Argon2id hashes independently outside transactions
    each acquires user/token locks in turn and checks revision
    only the transaction seeing valid state commits

Expect:
    at most one commit reaches password_revision = 32
    reset_token T consumed in the winning transaction
    the losing request neither changes the password nor opens a session
    after failover, the new leader preserves the invariant
    within the committed durability/RPO guarantees
~~~

**Never check HTTP 200 alone.** Post-failover, inspect authoritative state to confirm token consumption, credential revision, and session epoch, verify the winning request's new password succeeds, and confirm the old password is rejected.

## 18. Integration Scenario: Losing a Region Mid-Password-Reset

A service runs two regions. Region A holds the credential primary; region B holds an asynchronously replicated standby. Argon2id uses a fresh salt on every password set; Redis handles rate limits; pepper lives in KMS.

Timeline:

1. User submits a reset token and new password to region A.
2. A verifies the token, **COMMITs** the new hash at revision 52, consumes the token, and advances session epoch.
3. A loses network connectivity **before B receives the commit**.
4. Traffic manager prepares to steer all logins to B.

Before opening service on B, operations must answer:

- Did B receive the log/transaction containing **revision 52**?
- Has primary A been **fenced** so it cannot keep writing?
- If B only holds revision 51, will the old password and consumed token **come back to life**?
- Can B fetch the right **pepper key version** for both old and new hashes?
- Do auth binaries on B read every **PHC/`m/t/p`/input profile** A was writing?
- Do rate limits on B maintain adequate anti-abuse protection before Redis counters sync?
- Does B have enough CPU/RAM for Argon2id verifications when all traffic surges in?
- Do operation IDs or logs identify reset commits **acknowledged by A** yet missing on B?

**The safe choice may be temporarily holding logins/resets or requiring extra checks/recovery**, rather than flipping B live immediately. HA only helps when attackers cannot take over accounts using revoked credentials.

## 19. Production Checklist

1. **Define invariants:** old passwords never resurrect, reset tokens are single-use, session/OTP revocations hold.
2. **Per-store RTO/RPO:** never equate credential/token/revocation durability with metrics/caches.
3. **Leader fencing and replication durability** verified under network partitions.
4. **Logins never issue sessions from stale replicas/hash caches** without adequate consistency/epoch mechanisms.
5. **Password reset/change + token consumption + revision + audit/outbox** update atomically or with equivalent guarantees.
6. **Rehash-on-login uses CAS**, never overwriting concurrent resets.
7. **Ambiguous commits reconcile via operation ID**, never blind retries or storing plaintext for replay.
8. **KDF verifies exact scheme, salt, cost, input profile**; failover never downgrades to SHA-256.
9. **Pepper key versions have approved HA**, never falling back to empty pepper or default keys on KMS outages.
10. **Redis rate limits have bounded fallbacks**, keeping account/IP throttling and KDF budgets active.
11. **Session epoch / MFA / revocation state** checked against authoritative sources post-failover.
12. **Argon2id/scrypt memory budgets** benchmarked under N-1 / region loss with semaphores / bounded queues.
13. **Read-new-before-write-new** across all readers/standbys; rollbacks still verify issued formats.
14. **Readiness/metrics** monitor leader status, lag, KMS, rate-limit degraded modes, KDF overload, and MFA.
15. **Audits omit passwords/hashes/pepper/tokens**, and duplicate outbox deliveries deduplicate cleanly.
16. **Chaos tests use synthetic credentials**, validating commits, token replay, session revocation, and fencing.
17. **Runbooks define login re-enable gates**, alerts, and recovery paths when credential state is untrusted.
18. **Failover outcomes are measured** in drills with postmortems on durability, auth SLOs, and residual risk.

**Remember:** Failover in a password hashing system is not just switching to a live node. It must preserve **changed passwords, used tokens, revoked sessions, pepper keys, and KDF policies**. When consistency breaks, availability cannot justify opening doors to old passwords or skipping MFA. Reliable systems demand **durability, leader fencing, transactions/CAS, KDF resource controls, bounded degraded rate limits, compatible release versions, and testing against the toughest failure modes**.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106), [PostgreSQL High Availability](https://www.postgresql.org/docs/current/high-availability.html), [PostgreSQL Synchronous Replication](https://www.postgresql.org/docs/current/warm-standby.html#SYNCHRONOUS-REPLICATION), [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Validate against documentation and tests for your exact database, KMS, KDF library, and infrastructure versions.
