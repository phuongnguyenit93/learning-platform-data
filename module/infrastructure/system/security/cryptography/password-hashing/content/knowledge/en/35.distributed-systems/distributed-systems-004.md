# Database Replication: Authentication Data Consistency in Distributed Password Hashing Systems

**Chapter:** Distributed Systems  
**Topic:** Database replication  
**Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — securely storing and verifying passwords against offline guessing risks; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how **database replication** impacts the correctness and security of login, password change, password reset, hash upgrades, and session revocation.
2. Distinguish **primary–replica**, synchronous/asynchronous replication, replication lag, failover, RPO/RTO, and the consistency levels required for authentication data.
3. Analyze why **reading a stale password verifier from a replica** can let a changed password remain accepted, and why this is a security bug rather than merely a UX issue.
4. Select **authoritative read sources**, read-your-writes mechanisms, version fences, commit tokens/LSNs, and fail-closed policies for sensitive operations.
5. Design **compare-and-swap** and transactions for password changes, resets, rehashes, and session revocation, along with handling failovers and stale-request overwrites.
6. Explain how replicas, backups, caches, and event pipelines widen password hash exposure, and protect salts, pepper, KDF metadata, and access controls.
7. Build monitoring, runbooks, and distributed fault tests covering lag, split-brain, transaction races, stale caches, disconnects, event replay, and region failovers.

## 1. Why Does Password Hashing Care About Database Replication?

In a single-machine application, a development team might think the workflow is simple:

~~~text
Registration:
  Password → Argon2id(password, random salt, params) → DB

Login:
  DB returns verifier → Argon2id.verify(candidate, verifier)
  → match/mismatch → check MFA/session
~~~

In distributed deployments, **the DB is no longer a single read point**. Many applications use one writable primary, read replicas across geographic regions, credential caches, and event-publishing systems to reduce load or latency.

~~~mermaid
flowchart LR
    C["Browser/mobile"] --> LB["Load balancer"]
    LB --> A["Auth service A"]
    LB --> B["Auth service B"]
    A --> P[("Primary DB")]
    B --> P
    P -->|"Replicate"| R1[("Replica region 1")]
    P -->|"Replicate"| R2[("Replica region 2")]
    A -. "Some reads routed" .-> R1
    B -. "Some reads routed" .-> R2
    A --> K["KDF verifier"]
    B --> K
~~~

If a replica lags behind the primary, the auth service can read the **old password's verifier** after the user has changed or reset their password. That can leave open a login path using a secret that ought to be invalidated.

**A correct password KDF does not guarantee correct credential state.** Argon2id will verify an old hash completely accurately; the flaw here lies in the **freshness and data source** the application trusts.

### Core Question

> Once a password change has been committed, how do we ensure subsequent authentication requests never reuse revoked verifiers or sessions—even across replicas, caches, failovers, or other nodes?

This lesson addresses that question. Details of Argon2id/bcrypt/scrypt/PBKDF2 remain vital, yet they must be placed inside a **distributed system consistency model**.

## 2. Replication Concepts You Must Understand Accurately

| Concept | Meaning in DB Systems | Why Auth Must Care |
| --- | --- | --- |
| **Primary / leader** | Node receiving authoritative writes at a given time | Password changes/resets must update here |
| **Replica / follower** | Node receiving data copies from upstream | Can return verifiers not yet updated |
| **Asynchronous replication** | Primary commits without necessarily waiting for replicas to apply | Replication delay can produce stale reads |
| **Synchronous replication** | Some acknowledgment from another node is part of commit conditions | Guarantees depend on **what ack means**, not automatically that every replica replayed it |
| **Replication lag** | Replica trails primary in log position or applied data | Window for verifying against stale state |
| **Read-after-write / read-your-writes** | After writing, the reading flow sees the just-committed write | Needed for UI and sensitive flows |
| **Linearizable read** | Each read appears instantaneous between start/end, respecting real-time order | Suitable for decisions that must never accept revoked state |
| **Eventual consistency** | Replicas converge once updates cease and systems recover | Insufficient by itself to trust logins with recently changed credentials |
| **Failover** | Transferring primary authority to another node | Must avoid reviving stale state |
| **Fencing / epoch** | Mechanism stopping an old leader from writing once deposed | Prevents split-brain and overwrites |
| **RPO** | Acceptable data loss after an incident | For password resets/revocation, lost commits can be dangerous |
| **RTO** | Target time to restore service | Cannot improve RTO with a password-only path that bypasses policy |

### Synchronous Does Not Mean Every Read Is Fresh

A synchronous configuration may only require followers to **receive or flush the WAL/log** before the primary acknowledges commit, not necessarily that followers have **replayed it and made it visible to queries**. Some DBs offer waiting for remote apply or stronger read-consistency modes, which must be confirmed against actual provider/configuration docs.

Therefore, "the DB is synchronous so replica reads are guaranteed fresh" **cannot be assumed** without knowing exact replication ack and read visibility semantics.

### Replication Differs From Backups

- **Replicas** typically copy changes near real-time to serve reads/availability.
- **Backups/snapshots** serve recovery, typically with separate schedules and retention.
- **CDC/event streams** capture or deliver changes to consumers.

All three can hold **old password hashes and metadata**. All must be protected with access control and encryption, yet none should be conflated into the same consistency guarantee.

## 3. Threat Model: How Dangerous Is a Stale Verifier?

Suppose a password was leaked and the user immediately changes it to a new password.

~~~text
T0  Primary holds hash(password_old), version=41
T1  Replica also holds hash(password_old), version=41

T2  User changes password:
      Primary commits hash(password_new), version=42
      Replica HAS NOT replayed the new record yet

T3  Attacker calls /login with password_old
      Auth service reads replica version=41
      Argon2id.verify(password_old, old_hash) = true

T4  If auth service issues a session immediately:
      OLD password still logs in after being changed
~~~

**The KDF worked properly at step T3. The authentication system failed at step T4.**

This also applies to:

- Password resets during suspected account takeover.
- Disabling or locking accounts.
- Revoking MFA factors / passkeys.
- Revoking recovery codes.
- Changing contact email addresses that affect recovery rights.
- Revoking sessions after a security incident.

### Why Is It Not Just "A Few Seconds of Lag"?

Even a single successful login inside the lag window can issue a **long-lived session or refresh token**. When the replica eventually catches up, already-issued tokens do not vanish automatically unless the backend enforces state/revocation checks properly.

Especially when a user changes a password due to compromise, continuing to accept the old password can **nullify their protective action**.

### Other Risks Beyond Stale Reads

| Risk | Mechanism | Consequence |
| --- | --- | --- |
| **Lost commit on failover** | Promoted replica lacks changes acknowledged by old primary | Old passwords / revoked sessions may come back to life |
| **Split brain** | Two leaders write concurrently to account state | Competing password versions; security changes dropped |
| **Stale credential cache** | Auth service keeps old verifier after DB update | Old password still verifies |
| **Rehash overwrites reset** | Stale login rehashes and writes after reset committed | Restores hash of old password |
| **Reordered events** | Consumer applies event version 42 then version 41 | Cache/session state rolls back |
| **Stale account status** | Replica has not seen account disabled/locked | Grants access to accounts that should be blocked |
| **Old MFA enrollment** | Factor deleted yet replica still shows it | Allows verification with revoked authenticator |
| **Metrics blind spot** | Tracking DB availability without apply lag | Misses credential replay windows |
| **Expanded blast radius** | Multiple DB copies and backups | Verifiers exposed across more infrastructure |

The goal is **accurate authentication state**, not just fast DB queries.

## 4. Strong Consistency for Security Decisions; Looser Consistency for Less Sensitive Data

Not every piece of user data must be read from the primary:

| Data / Decision | Acceptable Eventual Consistency? | Reason |
| --- | --- | --- |
| Post counts, public avatars | Often yes | A few seconds of staleness mainly affects UX |
| Displaying profile update timestamp | Case-by-case | May simply show an "updating" indicator |
| Password verifier used to issue **full sessions** | **Should not trust stale replicas** | Can accept a revoked password |
| Credential version / revocation epoch | Requires appropriate authoritative state | Avoids using stale sessions/evidence |
| MFA factor active/revoked state | Requires strong policy check | Never accept revoked factors |
| Account suspended/disabled status | Requires authoritative state | Never grant access when disabled |
| Login audit analytics | Can be eventual if events are durable and complete | For analysis, not direct auth decisions |
| Security notifications | Can run asynchronously post-commit | Never gate verification on email delivery |
| Aggregate metrics | Usually eventual | Never used as truth for login rights |

**Architectural principle:** *Replicas are performance optimizations, not security decision sources unless they provide the required consistent read guarantees.*

### Three Common Choices

1. **Read primary / authoritative store** for all credential and revocation checks before granting access.
2. Use DB-provided **guaranteed read consistency** (linearizable, quorum reads, or appropriate session consistency) after verifying exact platform semantics.
3. Read replicas for non-security-critical data; when authentication must be verified, **switch to an authoritative source or verify freshness via a trusted version/commit fence**.

Merely calling something "quorum" does not guarantee linearizability. In eventually consistent multi-replica systems, quorum reads/writes vary in guarantees depending on protocol, membership, coordinators, and failure modes. Rely on actual guarantees, not node counts.

## 5. Read-Your-Writes: From Password Change to the Next Login

A common user experience issue:

~~~text
1. User changes password successfully.
2. UI displays "Password updated".
3. User logs out and logs in with the new password.
4. Auth node in another region reads a stale replica.
5. Login fails because it has not seen the new hash yet.
~~~

This is **read-after-write inconsistency**, even with no adversary present. Mitigations include:

- Route the subsequent login to a **primary/authoritative read**.
- Use DB-supported **session consistency** or a **commit position fence**.
- Attach a **server-controlled minimum credential revision** to sessioned flows, verifying read data reaches that revision before trusting it.
- If freshness cannot be proven, **never issue a session from unverified-freshness state**; return a temporary error or take the strong-read path.

### Client-Supplied Versions Are Insufficient Proof

A client could send a hint header claiming "I just committed version=42", yet an attacker can omit or forge headers. If a version fence enforces security, the decision value must be **server-generated, bound, integrity-protected, and checked at an authoritative source**.

Never trust a client-supplied value to "prove the replica is caught up".

### Fallback When a Replica Is Not Fresh Enough

~~~text
candidate = password from request
record = replica.read(account)

if record.stale_or_freshness_not_proven:
    record = authoritative_read(account)
    # Or fail closed with a temporary error when strong read is unavailable.

verify candidate using verifier from sufficiently trusted record
check account, factors, credential/session versions
only then consider granting access.
~~~

The hardest part is **knowing whether a replica is stale**. Reading version=41 does not prove version=42 was not committed on the primary. Without a reliable commit watermark or an authoritative check, freshness cannot be inferred from the read record alone.

## 6. LSN, Commit Index, Version Fences: Use Only When You Understand Semantics

Some DBs expose a **Log Sequence Number (LSN)**, commit timestamp, transaction ID, or **consensus log index**. These can track whether a replica has caught up to a given commit point.

### General Pattern

~~~text
Password change transaction:
  primary commits credential_version=42
  server records DB-confirmed commit position X

Read from replica:
  server requires guarantee replica has applied at least X
  if not → wait with deadline, read strong source, or fail closed
~~~

To genuinely protect auth:

1. Position X must **come from an actual commit** at the authoritative source.
2. Replication status must clearly distinguish **received**, **flushed to disk**, and **replayed/applied**.
3. Queries must see a snapshot including that position, not merely connection status.
4. Every auth path must obey the constraint; no endpoint may bypass the fence.
5. Rules must handle **failover/term/epoch** so old positions are not misinterpreted under a new leader.
6. Deadlines and fallback policies must be explicit; never block indefinitely or issue full sessions while uncertain.

### PostgreSQL as a Conceptual Example

PostgreSQL has WAL/LSN, streaming replication, and various synchronous commit settings. Some statuses reflect log receipt/durability, while **replay** is separate.

Never write code assuming "replica saw LSN greater than X means reads are guaranteed fresh" without verifying exact APIs, LSN types, transaction visibility, and snapshot semantics for your PostgreSQL version.

For simpler requirements, **reading the primary** for password verifiers and revocations is usually clearer and easier to audit than a custom-built LSN fence.

## 7. Data Model: A Credential Is Multiple Fields That Must Travel Together

Do not replicate only `password_hash` while splitting critical fields into separate caches with independent versions.

An illustrative record:

~~~text
account_credentials
  account_id
  password_scheme
  password_verifier
  password_input_profile
  pepper_key_id
  verifier_revision
  password_secret_version
  updated_at

account_security_state
  account_id
  disabled_status
  authenticator_version
  session_revocation_epoch
  security_policy_version
~~~

**Goal:** when verifying a credential, critical attributes must belong to **one consistent snapshot** of account security state, or be protected by compensating versions/fences.

| Field | Role |
| --- | --- |
| Password verifier | Argon2id/scrypt/bcrypt/PBKDF2 encoded hash or app format |
| KDF scheme/parameters | Dispatch right algorithm, verify using stored cost |
| Input profile | Historical Unicode normalization and UTF-8 mapping |
| Pepper key ID | Identifies external secret required by scheme (if used) |
| Verifier revision | Prevents overwrites during rehash or migration |
| Password secret version | Distinguishes true password changes from rehashes |
| Authenticator version | Detects MFA/passkeys just changed or revoked |
| Session revocation epoch | Forces prior tokens/sessions to be re-evaluated or invalidated |
| Disabled status | Blocks access issuance for disabled accounts |

### Keep Co-Dependent Fields Changing Together

On a password change, never commit `password_verifier` in one database while updating `password_secret_version` in an eventual cache without a transactional boundary or equivalent verification protocol.

If they cannot share a transaction, define an **explicit protocol and state machine** so no intermediate state opens a window for improper full sessions. Co-locating security state in one authoritative store is usually simpler.

### Revision Is Not KDF Version

**Argon2 PHC `v=19`** indicates the algorithm version; **`verifier_revision=42`** is the edit sequence of a user record. They are separate concepts. Similarly, bcrypt `cost=12` is not a credential revision.

## 8. Password Change: Commit Atomically Before Reporting Success

A safe password change flow must uphold several invariants:

**Invariant A:** the new password verifier and replacing version commit consistently.

**Invariant B:** any sessions/tokens required by policy to be revoked will not be accepted under old state past the effective boundary.

**Invariant C:** never send "password changed" notifications before the DB actually commits.

**Invariant D:** no stale login/rehash request overwrites the new password.

### Illustrative State Machine

~~~mermaid
flowchart TD
    A["Password change request"] --> B["Authenticated actor + fresh step-up"]
    B --> C["Validate new password and input profile"]
    C --> D["Generate new salt + target Argon2id verifier"]
    D --> E["Begin primary DB transaction"]
    E --> F["CAS old credential revision"]
    F --> G{"Updated exactly 1 row?"}
    G -->|No| X["Rollback / authenticated retry"]
    G -->|Yes| H["Advance secret/session versions and revocation"]
    H --> I["Insert security event / outbox"]
    I --> J["Commit transaction"]
    J --> K{"Commit confirmed?"}
    K -->|No or uncertain| Y["Reconcile state; never blindly claim success"]
    K -->|Yes| L["Return success + send async notification"]
~~~

### Illustrative SQL

~~~sql
-- Statements must execute inside the same authoritative DB transaction.
BEGIN;

UPDATE account_credentials
SET password_verifier = :new_verifier,
    password_scheme = 'argon2id',
    password_input_profile = :new_input_profile,
    pepper_key_id = :new_pepper_key_id,
    verifier_revision = verifier_revision + 1,
    password_secret_version = password_secret_version + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_verifier_revision
  AND password_secret_version = :observed_password_secret_version;

-- Proceed ONLY if affected row count is exactly 1.
-- If 0: ROLLBACK; never fall back to an unconditional UPDATE.

UPDATE account_security_state
SET session_revocation_epoch = session_revocation_epoch + 1
WHERE account_id = :account_id;

INSERT INTO security_outbox(
  event_id, account_id, event_type, new_secret_version
) VALUES (
  :event_id, :account_id, 'PASSWORD_CHANGED', :new_secret_version
);

COMMIT;
~~~

This is **illustrative SQL**, not complete transaction code. The application must check affected row counts, roll back on errors, scope updates strictly to the authorized account, and keep security state/outbox updates in the same transaction.

**Never hold transactions open during expensive Argon2id computation.** Ordinarily compute the KDF before the transaction, then use CAS to verify data remained unchanged since reading. If CAS fails due to a version change, never overwrite; require reauthentication if appropriate.

### Ambiguous Commit Responses

If the connection drops right at `COMMIT`, the client may not know whether the write succeeded. "Timeout" does not mean "rollback". Use **idempotent request IDs and reconciliation** against the authoritative source rather than blindly retrying password changes multiple times.

Never tell the user "password changed" without confirmation. If the operation committed but the response was lost, retries must avoid duplicate side effects (notifications, extra version bumps) per policy.

## 9. Login: Never Issue Sessions Solely From a Stale Verifier

The login path should verify at least:

1. Does the account exist / is it allowed to operate under authoritative policy?
2. Does the credential record have a valid scheme/input profile/pepper metadata?
3. Does the candidate password match the current verifier, not a stale snapshot?
4. Are MFA/step-up requirements satisfied per current policy?
5. Are account, authenticator, and session versions still valid at access-grant time?

### Correctness-Oriented Pseudocode

~~~text
login(identifier, candidate):
    enforce_source_and_global_admission()
    account_id = resolve_identity(identifier)
    enforce_atomic_account_attempt_budget(account_id)

    credential = authoritative_read_credential(account_id)
    validate_scheme_format_and_cost_bounds(credential)
    password_ok = kdf_verify(credential, candidate)
    if not password_ok:
        return generic_rejection()

    # Password may have changed while KDF ran.
    current = authoritative_read_security_state(account_id)
    if current.password_secret_version != credential.password_secret_version:
        return retry_or_reject_without_session()

    if current.account_disabled:
        return reject()

    # Continue MFA with bound challenges and factor versions.
    verified_factors = verify_required_factors()
    final_state = authoritative_check_before_session_issue(account_id)

    if not versions_and_policy_still_valid(
        credential, current, final_state, verified_factors
    ):
        return retry_or_reject_without_session()

    return issue_session_with_server_verified_state(final_state)
~~~

This is **pseudocode**, not a complete protocol. Steps may vary in transaction/isolation or token validation; the key is **never equating a password match on an old snapshot with present authorization**.

### Are Two Primary Reads Sufficient on Their Own?

Not necessarily. If the password changes after the final check yet before a session token is used, the system still needs **token revocation / session epoch validation** and policies separating issuance from usage checks.

One design binds tokens to a server-verified **`password_secret_version` / `session_epoch`**, and token-accepting APIs validate the version against an authority or enforce a revocation mechanism meeting target latency. Self-contained JWTs without revocation checks remain usable until expiration even after a password change.

**Session revocation is a separate consistency problem tightly coupled to password changes.** It cannot be solved solely by changing the password hash.

## 10. Password Resets, Recovery, and MFA Have the Same Freshness Needs

**Password resets** commonly occur when users forget passwords or suspect compromise. These are high-risk moments where trading freshness for a few milliseconds of replica speed is inappropriate.

| Action | Data Requiring Authoritative Check |
| --- | --- |
| Consuming a reset token | Account, token purpose, expiry, used/revoked state |
| Setting a new password | Credential revision and password policy |
| Revoking sessions | Session revocation epoch/status |
| Consuming an MFA recovery code | Code valid, belongs to exact account, unused |
| Revoking an authenticator | Factor active/revoked state and version |
| Enrolling a new passkey | Step-up proof, account state, origin/RP ID, policy |
| Disabling an account | Account security state prior to session issuance |

### Recovery Codes Can Be Used Twice on Stale Replicas

~~~text
Request A reads recovery code "unused" from replica
Request B reads recovery code "unused" from replica
Request A consumes code on primary
Request B still uses stale snapshot to pass MFA

=> If B gets a session based only on stale read, replay succeeds.
~~~

One-time code consumption requires an **atomic/CAS operation at the authoritative source**, such as a conditional UPDATE succeeding at most once. Never treat "read as unused" on a replica as sufficient proof.

### Reset Tokens Do Not Automatically Bypass MFA

A properly verified email reset token authorizes **setting a new password** per policy. It does not inherently grant permission to remove MFA, change email, or issue a full session. In distributed systems, verify those permissions against current security state, not stale replicas.

## 11. Opportunistic Rehash: Replication Makes Races More Dangerous

When a user with legacy bcrypt/PBKDF2/scrypt or lower-cost Argon2id logs in successfully, the application can **rehash** to the active policy with a fresh salt.

~~~text
T0  Auth node A reads old hash (revision 10)
T1  User resets password on node B (revision 11)
T2  Node A verifies successfully against old hash
T3  Node A tries to write new Argon2id hash of old password

If UPDATE is unconditional:
  rehash at T3 can overwrite B's new password.
~~~

### CAS Update on Rehash

~~~sql
UPDATE account_credentials
SET password_verifier = :rehash_verifier,
    password_scheme = :target_scheme,
    password_input_profile = :target_input_profile,
    pepper_key_id = :target_pepper_key_id,
    verifier_revision = verifier_revision + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision
  AND password_verifier = :observed_verifier;
~~~

If affected rows = 0, **never blindly retry** and never apply a hash generated from an old password onto a newer record.

### Rehash Is Not a Password Change

- **Password change/reset:** user sets a new secret; must advance secret version and revocation per policy.
- **Rehash:** re-encodes the **same verified password** with a new KDF/cost; usually deserves a distinct audit event.
- **Credential revision:** must advance for CAS protection, yet can be kept separate from **`password_secret_version`** to avoid unintended session logouts.

### Rehash and Replicas

Read an authoritative snapshot before deciding to verify/rehash, and run CAS against the valid leader. If an auth node reads a lagging replica and rehashes an old hash, primary CAS will fail—**which is right**. Never retry CAS failures with an unconditional UPDATE.

**Never accept an old password merely to "help migration complete".** If the snapshot has already been superseded by a new password, auth must respect the newer revision before granting access.

## 12. One Transaction Cannot Atomically Span Every Distributed Component

Suppose account credentials live in Database A while session revocation lives in Redis B and notifications live in Queue C:

~~~text
DB A commits new password
Redis B revocation update fails
Queue C already sent "password changed" email before commit
~~~

Without a shared transaction across systems, one update can succeed while another fails.

**Never assume distributed transactions are available or that every component commits atomically together.** Designs should minimize critical sources of truth and define safe behavior during unsynchronized states.

### Preferred Approaches

- Keep credentials and **authoritative security versions/revocation state** inside a single strong transactional boundary where possible.
- Caches/Redis can hold fast copies, yet must never serve as the sole decision source while lagging.
- Use a **transactional outbox** for post-commit security events/notifications.
- Consumers must be idempotent, replay-resistant, and never downgrade versions.
- High-privilege login paths require authoritative checks or equivalent consistency contracts.

If identity and session stores must be separated, specify strict protocols covering **update ordering, fencing, intermediate-state permissions, retries, and fail-closed behavior**.

## 13. Transactional Outbox and CDC: Events Are Not Immediate Auth Sources

A password change may need to emit events for:

- Session revocation caches.
- Audit/security monitoring.
- Email or push notifications.
- Regional caches.
- Risk engines and support tooling.

Never send notifications or publish messages **before** the credential transaction commits.

~~~mermaid
flowchart LR
    C["Change password"] --> T["Primary transaction"]
    T --> H["Credential + security version"]
    T --> O["Security outbox row"]
    T --> K["Commit"]
    K --> W["Outbox/CDC worker"]
    W --> Q["Event bus"]
    Q --> S["Session/cache projection"]
    Q --> N["Notification worker"]
    Q --> A["Audit pipeline"]
~~~

Logical flow: credentials, security versions, and outbox rows are persisted **in the same transaction** before commit; consumers act afterward.

### Outboxes Do Not Guarantee Strict Exactly-Once Delivery

Many systems provide **at-least-once delivery**: consumers can receive duplicate events after retries. Principles:

1. Use immutable **`event_id`** values and idempotency keys.
2. Use **credential/security versions** to discard stale events.
3. Never infer recency from event arrival time.
4. Provide retries/backoff, dead-letter queues, and safe replay support.
5. Never place plaintext passwords, hashes, salts, pepper, OTPs, or reset tokens in notification payloads.
6. Never let an un-updated event consumer authorize sessions if policy demands fresh state immediately.

### Out-of-Order Events

~~~text
Event v42: PASSWORD_CHANGED
Event v43: ACCOUNT_DISABLED

Consumer receives v43 before v42.

If consumer applies v42 and resets status=v42:
  Account could inadvertently appear active.
~~~

Projections need version-based updates:

~~~text
apply(event):
    if event.version <= locally_applied_version:
        ignore_or_reconcile()
    else:
        fetch_or_apply_authoritative_state_in_order()
~~~

Comparing event versions is meaningful only when versions are **monotonic, properly scoped, and semantically coherent**. If two state domains use independent counters, never use a single arbitrary number to order all state.

## 14. Credential Caches: Optimize Reads Without Caching Wrong Auth Rights

Some applications cache per-account password verifiers to reduce DB latency. This creates another copy of password hashes in RAM and an **independent stale window** alongside database replication.

~~~text
Primary:
  verifier revision 52 (new password)

Replica:
  verifier revision 51 (not yet replayed)

Auth service local cache:
  verifier revision 50 (TTL still valid)
~~~

If the app verifies against the cached hash and immediately issues a session, a password change may have to **propagate through multiple layers** before taking real effect.

### Risk Mitigation

- Prefer **not caching verifiers** on high-assurance login paths if caching is unnecessary.
- If cached, mandate **authoritative freshness validation** or a proven consistency protocol on every decision.
- Do not rely solely on short TTLs: even one login inside the TTL window can issue a long-lived token.
- When processing invalidation events, check versions; late/duplicate events must not restore older entries.
- If freshness cannot be verified, read a strong source or **fail closed**—never issue sessions from cache.
- Lock down cache access, prevent dumping/logging full password verifiers, and restrict retention/eviction.

### Account Status Caches Require Even More Care

Even without caching password hashes, a cache holding `account_disabled=false`, `MFA_enabled=false`, or a stale `session_epoch` can still cause wrong access grants.

**Security state has multiple parts; reading a fresh verifier from the primary while reading factor status from a stale cache is still insufficient.**

## 15. Failover: A Promoted Replica May Be Missing Data

A primary can lose connectivity or fail. The DB/cluster manager promotes another node as the new primary.

### Dangerous Scenario

~~~text
T0 Primary P and replica R both hold password version 71
T1 User changes password; P commits version 72 and returns SUCCESS
T2 R has not received or applied commit 72
T3 P fails completely
T4 R is promoted still holding version 71

If R becomes the authoritative auth source:
  old password at version 71 can work again.
~~~

This is a **lost acknowledged write** during failover—far more severe than temporary lag. Once a replica becomes primary, waiting for it to "catch up" can be meaningless if the old log source is gone.

### Questions to Clarify With Your DB Architecture

- Under what conditions does the primary **acknowledge commit**?
- How many nodes must receive/persist/apply the log?
- Which nodes are eligible for **promotion**?
- Can a node missing acknowledged commits be promoted?
- Is there **fencing** of the old leader before the new node accepts writes?
- What is the true RPO for password changes, revocations, and reset tokens?
- When too few nodes exist for durability/consistency guarantees, does the system **reject commits** or continue with weaker guarantees?
- Can backup/restore create an alternate timeline that drops revocation state?

"Turn on synchronous replication" is never a complete answer. Verify the exact DB policy, node counts, failover manager, commit mode, quorum, and disaster behavior.

### Security Goal Once a Password Is Revoked

If the requirement is **"once a password change succeeds, the old password can never log in again"**, infrastructure must guarantee acknowledged commits and safe promotion—or provide an independent validation mechanism proving lost state is not used.

If the topology cannot guarantee this, **document the risk and maintain a runbook**: pause password logins while state is unreconciled, revoke suspect sessions, and require reauthentication/password resets where needed.

**Never dismiss a lost commit by saying "replication will converge"** if the log containing that change is gone.

## 16. Split-Brain and Fencing: Only One Leader May Write

Another scenario:

~~~text
Region A:
  believes it is still primary
  accepts password change from user

Region B:
  believes A died
  promotes another node and accepts password reset

Two branches concurrently modify account credentials.
~~~

If the DB resolves conflicts via timestamp-based last-write-wins, a legitimate password reset by the account owner can be overwritten by stale data or an attacker's branch.

### Fencing Tokens and Leader Epochs

A common mechanism assigns a **monotonically increasing epoch/term** to the write-authorized primary:

~~~text
Leader A: epoch=12
Newly elected Leader B: epoch=13

Any write from A carrying epoch=12
  → storage or coordinator rejects because epoch=13 exists.
~~~

This illustrates the principle. To be truly safe, **the storage write path must check fencing**. An in-RAM flag in the application saying "A is no longer leader" fails if A is partitioned and still talks to storage.

Combine:

- Proper leader election.
- Storage/write-coordinator level fencing.
- Disallowing concurrent writes to the same account without a safe conflict-resolution protocol.
- Commit/term markers confirming durability at the authority.
- Procedures to rebuild/reconcile deposed nodes before letting them accept traffic again.

**Machine clocks are not a reliable security ordering.** Timestamps drift, lag, and fail to distinguish committed from uncommitted transactions. Never use "newer `updated_at`" as the sole resolution for password conflicts in multi-leader setups.

## 17. Multi-Region Authentication: Close to Users, Not Close to Truth

A global service may place auth nodes in multiple regions for fast logins. At least three designs exist:

| Model | Advantage | Risks / Requirements |
| --- | --- | --- |
| **Single authoritative write region** | Clear ordering of credential changes | Cross-region reads/writes add latency; needs DR |
| **Regional read replicas** | Lower latency for less sensitive data | Stale reads can break logins or accept old passwords |
| **Multi-primary/multi-leader** | Local writes in multiple regions | Conflicts and split-brain are especially hard for passwords/revocations |
| **Consensus/quorum store with strong reads** | Explicit consistency guarantees | Coordination cost, latency, and failure-mode tradeoffs |

For **password verifiers and revocations**, a single authoritative write path is generally easier to reason about and test than eventual multi-leader setups. If multi-region active-active is required, you must prove per-account ordering, consensus, linearizability, or version fencing is strong enough.

### Can We Shard by Account?

Yes. A system can route **each account to an authoritative shard/region**. Key rules:

- Each account has only one **write authority** at any given time.
- Signup/login/change/reset/recovery requests for an account must know its **authoritative owner**.
- Moving ownership to another region requires **fencing and migration protocols**.
- Aliases (email/username/phone) must resolve to the same account ID; never create two independent credential records.
- Lockout, revocation, and MFA state must stay within the same boundary or share equivalent consistency guarantees.

If the shard owner is unreachable, choose a **safe degraded mode**; never let an old read replica promote itself into an authority without proper promotion/fencing.

### Latency vs. Security

An extra round-trip to the primary can slow logins slightly, in exchange for avoiding full sessions issued from revoked data. Better optimizations include placement/networking, DB-supported read-consistency primitives, connection pooling, and scaling KDF capacity—rather than **trading freshness for wrong login grants**.

## 18. Password KDF Metadata Must Also Replicate Intact

A password verifier is not just a digest. To verify accurately, nodes need the exact **metadata bound to the record**:

| Component | If Replicated Incorrectly or Inconsistently |
| --- | --- |
| Algorithm/variant | Node picks Argon2id while record is bcrypt or PBKDF2 |
| Argon2id PHC v, `m/t/p` | Verification fails or KDF DoS if cost was tampered |
| bcrypt prefix/cost | Other nodes reject or misread legacy hashes |
| scrypt `N/r/p/dkLen` | Derived key mismatch |
| PBKDF2 PRF/iterations/dkLen | Wrong scheme or wrong CPU cost |
| Salt | Passwords no longer verify |
| Unicode input profile | Identical-looking passwords yield different bytes |
| Pepper key ID/scheme | Node uses wrong secret or fails open |
| Credential/security versions | Cannot detect stale reads or revoked state |

These fields must be **written and replicated within consistent transactions/snapshots**.

### Salt Is Not Secret; Pepper Is Secret

- **Salts** are typically stored with the verifier and replicated as public metadata, uniquely random per hash.
- **Pepper** is a secret managed outside the password DB—e.g., secret manager/KMS/HSM; DB replication must never automatically copy this secret to every node.

If regional auth nodes need pepper, establish authorization, versioning, and auditing. When a region cannot fetch a key, **never drop pepper** or fall back to SHA-256.

### Nodes Running Different Library Versions

A newer node may create Argon2id with a cost/format an older node cannot verify. Hence **verify-first, create-later** rollouts are also a replication issue:

1. Deploy read/verify capability for the new format to all required auth nodes.
2. Test input profiles, cost bounds, pepper keys, and encoded formats across regions.
3. Only then enable new hash creation and opportunistic rehashes.
4. Monitor rehash loops and policy drift.

Never edit prefixes or lower `m/t/p` inside an encoded hash to "maintain compatibility with old nodes"; altering metadata without recomputing the digest breaks verification.

## 19. Database Replication Widens Password Hash Exposure

With 1 primary and 5 replicas, an attacker gains more potential targets:

~~~text
Primary DB
  ├── Replica 1
  ├── Replica 2
  ├── Replica 3
  ├── Backup/snapshot
  └── Log shipping/CDC pipeline
~~~

Every copy can contain password verifiers sufficient for **offline** attacks if leaked. API rate limits do not stop an attacker from running dictionary attacks against a DB dump.

### Defense in Depth

1. **Proper password KDF**: Argon2id or scrypt/bcrypt/PBKDF2 per policy, at appropriate cost.
2. **Unique salts**, with format/version and parameters protected from tampering.
3. **Least privilege**: a read-only replica does not mean every service may read the entire credentials table.
4. **Encryption at rest and in transit** across primary, replicas, backups, and CDC workers.
5. **Secret separation**: pepper/keys in secret manager/KMS/HSM rather than inside the same DB dump.
6. **Access auditing** and alerts on unusual bulk reads/exports.
7. **Backup retention, off-site permissions, and data lifecycle**, including historical copies.
8. **Host/container hardening** to reduce risks of reading process memory or disk.
9. **Minimize unnecessary copies**; never replicate credential tables to analytics/warehouses without legitimate need and equivalent protection.
10. **Incident response** for replica/backup compromises, including forced resets, MFA, and notifications.

### "Read-Only Replica" Is Not Enough

Read-only only restricts **writes**; it does not stop data from being read or copied. A DB account holding `SELECT password_verifier` on a read replica can still dump all verifiers if compromised.

Enforce role-based access, network policies, encrypted connections, credential rotation, and tight sensitive-data scoping across every node.

### Account Deletion and Backup Retention

When a credential is deleted on the primary, replicas may apply the deletion later, and historical backups/snapshots can retain the record until retention expires. Never claim "erased from all copies" immediately after a primary `DELETE` without verifying archival workflows.

**Never treat replication as a secure-erase mechanism.** Data deletion, retention, backup lifecycles, and privacy require dedicated verified processes.

## 20. Availability vs. Consistency: When the Primary Is Unreachable

Suppose an auth service in region B loses connectivity to the primary in region A while still able to read replica B.

A seemingly tempting choice:

~~~text
if primary_is_unreachable:
    verify_password_against_local_replica()
    issue_full_session()
~~~

This is **fail-open consistency** if the replica can be stale and freshness is unproven. An attacker holding an old password can wait for or try to trigger an outage.

### Safer Strategies

| Situation | Response to Evaluate |
| --- | --- |
| Primary available | Read authoritative credential/security state |
| Replica behind commit fence | Wait up to deadline, primary fallback, or fail closed |
| Primary unreachable, replica freshness unproven | Do not issue full sessions from potentially stale verifiers |
| Already holds valid pre-outage session | Decide acceptance per revocation policy / threat model; never make tokens infinitely valid |
| Recovery/reset during outage | Usually pause sensitive ops if rights cannot be verified/committed |
| New cluster safely promoted | Route traffic to new leader after fencing and reconciliation |
| KMS/pepper unavailable | Never drop pepper to verify via weak path |

Some systems feature **leases/consistency certificates, consensus stores, or specialized distributed architectures** enabling strong reads during partial faults. Use them only when guarantees are proven; do not assume them for ordinary primary–replica DBs.

### Availability Must Never Win by Downgrading MFA

A login flow that cannot verify MFA due to a provider outage must likewise never grant access merely because the password matched. Stale replication and MFA outages are **two distinct failure modes**, governed by the same rule: never open a weaker path when a security control fails.

## 21. Backups, Disaster Recovery, and Restoring Auth Data

Restoring a database from an older backup can roll the system back to a state **prior to recent password changes/revocations**. This risk must be explicitly addressed in disaster recovery plans.

~~~text
Backup at 10:00:
  account.password_version = 3

10:05:
  user changes password due to secret leak → version 4
  old sessions revoked

10:10:
  primary fails, 10:00 backup restored
  version 3 reappears unless reconciled
~~~

For account security, this is not merely losing a few minutes of profile edits. **Revoked passwords or sessions can be revived.**

### Essential Runbook Steps

- Inventory restored backup timestamps and actual commit positions.
- Determine whether security changes acknowledged after that point may have been lost.
- Check independent outboxes/audit logs to identify lost credential changes; never treat them as secret backups to replay blindly.
- Confirm the old leader is fenced and no parallel writers remain.
- If password resets/revocations may be lost, consider **temporarily blocking affected auth, forcing resets/reauth, revoking sessions, or supervised reconciliation**.
- Never restore old password hashes from logs assuming they remain safe to accept.
- Verify consistency across credentials, MFA factors, session state, and reset tokens.
- Log audits and send notifications per incident policy.

### RPO for Credential Data

If an organization sets an RPO tolerating minutes of data loss for less sensitive data, that **does not automatically suit password changes/revocations**. Security data may require a separate durability/consistency tier.

RPO and RTO are operational targets; test DR in real drills to verify they are met rather than leaving numbers on paper.

## 22. Classifying Data: What Can Be Eventual vs. What Must Be Authoritative

A clean API design explicitly tags query sensitivity:

~~~text
AUTH_CRITICAL_READ:
  password verifier
  account disabled status
  MFA factor active/revoked
  credential / session versions
  reset token used/revoked state

EVENTUAL_READ_OK:
  avatar
  non-security preferences
  login analytics
  dashboard aggregates
~~~

This prevents an ORM/router from quietly routing every `SELECT` to a read replica.

### Example Service Structure

~~~text
IdentityRepository:
  read_profile_replica(account_id)

SecurityRepository:
  read_credential_authoritative(account_id)
  read_security_state_authoritative(account_id)
  change_password_authoritative_with_cas(...)
  consume_recovery_code_authoritative_atomic(...)
  revoke_sessions_authoritative(...)

AuditPublisher:
  process_outbox_idempotently(...)
~~~

**Method names express the contract**, yet are insufficient if the underlying connection pool still routes to replicas. Write integration tests proving read paths target the right node and uphold consistency guarantees.

### Routers Can Misroute Due to Configuration

Some frameworks route reads to replicas based on annotations or read-only transactions. If an auth handler accidentally sets `readOnly=true` and the ORM routes to a follower, stale verifiers can appear invisibly in code.

Test all paths:

- Web/mobile/API logins.
- MFA completion.
- Password change/reset.
- Admin disable/lock.
- Session refresh / token exchange.
- Account recovery / credential enrollment.
- Legacy login and password hash rehashes.
- Customer support endpoints.

Do not test only a single `/login` endpoint on one instance.

## 23. Pseudocode: AuthenticationRepository With Authoritative Boundaries

This Python-like pseudocode is not a runnable package. Its goal is highlighting **where consistency is required** without implementing a password KDF.

~~~python
from dataclasses import dataclass
from enum import Enum

class AuthResult(Enum):
    REJECTED = "rejected"
    PREAUTH = "preauth"
    ALLOWED = "allowed"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"

@dataclass(frozen=True)
class CredentialSnapshot:
    account_id: str
    verifier: str
    scheme: str
    input_profile: str
    verifier_revision: int
    secret_version: int

@dataclass(frozen=True)
class SecuritySnapshot:
    account_id: str
    secret_version: int
    factor_version: int
    session_epoch: int
    disabled: bool

def password_login(identifier, candidate, repositories, kdf, policy):
    # 1. Bounded admission and server-side account resolution.
    if not policy.global_and_source_admit(identifier):
        return AuthResult.REJECTED

    account_id = repositories.resolve_account(identifier)
    if not policy.account_admit_atomically(account_id):
        return AuthResult.REJECTED

    # 2. Do not read verifiers from eventual replicas.
    cred = repositories.security_authoritative.read_credential(account_id)
    if cred is None:
        return AuthResult.REJECTED

    # 3. Validate metadata/cost bounds prior to KDF.
    if not policy.scheme_and_cost_allowed(cred):
        return AuthResult.TEMPORARILY_UNAVAILABLE

    # 4. kdf.verify wraps vetted Argon2id/bcrypt/scrypt/PBKDF2 library.
    if not kdf.verify_using_record_profile(candidate, cred):
        return AuthResult.REJECTED

    # 5. Verification takes time; state may have changed.
    state = repositories.security_authoritative.read_security(account_id)
    if state.disabled or state.secret_version != cred.secret_version:
        return AuthResult.REJECTED

    # 6. MFA proceeds inside a pre-auth flow with bound factor version.
    # Never issue a full session solely because the password matched.
    repositories.session.start_limited_preauth(
        account_id=account_id,
        secret_version=cred.secret_version,
        factor_version=state.factor_version,
        session_epoch=state.session_epoch,
    )
    return AuthResult.PREAUTH

def complete_mfa(pending, proof, repositories, mfa_provider, policy):
    if not mfa_provider.verify_registered_factor(pending, proof):
        return AuthResult.REJECTED

    # Must hold strong consistency guarantees when issuing full sessions.
    state = repositories.security_authoritative.read_security(
        pending.account_id
    )
    if state.disabled:
        return AuthResult.REJECTED
    if state.secret_version != pending.secret_version:
        return AuthResult.REJECTED
    if state.factor_version != pending.factor_version:
        return AuthResult.REJECTED
    if state.session_epoch != pending.session_epoch:
        return AuthResult.REJECTED

    if not policy.assurance_sufficient(pending, proof, state):
        return AuthResult.REJECTED

    # Session/token validation must also handle post-issuance revocation.
    repositories.session.issue_full_session_with_versions(state)
    return AuthResult.ALLOWED
~~~

### Pseudocode Limitations

- It is **not** a complete cryptographic system; only an example of read boundaries.
- KDF adapters must use reviewed libraries, salts, and metadata—never single-round SHA-256.
- Reading security state right before issuance can still race with a subsequent password change; token usage requires session revocation checks.
- Pre-auth must not access regular APIs.
- MFA challenges/recovery codes need purpose, TTL, replay protection, and atomic consumption.
- If the authoritative store is unavailable, repositories must fail cleanly and **never fall back to stale replicas**.
- Account resolution/aliases must also prevent cross-account collisions and enumeration.
- Data or KDF backend errors must never be swallowed as password mismatch or success.
- Transaction isolation, retries, and network failures must be tested against the actual DB.

## 24. A Consistency Fence Pattern for Read Replicas

Where a DB supports reliable commit positions and replay visibility, a layer may be considered:

~~~text
read_security_with_minimum_revision(account_id, min_commit_position):
    if replica_has_applied(min_commit_position):
        result = replica.read(account_id)
        if read_snapshot_is_guaranteed_at_least(min_commit_position):
            return result

    return primary_or_strong_read(account_id)
~~~

**Crucial caveat:** `min_commit_position` must be trusted and fresh enough to protect the decision. For a fresh login by an attacker without a session from the password change, having no fence in the request cannot prove a replica is not stale.

A **consistency token from an earlier write** helps read-your-writes for that user, yet does not solve third-party logins on its own. Hence the simplest architecture is usually **authoritative reads for all password verifications** or a storage model with proven strong reads.

### Lag Metrics Are Not Per-Account Freshness Proofs

"Replica lag under 100 ms" is an aggregate metric and **does not prove** a read for a specific account sees a password-change commit. Lag can spike right after measurement, replication can partition, or a query snapshot may have started before the commit.

Never use an aggregate lag metric and arbitrary threshold to declare "if lag < 100 ms, stale passwords are fine".

## 25. Monitoring and Alerting for Auth + Replication

A platform must monitor both **replication health** and **authentication correctness**.

| Signal | Operational Value |
| --- | --- |
| Replica receive/write/replay lag | Distinguishes log arrival, persistence, and application |
| Primary commit latency | Detects wait times for durability/quorum |
| Leader epoch / promotion count | Tracks failovers, split-brain, and topology shifts |
| Lost/uncertain commit incidents | Checks for potential loss of acknowledged security writes |
| Authoritative read failure rate | Shows when auth fails closed due to missing strong reads |
| Auth rejections from version mismatch | Detects passwords changing during verification |
| Old credentials rejected after change | Regression/telemetry evidence without logging passwords |
| Credential CAS conflict rate | Detects rehash/change/reset races |
| Session revocation check failures | Detects unavailable or stale stores |
| Cache invalidation lag / event version skew | Checks whether projections lag or regress |
| Outbox backlog / DLQ depth | Shows stuck security notifications/audits/cache updates |
| KDF verify p50/p95/p99 | Tracks verification cost per scheme/cost band |
| KDF in-flight / memory pressure | Prevents CPU/RAM DoS under Argon2id/scrypt bursts |
| Account/source limiter outcomes | Detects password spraying / brute force |
| Suspicious logins post-recovery | Investigates post-reset account takeovers |
| Unauthorized DB replica access | Detects bulk verifier exports |

### Never Put Secrets in Metrics

- Never put plaintext passwords, raw hashes/PHCs, pepper, OTPs, or reset tokens into labels.
- Avoid account IDs, raw emails, or raw IPs as high-cardinality metric labels.
- Investigative audits may include `account_id` and `correlation_id` under strict ACLs, retention, and data minimization.
- Base alerts on system baselines and risk rather than copying lag/saturation thresholds from examples.

### A Useful Policy Alert

When read replicas lag or authoritative reads fail, monitoring should distinguish:

- **Login rejected for wrong password.**
- **Login unable to verify safely because consistency is unavailable.**

Client responses can return generic errors / retry guidance to avoid enumeration, while operations needs accurate triage rather than lumping everything into `BAD_PASSWORD`.

## 26. Replication Test Matrix for Credential Changes

Use a test environment capable of **injecting lag, failovers, and network faults**, using **synthetic** accounts and passwords.

| Scenario | Security Expectation |
| --- | --- |
| New account registered, replica un-updated | Authoritative login sees new account; no enumeration leak |
| Password change committed, replica still holds old hash | Old password **must not grant full session** |
| Password changed, immediate login with new password | Read-your-writes works or safe temporary handling |
| Password reset, replica lags several seconds | Old password rejected for issuing new tokens |
| MFA disabled/revoked, replica lags | Old factor not accepted |
| Account disabled, replica still shows active | Sessions not issued or usable per policy |
| Session revocation epoch raised, cache stale | Tokens/sessions rejected per revocation mechanism |
| Read replica outage | No fallback to stale snapshot lacking freshness proof |
| Primary outage | Never drop consistency/MFA; fail closed or safe promotion |
| Replica received log, not yet replayed | Never confuse receipt with read visibility |
| Query snapshot started before commit | Never used to certify current auth |
| Leader failover after acked password change | Never revives old password; or runbook triggers if RPO unguaranteed |
| Old leader keeps writing post-promotion | Fencing blocks stale writer |
| Two regions concurrently reset password | Secure serialization/conflict policy; no random last-write-wins |
| Stale rehash races with reset | CAS fails, never overwrites new password |
| Stale rehash races with change | No overwrite; session issuance respects `secret_version` |
| Duplicate outbox event | Idempotent consumer, no excess duplicate notifications |
| Out-of-order v43 then v42 | Projection never rolls security version backward |
| Missing outbox event | Login stays authoritative; retries/DLQ monitored |
| Delayed cache invalidation | No sessions issued from stale cached verifiers |
| Stale account aliases | No misrouting to wrong credential/account |
| Mixed bcrypt/Argon2id across replicas | No algorithm confusion; uses snapshot's format |
| Abnormal PHC cost replicated | Blocked pre-KDF; no RAM exhaustion |
| One region lacks pepper key | Fails closed, never bypasses pepper |
| Differing library versions across regions | Every node reads target format before creation |
| Password change commit response timeout | Idempotent reconciliation, no blind success message |
| DR backup restored from pre-reset | Detects lost security state and restricts access |
| DB replica compromised | ACLs, auditing, encryption, and incident runbook verified |
| Login credential stuffing across IPs | Per-account/source/global limiters and KDF budget hold |
| Recovery code used from two regions simultaneously | Atomic consume; at most one succeeds |
| Password reset token replayed on two nodes | Atomic single-use consumption |
| Notification event payload | Zero passwords/hashes/pepper/tokens in payload |
| Security logs/metrics | Zero plaintext or unnecessary verifiers |

### Most Critical Test Scenario

~~~text
Given:
  Primary account version=7, password=P0
  Replica version=7

When:
  Account owner changes to P1 and primary confirms commit version=8
  Intentionally block replica from applying version=8
  Send login with P0 to all auth nodes

Then:
  No node may issue a full session using P0.
  Login with P1 must follow the read-consistency contract.
  Replica lag must not cause policy downgrades.

And:
  Once replica catches up, all login paths agree on P1.
~~~

**Tests checking only for a UI error message are insufficient.** Verify directly that no privileged session/token is issued, including via mobile, legacy, or refresh APIs.

### Testing Failover With Lost Commits

~~~text
Given:
  Password change acknowledged by primary
  Replica does not yet contain the change

When:
  Simulate permanent primary loss and perform promotion

Then:
  System either proves no commit was lost per guarantee,
  or triggers safe mode / reconciliation;
  never quietly treats the old password as valid.
~~~

Never intentionally break production to practice these lessons. Use an **authorized chaos environment**, synthetic credentials, and explicit schedules.

## 27. Measuring Performance When Moving Auth Reads to Primary

A common objection: "If every login reads the primary, the database will overload." That is a valid capacity concern; measure it to optimize without sacrificing correctness.

Cost components of login:

~~~text
T_total =
  network hop
  + account lookup
  + credential read
  + password KDF verify
  + MFA/step-up
  + session issuance
  + auditing overhead
~~~

In many deployments, Argon2id/scrypt/bcrypt/PBKDF2 verification carries significant cost, so one credential read hitting the primary adds a network hop that is not necessarily the dominant share. Still, **never assume** that for every topology—benchmark it.

### Lower-Risk Optimizations

- Dedicate a primary connection pool for auth-critical reads with explicit quotas and connection management.
- Optimize indexes for canonical `account_id`/username lookups.
- Reduce redundant queries with clear transactional/snapshot reads rather than arbitrary stale caches.
- Isolate KDF computation into bounded worker pools managing memory budgets.
- Partition data by account alongside its authoritative shard.
- Optimize network placement between auth services and the primary.
- Use official DB read-consistency APIs if the provider supports and guarantees them.
- Offload analytics/profile reads to read replicas so primary capacity serves security writes/reads.

**Never reduce password KDF work factors merely to compensate for replica lag.** They address different problems: KDFs defend against offline guessing; replication consistency protects state and revocation.

## 28. Common Anti-Patterns

| Anti-Pattern | Why Dangerous | Remedy |
| --- | --- | --- |
| Reading password verifiers from eventual replicas to issue full sessions | Old passwords can remain valid | Authoritative / strongly consistent reads |
| Seeing replica lag <100 ms and trusting all credentials fresh | Aggregate metric does not prove snapshot freshness | Per-request guarantees or primary reads |
| Synchronous commit = all replicas replayed | Confuses receipt/durability with visibility | Verify DB/provider semantics |
| Reading hash from primary while reading factor status from stale cache | MFA / account revocation can be skipped | Consistent security state |
| Sending password-changed emails before commit | False notification on rollback | Transactional outbox post-commit |
| Updating rehashes without CAS | Overwrites newer resets/changes | Version-checked updates |
| Blindly running UPDATE when CAS fails | Defeats CAS's entire purpose | Discard rehash, reconcile |
| Bounding sessions solely by password cache TTL | Window remains to issue long-lived tokens | Authoritative validity checks |
| Multi-primary credentials using last-write-wins | Conflicts can resurrect old passwords | Consensus / single writer / fencing |
| Promoting a follower missing acknowledged commits | Loses password resets/revocations | Durability policy and DR runbooks |
| Unfenced deposed leaders | Split-brain and overwrites | Storage-level fencing/epochs |
| Relying on client-supplied commit fences | Attackers strip/forge fences | Server-controlled trusted state |
| Blindly applying out-of-order events | Security projections regress | Idempotency + version checks |
| Retrying password changes after timeout without reconciling | Duplicate side effects / overwrites | Request IDs, authoritative reconciliation |
| Replicating pepper inside the DB | One DB dump leaks both verifiers and pepper | Secret manager/KMS/HSM |
| Letting analytics consumers read credential tables | Expands blast radius | Least privilege and data minimization |
| Putting passwords/hashes in event payloads | Exposed in queues/logs | Omit secrets; use event metadata |
| Dropping pepper on KMS errors | Security downgrade | Fail closed |
| Treating read-only replicas as harmless | `SELECT` can export all verifiers | ACLs, encryption, auditing |
| Restoring old backups without revocation checks | Old passwords/sessions can revive | DR reconciliation and security response |
| Skipping rate limits because Argon2id is strong | Online brute force / DoS still occurs | Admission + KDF concurrency |
| Editing cost metadata in replicas to "upgrade" | Digest no longer matches | Rehash from verified password |
| Falling back to SHA-256 when a node lacks Argon2id | Algorithm downgrade | Phased rollout, fail closed |

## 29. Case Study Exercise

A platform runs two regions:

- **Region A:** primary DB and auth service A.
- **Region B:** asynchronous read replica and auth service B.
- New passwords use **Argon2id** with unique salts and benchmarked `m/t/p`.
- Older accounts still use **bcrypt/PBKDF2** on a legacy allowlist.
- Sessions are managed by a token service using session epochs.
- An event bus publishes `PASSWORD_CHANGED` for cache invalidation and emails.

A user discovers their password leaked and changes **P0** to **P1** in Region A. Replica B lags by 4 seconds.

### Question 1. Why could a P0 login on B succeed even though password hashing works properly?

**Hint:** B is reading the old verifier for P0. Argon2id/bcrypt accurately verifies against that old record, yet that record is no longer the authoritative credential.

### Question 2. If B's cache TTL is 2 seconds, does that eliminate the risk?

**Hint:** No. A single login during the stale window can issue a long-lived token. Source/freshness guarantees and session revocation policies are needed.

### Question 3. If B receives events after 4 seconds, can it rely on event-based cache invalidation to issue sessions immediately?

**Hint:** No. Events are asynchronous projections and are not guaranteed to arrive before login requests. Logins must rely on authoritative sources or sufficiently strong consistency guarantees.

### Question 4. If A commits P1 and loses WAL before B applies it, what must happen upon promoting B?

**Hint:** This is a lost acknowledged write. Durability/promotion guarantees are needed; if unproven, run reconciliation runbooks, temporarily restrict affected auth, and handle revocations/resets.

### Question 5. If B receives `PASSWORD_CHANGED` version=12 before version=11, what must it do?

**Hint:** Consumers must be idempotent, check versions, and never roll state backward to version 11.

### Question 6. Does changing P0 → P1 require revoking sessions?

**Hint:** Per service security policy. Where session revocation is required, update authoritative state consistently with the credential change and check it along the token usage path.

### Question 7. Login A is rehashing bcrypt P0 while the user changes their password to P1. How do you prevent overwrites?

**Hint:** CAS on credential revision and old verifier. If the revision changed, abort/skip the rehash—never run a blind `UPDATE`.

### Question 8. Is keeping pepper inside DB replicas reasonable?

**Hint:** No. Pepper must stay outside the DB, access-controlled via secret manager/KMS/HSM. Salts can live with hashes, whereas pepper is not a salt.

### Question 9. If B cannot reach the primary for several minutes, should it allow temporary password-only logins?

**Hint:** Never fail open automatically. When verifier/factor/revocation validity cannot be assured, do not issue full sessions; use safe outage handling or guaranteed promotions.

### Question 10. If routing all logins to the primary increases latency, how do you optimize?

**Hint:** Benchmark DB vs. KDF, optimize shards/pools/indexes/networking, apply rate limits/KDF semaphores, and consider official consistent reads; never use stale read replicas as security decision sources.

## 30. Self-Check Questions

**1. What is database replication?**  
Maintaining data copies across multiple nodes, typically for availability and read scaling, with consistency depending on the mechanism.

**2. How does replica lag affect password login?**  
It can return stale verifiers, letting replaced/revoked passwords remain accepted if trusted directly.

**3. Why is a correct password KDF insufficient to prevent stale logins?**  
The KDF only checks whether a candidate matches the **supplied verifier**; it does not know whether that verifier has been revoked.

**4. Does "synchronous" guarantee every replica query sees the commit?**  
Not automatically. Distinguish WAL receipt, persistence, and replay/visibility per provider.

**5. When should authoritative state be read?**  
During credential verification, MFA/recovery verification, and issuing/checking account/session permissions, unless an equivalent consistency guarantee exists.

**6. Does read-your-writes solve all attacker logins?**  
No. A fence tied to one client's prior write does not prove freshness for logins lacking that fence.

**7. Why is CAS needed for opportunistic rehash?**  
So a stale login never overwrites a newer password change or reset.

**8. What does an outbox provide?**  
Guarantees security events are persisted atomically with credential transactions and consumers run only post-commit, with retries/idempotency.

**9. Why can't post-commit notifications serve as current login checks?**  
Because notifications/event delivery are normally asynchronous and can lag or duplicate; auth needs authoritative state.

**10. How is failover dangerous for password resets?**  
A promoted replica missing acknowledged commits can resurrect old verifiers/passwords.

**11. What is split-brain?**  
Two nodes both believing they hold write authority, causing credential conflicts; requires proper election, fencing, and ordering.

**12. Can password hashes be leaked from a read-only replica?**  
Yes. `SELECT`/export privileges still allow dumping the DB if unguarded.

**13. Should pepper replicate alongside salts and hashes in the DB?**  
No. Pepper is an external secret; salts are typically public metadata.

**14. Does rate limiting stop offline guessing from a replica dump?**  
No. Attackers test candidates on their own hardware; KDFs, salts, and password policies are essential.

**15. Does an access token issued before a password change automatically expire when replicas catch up?**  
No. Explicit session revocation / version validation or policy-equivalent mechanisms are required.

**16. Can timestamp last-write-wins decide the latest password?**  
Do not rely on it as sufficient in multi-leader setups; clock skew and conflicts can lose security changes.

**17. Why test failover and replication lag rather than just normal APIs?**  
Because failures only manifest during stale-state windows, partitions, reordering, and promotions.

**18. Can raising Argon2id memory cost fix replica lag?**  
No. KDFs resist offline guessing; replication consistency protects state and revocation.

## Core Takeaways

**Database replication is a direct security concern for password hashing whenever copies can return stale authentication state.** An entirely valid Argon2id/bcrypt/scrypt/PBKDF2 verifier can still be a **revoked verifier**. For logins, password changes/resets, MFA, and session revocation, read or check **authoritative state**, understand exact sync/async/LSN/replay semantics, and **never issue full sessions from stale replicas or caches**. Use **CAS and versioning** to block concurrent rehashes from overwriting newer updates, **transactional outboxes** for post-commit events, **fencing** for failovers, and runbooks when restores or replication drop acknowledged changes. Replicas, backups, and CDC also increase the number of password hash copies to protect: keep using **unique salts, strong KDFs with proper work factors, external pepper, rate limiting, MFA, and session controls**. Credential data consistency and password unpredictability are **two complementary layers of defense**.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, pepper, and verifier upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login verification, MFA, throttling, account enumeration, and sessions.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session/token management and revocation.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, expiry, and replay prevention.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — pepper/key management and access control.
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html) — replication modes and trade-offs.
- [PostgreSQL — WAL Configuration](https://www.postgresql.org/docs/current/wal-configuration.html) — WAL, durability, and configuration options.
- [PostgreSQL — Replication Functions](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-REPLICATION) — functions for observing replication progress.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/) — consistency models, replication, transactions, and failover.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — memory-hard KDF and Argon2id parameters.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt and `N/r/p` parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC and metadata.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, authenticators, and account recovery.
