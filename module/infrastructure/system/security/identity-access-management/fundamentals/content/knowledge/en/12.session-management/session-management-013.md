# Session Store — Authenticated Session State Store

## 1. What Is a Session Store?

A user logs in on node A of an application. The next request is routed by a load balancer to node B. If login state resides solely in A's memory, B may not know the user authenticated or may read a different state from A.

A **session store** is where session state is stored and managed so the server can continue recognizing an authenticated context across multiple requests. This store may live in-process, in a database, in a shared storage system, or be provided by a framework. What requires design is not only storage placement, but also the semantics and consistency of create, read, update, expire, and revoke operations.

In an IAM platform, the session store connects authentication results with session management, MFA, account status, SSO, and auditing. It helps answer who owns a session, what purpose it was issued for, whether it remains valid, and whether it has been revoked. Having a session record does not by itself prove the user has permission to perform every operation; RBAC, ABAC, and the principle of least privilege still apply per current policy.

After this lesson, learners can:

- Distinguish session tokens, session records, account stores, and browser storage.
- Select data to store without introducing extra secrets into the session store.
- Design reads, activity updates, and revocations with concurrency control.
- Analyze trade-offs of local memory, relational databases, and Redis.
- Distinguish TTL, logical validity, caching, and durability of revocation decisions.
- Define behavior during session store failures, failover, or recovery from stale replicas/backups.

## 2. Distinguishing Tokens and Session State

### 2.1. Two Sides of a Session Using Opaque Tokens

```mermaid
flowchart LR
    A[Browser holds token in cookie] --> B[Application receives and validates token]
    B --> C[Derive lookup key or verify verifier]
    C --> D[Session store]
    D --> E[Session state, lifetime, and auth context]
    E --> F[Check account and permissions for request]
```

A token is the evidence presented by the client. A session record is the data the server uses to evaluate that evidence. The two are related, yet do not necessarily share the same representation or physical lifetime.

| Component | Role | Should Not Be Confused With |
|---|---|---|
| Session token | Secret allowing reference or proof of right to use session | An audit ID safe to expose in internal systems. |
| Session record | State, lifetime, and authentication context of the session | The entire profile and permanent permissions of the account. |
| Session store | Where operations on session state are enforced | Merely a data cache with no security impact. |
| Account/credential store | Manages identities, password verifiers, authenticators, and account status | A specific session on a single device. |
| Browser local/session storage | Client-side data storage mechanism | The authoritative backend authentication state store. |

### 2.2. Without a Valid Record, Never Auto-Create Access Privileges

In a server-side session design, an unfamiliar token or nonexistent record must never automatically become an authenticated session. If the application needs a new anonymous session, that session must be created with its own permissions and purpose.

Trusting a client-chosen session ID can cause loss of control over session issuance. The server must use proper generation and validation mechanisms of the framework or designed authentication component, rather than taking an input ID as a key and filling in the user ID from the request.

### 2.3. JWTs Do Not Make All State Disappear

An access token carrying self-contained claims can be verified without querying a session store on every request. However, if the system needs immediate revocation, session limits, account status checks, or refresh tokens with independent lifecycles, some form of state may still need to exist.

Do not call every system using JWTs completely stateless. Specify clearly what state is stored, who owns it, and how token consumers learn of revocation decisions.

## 3. What Should a Session Record Contain?

### 3.1. Core Data Groups

| Group | Illustrative Fields | Purpose |
|---|---|---|
| Internal identifiers | `session_ref`, `tenant_ref`, `subject_ref` | Distinguish sessions and subjects in the right namespace. |
| Secret lookup | `token_verifier` or equivalent structure | Verify tokens without necessarily storing raw tokens. |
| Lifecycle | `created_at`, `last_activity_at`, deadlines | Enforce timeouts and manage resources. |
| Status | `ACTIVE`, `REVOKED`, revocation reason | Decide whether to continue accepting the session. |
| Auth context | Methods used, authentication and MFA times | Evaluate freshness and evidence level of the session. |
| Purpose | `NORMAL`, `RECOVERY`, `STEP_UP` per design | Avoid using a restricted session like a full-privilege session. |
| Concurrency control | `record_version`, `auth_epoch` if applicable | Prevent overwrites and cross-check account status. |
| Correlation | Event and policy references | Investigate and explain decisions. |

This is a reference model, not a mandatory schema. Store only fields needed for defined behavior. Auxiliary data such as device name, IP, or user-agent must be evaluated for reliability, size, and identity-linking capability.

### 3.2. Data That Should Not Enter the Session Store

Do not store plaintext passwords, OTPs, TOTP seeds, recovery codes, or full login requests. The session store does not need those secrets merely to know a session completed authentication.

Do not serialize entire user entities and related object graphs. Doing so increases storage size, sensitive data exposure, deserialization risk, and coupling across application versions.

If storing access/refresh tokens is needed for a backend-for-frontend architecture, that is a clearly scoped secret-management decision. Do not treat sitting inside a "session" as a reason to skip encryption, read permissions, and corresponding lifecycles.

### 3.3. Roles Stored in Sessions Can Go Stale

A role snapshot reduces lookups, yet can continue permitting revoked privileges. Choose an update strategy, permission version checks, or reading policy at the authoritative source according to risk level.

An account's `auth_epoch` is also only effective if session-accepting components actually compare it against the current value. Storing a version column without checking it does not create a global logout mechanism.

## 4. Protecting Tokens and Verifiers

### 4.1. Session Tokens Are Reusable Secrets

If a cookie contains a session's bearer token, someone obtaining that value can attempt to use it without re-entering a password. High entropy prevents guessing the value; it does not protect a token read directly from logs or a data store.

[OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#server-side-session-token-storage) describes storing a one-way verifier to mitigate the impact of read-only session store exposure. This approach does not protect against a stolen cookie, modified records, or compromise of the application itself. Protection boundaries must be kept distinct when evaluating a design.

### 4.2. Two Illustrative Lookup Designs

| Design | Client Holds | Server Stores | Key Conditions |
|---|---|---|---|
| Hash token as lookup key | Sufficiently long random token | Hash of token and session record | Never accept the hash in place of the token at APIs. |
| Separate ID and secret | Lookup ID plus independent random secret | ID, verifier of secret, and session record | Lookup ID alone does not prove right to use session. |

A design example may use a 32-byte random secret from a CSPRNG, i.e., 256 bits, encoded suitably for cookie transport. This is an illustrative choice; security still depends on generation, transport, storage, and verification.

With high-entropy random secrets, an appropriate cryptographic hash function can be used to create the verifier. Do not extrapolate this to weak user-chosen passwords, which require different storage KDFs. If using HMAC, key management and plans for key exposure or rotation are needed.

### 4.3. Context Binding and Avoiding Leaks

Token format, normalization, and hashing must be consistent. If including tenant or domain separation in the hashed message, use unambiguous encoding. In the separate ID/secret model, verify the secret using an appropriate comparison mechanism and take the subject from the verified record.

Do not use raw tokens as `session_ref` in audits or metric labels. Verifiers also need not appear in logs. If the verifier is the session store key, readers of the store can see that key; API design must always require the original evidence, never accepting internal keys as equivalent credentials.

Cookies carrying secrets need protective attributes and appropriate scope, alongside a protected transport channel. Cookie protection and session store protection complement each other; neither can be replaced merely by database encryption.

## 5. Choosing Storage and Understanding Trade-Offs

| Option | Advantages | Risks or Responsibilities to Address |
|---|---|---|
| In-process memory | Simple, fast access | Lost on restart, not automatically shared across nodes. |
| Memory with sticky sessions | Reduces session movement across nodes in normal flow | Does not replace sharing or recovery when a node dies. |
| Relational database | Transactions, queries, and data constraints | Latency, activity write volume, and managing expired data. |
| Shared in-memory store like Redis | Suited for fast access and TTL | Needs atomicity, memory bounds, persistence, and failover behavior. |
| Primary source with cache | Can reduce read load | Cache may accept stale state after revocation. |
| Dedicated session management service | Centralizes policies and operations | Adds network dependency, operational overhead, and trust boundaries. |

Do not choose technology merely because "sessions need to be fast." One must know requirements for revocation latency, acceptable data loss, scale, tenant partitioning, and impact if all sessions are lost.

For a small system, the framework and built-in storage may already suffice. For a multi-node system, verify the exact repository in use; do not assume sessions are shared simply because nodes read the same account database.

## 6. Operations Needing Explicit Contracts

### 6.1. Creating and Reading Sessions

| Operation | Guarantees to Define |
|---|---|
| `create` | ID/secret generated by authorized source; no overwriting colliding sessions contrary to design. |
| `lookup` | Separate not-found from store-unavailable; bind right context. |
| `touch` | Update activity only while session remains valid; never revive old sessions. |
| `revoke` | After success confirmation, consumers learn decision within chosen bounds. |
| `rotate` | Manage relationship between new and old tokens, including concurrent requests. |
| `listBySubject` | Show only sessions of the right subject and tenant; understand index freshness. |
| `revokeAll` | Cover existing sessions and concurrent session creation as defined. |
| `cleanup` | Purge no-longer-needed data without replacing logical validity checks. |

Creating a session record must finish durably enough per the model before returning a success cookie. If the cookie is returned before the record is written, the next request may fail; if the system accepts client data back to "recover," it can open an authentication bypass.

### 6.2. Touch Is Not Overwriting the Entire Snapshot

Suppose request A reads session version 5. Meanwhile, request B logs out and revokes the session. If A writes back the entire version 5 snapshot to update the timestamp, it can inadvertently write `ACTIVE` back.

```text
wrong:
    read session -> modify lastActivity -> overwrite entire object

must ensure:
    check status and version at update operation
    modify only permitted fields
    never recreate if session is missing or no longer valid
```

The operation must check the old deadline before extending idle. Do not set `last_activity_at = now` first and evaluate whether the session expired afterward.

### 6.3. Illustrative Repository Contract in Java 17

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

public interface SessionStore {
    record Snapshot(
            UUID sessionRef,
            String tenantRef,
            String subjectRef,
            long version,
            Instant idleDeadline,
            Instant absoluteDeadline,
            boolean revoked) {
    }

    enum TouchResult {
        UPDATED,
        VERSION_CONFLICT,
        INACTIVE
    }

    // Optional.empty() solely represents absence of a record per contract.
    Optional<Snapshot> findByVerifier(String verifier)
            throws StoreUnavailableException;

    // Check existence, version, revocation, and deadlines in the same operation.
    // Must not recreate missing records; must not extend absoluteDeadline.
    TouchResult touchIfActive(
            String verifier,
            long expectedVersion,
            Instant requestTime,
            Duration idleWindow) throws StoreUnavailableException;

    // Effect is bound to verified subject and tenant.
    void revoke(
            UUID sessionRef,
            String tenantRef,
            String subjectRef) throws StoreUnavailableException;

    final class StoreUnavailableException extends Exception {
        public StoreUnavailableException() {
            super("Session store unavailable");
        }
    }
}
```

This is a partial contract, not a complete session manager implementation. Snapshot data must be validated for schema and value ranges on read; time parameters must come from trusted server and policy sources. Clients must never pass internal verifiers, subjects, or versions and automatically be recognized as session owners.

`VERSION_CONFLICT` requires re-reading or bounded policy handling. It is not a successful authentication result. `StoreUnavailableException` must also never be turned into `Optional.empty()` and then used to auto-create a new authenticated session.

The service layer still needs to check timeouts, account status, session purpose, MFA freshness, and request permissions. A successful `touch` only guarantees what the update contract defines, not the entire authorization decision.

## 7. Timeouts and TTL in the Session Store

### 7.1. Logical Validity vs. Data Retention Time

A record still existing does not guarantee it is still valid. The session may have hit idle expiration, hit its hard limit, been revoked, or no longer meet account status. The access path must evaluate those conditions, not merely check key existence.

In a model with two deadlines:

```text
idleDeadline = lastQualifiedActivityAt + idleTimeout
absoluteDeadline = sessionStartedAt + absoluteTimeout
effectiveDeadline = min(idleDeadline, absoluteDeadline)

now >= effectiveDeadline -> reject session
```

TTL helps clean up data and can assist time-limit enforcement, yet must align with defined deadlines. Always resetting TTL to the full idle window can keep data or privileges past the absolute limit if that limit is not checked.

Do not treat modifying any arbitrary field as user activity. Metadata updates, polling, or background operations must follow the chosen activity definition. If the framework automatically touches every request, coordinate that mechanism with business policy.

### 7.2. Writing Records and Lifetimes Must Be Consistent

A sequence of "write session then set TTL" as two independent operations can leave a record with no expiration if the process crashes midway. Choose commands or transactions that create both state and expiration conditions atomically as designed.

With Redis, the [EXPIRE documentation](https://redis.io/docs/latest/commands/expire/) notes that overwriting a key's contents with commands like `SET` can clear its expiration; updating hash fields with `HSET` preserves existing expiration. Therefore, verify the exact commands and options the client/framework actually uses, rather than assuming every update preserves TTL.

Preserving the old TTL is also not necessarily right when valid activity needs to extend idle. Updaters must compute remaining time, check state, and adjust expiration per contract. Do not fix lost TTLs by unconditionally extending every key.

### 7.3. Auxiliary Data and Session Indexes

An index `subject -> session_refs` supports device management screens and finding sessions to revoke. When a session record expires, the index may retain stale entries; when index creation fails, it may miss new sessions.

If an index is designed with eventual consistency, treat it as a bounded lookup tool. Never use it as sole proof that all sessions were revoked. Reconciliation, orphan cleanup, or another control source may be needed for global revocation decisions.

Data store expiration events should also not be treated as durable security logs unless that mechanism carries corresponding guarantees. Emit audits for critical actions via dedicated paths rather than solely listening for keys disappearing.

## 8. Logout, Rotation, and Global Revocation

### 8.1. Logging Out a Single Session

A design may delete an allowlist record or mark it revoked. One must know how caches, replicas, and session checkers receive the change. Deleting browser cookies is only part of the logout experience.

Revocation commands must be bound to the verified subject and tenant. A user being allowed to log out of their own session does not mean they can revoke an arbitrary session by guessing `session_ref`.

Logout operations should be idempotent: re-sending the request must not create a new session or bring an old session back to active. Also do not report guaranteed system-wide revocation if only a local copy was successfully deleted.

### 8.2. Token Rotation

When rotating tokens, define whether to keep a single logical session and original deadlines or create a new session from fresh authentication. Rotating secrets to protect a session does not inherently restart authentication timestamps or session age.

If granting the old token a handoff window, it can still be used during that window under selected conditions. If there is no handoff window, in-flight requests using the old token may be rejected. Concurrent requests, out-of-order responses, and old cookies overwriting new cookies must be handled explicitly.

Creating the new token and invalidating the old token must use appropriate storage guarantees. Two independent operations can leave both active or leave the user without a valid session after a mid-step failure.

### 8.3. Global Logout and `auth_epoch`

One model stores an authentication version on the account and records that version on each session:

```text
Account: auth_epoch=12
Session A: auth_epoch=12
Session B: auth_epoch=12

Global logout:
    increment account's auth_epoch to 13

Session check:
    session's epoch must match account's current epoch
```

This model can assist invalidating old sessions without waiting to delete every individual record. However, the account version must be read with appropriate freshness, and every session-accepting point must enforce the check. Stale epoch caches can widen the session acceptance window.

Logins concurrent with global logout must be handled. A session issued from evidence prior to the revocation decision may need to be rejected even if written later. Issuance flows and the version used for a session must follow defined ordering policies, rather than grabbing the new epoch to stamp onto any old authentication request.

`auth_epoch` is an application design pattern, not a standard claim automatically understood by every SSO provider or resource server. It also does not automatically revoke OAuth tokens, IdP sessions, or workload credentials unless those systems are integrated with this mechanism.

## 9. Caches, Replicas, and Failover

### 9.1. Fast Reads Can Accept Stale State

If node B caches an `ACTIVE` session while node A revoked it at the primary source, B can continue allowing access until the cache updates or expires. Determine whether this window is acceptable for each operation type.

Message-based invalidation reduces latency yet does not guarantee every node received it. Short cache TTLs, versions, or primary-source checks for sensitive actions may be needed. Do not use having published a message as proof all enforcement points have applied it.

Reading from replicas can also observe stale data after an update or revocation. Repository contracts must specify read sources and freshness guarantees, rather than merely declaring `find()` and letting clients pick random nodes.

### 9.2. Atomicity Differs from Durability Across Failover

An atomic operation on the current node resolves interleaving among commands within that scope. It does not by itself prove the decision was persisted durably or will appear on a node promoted after failure.

[Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) uses asynchronous replication by default. Documentation also explains that waiting for replica acknowledgments with `WAIT` does not turn a Redis setup into a strongly consistent system and write-loss scenarios during failover still exist.

Consequences for the session store must be evaluated specifically:

| Lost or Stale Data | Potential Consequence |
|---|---|
| Loss of new session record | User must reauthenticate or receives session error. |
| Loss of session revocation/deletion | Old record may reappear and be accepted without extra controls. |
| Loss of most recent activity timestamp | Session may expire early based on stale timestamp. |
| Loss of epoch or policy change | No-longer-eligible session may pass checks using stale state. |

Do not equate "has replicas" with "never loses revocation decisions." Choose configurations and data sources per desired guarantees, measure failure behavior, and define how to restrict access when sufficiently fresh state is unknown.

### 9.3. Restoring from Backup Must Not Unintentionally Revive Sessions

A backup may contain sessions from before logout or an incident. Reloading a backup and immediately accepting every session inside it can restore revoked access rights.

Recovery plans must specify whether to invalidate all restored sessions, rely on a reliably preserved current generation/epoch, or apply another reconciliation mechanism. The source used to distinguish old sessions must also be protected and carry necessary consistency.

Never reconstruct authenticated sessions from login history or account stores when session records are lost. Data showing "previously logged in" does not prove a presented token is still authorized for access.

### 9.4. Allowlists and Denylists Fail Differently

In an allowlist model, a missing record usually leads to rejecting the session. In a denylist model for self-contained tokens, a missing revocation record can leave the token accepted if other checks pass.

Thus, the same data-loss event or cache failure can produce different security outcomes. Identify whether the store holds valid privileges or revoked exceptions, then choose appropriate failure behavior.

## 10. Security and Resource Limits

### 10.1. Store Access Permissions

Only necessary services may read or write session records. Separate support permissions to look up devices from permissions to read secrets or modify authentication state. Protect network paths, store client authentication, transport, backups, and data at rest according to risk model.

Do not share one store admin account across all applications. If multiple tenants or environments share infrastructure, namespaces and access controls must prevent misreads or cross-writes. Key prefixes alone are not a complete authorization mechanism.

Full-key scans, dump exports, and diagnostic tool access must also be controlled. One-way verifiers mitigate certain data-read impacts, yet session info, subjects, and activity remain sensitive.

### 10.2. Schemas and Serialization

Use bounded schemas, explicit data types, and versioning to manage upgrades. When encountering a malformed record, never default to admin roles, future deadlines, or authenticated status.

Avoid arbitrary object deserialization from influenceable data. Parse only defined fields, bound sizes, and verify integrity or data provenance per design. Encryption at rest does not protect against all decoding bugs or record tampering.

Upgrading multiple application versions requires defined read/write compatibility. An old node must not rewrite a record and strip revocation or version fields newly added by a newer node.

### 10.3. Memory, Eviction, and Session Counts

The session store needs limits on total capacity, record size, and session counts per policy. An application can inadvertently create sessions for every anonymous request or static asset, increasing load without matching authentication needs.

If the store uses eviction, losing a valid session can force users to log in again. Never handle eviction by allowing tokens without records to proceed. Monitor and select operational configurations suited to the store's role.

Per-account session count limits also require consistent operations. Two concurrent logins must not exceed policy merely because both read a low current count, if that limit is a mandatory requirement.

## 11. Operational Monitoring and Auditing

Track read/write latency and errors, version conflicts, cache hits, evictions, capacity, anomalous TTLs, replication lag, and revocation outcomes. Metrics must answer a specific question: is the system slow, losing state, or accepting stale data?

Separate the following outcomes in internal observability:

- No session record per contract.
- Record exists but expired or revoked.
- Data store unavailable.
- Malformed schema or failed context validation.
- Insufficient business permissions despite valid session.

Clients do not necessarily need all internal details, yet operations must distinguish them to avoid misdiagnosis. For example, a spike in store errors should not be reported as a wave of users logging themselves out.

Audits can log session creation, token rotation, revocation, and critical state changes using non-privilege-granting `session_ref`. Never log raw tokens or verifiers. If durable revocation proof is needed, choose an appropriate audit pipeline rather than relying on Redis client debug logs.

Metrics should have bounded labels such as operation, outcome, and deployment region. Do not use tokens, session IDs, emails, or subject IDs as unbounded labels.

## 12. End-to-End Scenario: Three Nodes and One Logout

An application has three nodes A, B, C; the session store uses one primary, one replica, and local caches. A user logs in on A and then selects logout on B.

| Milestone | Scenario | Design Question to Resolve |
|---|---|---|
| T0 | A creates session and returns cookie | Were the record and deadlines persisted at the right guarantee level? |
| T1 | C reads and caches active session | How long is cache held and how does it participate in revocation? |
| T2 | B revokes at primary | What scope does the response returned to the user guarantee? |
| T3 | C receives request carrying old token | Does it reject within the defined consistency window? |
| T4 | Primary fails before revocation decision fully propagates | Can the promoted node hold stale state? |
| T5 | System recovers | What condition prevents old sessions from reactivating on their own? |

Testing only the happy path can lead the development team to conclude logout worked because the next request on B was denied. Yet C and post-failover state reveal the true guarantee scope.

A design accepting brief latency must state clear bounds and how they are measured. A design requiring tighter revocation for privileged actions must have a corresponding verification source and consistency strategy; it cannot be achieved merely by renaming a method `revokeImmediately()`.

## 13. Scenarios to Verify During Implementation

| Scenario | Expected Outcome |
| --- | --- |
| Requests traverse different nodes | Correctly recognizes the same session and policy. |
| Client sends self-crafted token or only lookup ID | Not treated as an authenticated session. |
| Cookie and tenant mismatch context | Does not read or authorize from another tenant's record. |
| Record past deadline yet uncleaned | Request rejected per logical time. |
| Touch concurrent with logout | Does not restore active state. |
| Two requests update activity out of order | Does not move milestone backward or exceed absolute deadline. |
| Writing record succeeds yet setting expiration fails | Does not leave session valid outside policy. |
| Overwriting data with command that clears TTL | Detected or prevented by adapter and appropriate checks. |
| Rotation has requests using old token | Behavior matches defined handoff rules. |
| Global logout concurrent with login | Issued session obeys proper basis and version. |
| Per-account index missing or over-populated | Does not claim complete revocation based solely on faulty index. |
| Cache or replica has not received new decision | Inconsistency window is bounded and observed. |
| Failover after revocation | Selected guarantees verified by actual behavior. |
| Reloading stale snapshot | Does not auto-reaccept excluded sessions contrary to design. |
| Session store disconnects | Does not default to allowing or auto-creating authenticated sessions. |
| Logging, error dumps, and tracing enabled | No tokens, verifiers, or other credential data appear. |
| Multi-version application upgrade | Does not lose state fields or degrade checks. |

Scenarios can use simulated tokens, controllable clocks, and fault-injection tools in test environments. Never place real user session credentials in illustrative data or public reports.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Storing sessions only in memory while assuming nodes share | Inconsistent login behavior | Verify actual repository and topology. |
| Treating session store as an ignorable cache | Privileges granted when state is missing | Define it as an architectural decision source. |
| Storing raw tokens in every key/log | Data read access enables replay | Minimize secret copies and use verifiers when appropriate. |
| Touching by overwriting stale snapshot | Can revive revoked sessions | Use conditional updates and versions. |
| Sliding TTL with no hard limit | Sessions live past intent | Check original deadlines and remaining lifetime. |
| Reading replicas for immediate revocation without latency check | Accepts stale state | Choose read sources per required guarantees. |
| Assuming replication or wait commands eliminate all write loss | Misjudges old-session revival risk | Distinguish atomicity, durability, and failover consistency. |
| Backing up sessions and reloading as normal data | Can restore revoked privileges | Have recovery policies and session generation checks. |
| Using role snapshots indefinitely | Revoked permissions stay usable | Check policy or permission versions. |

## 15. Design Exercise

A learning platform runs on four nodes and has a privileged admin portal. Sessions use opaque cookies, with idle timeout, hard limits, a device-listing screen, and global logout. The team plans to use Redis alongside local caches to reduce latency.

Propose the session record, how lookup keys are created, the source for checking account status, and contracts for `touch`, `revoke`, and `revokeAll`. Clarify which data is authoritative, which is merely index or cache, and which secrets must not be logged.

Next, describe behavior when the primary fails right after logout, a cache holds stale state, and the system restores from a pre-incident snapshot. The design must explain what evidence suffices to state a session is blocked within the chosen scope, rather than merely listing storage technologies.
