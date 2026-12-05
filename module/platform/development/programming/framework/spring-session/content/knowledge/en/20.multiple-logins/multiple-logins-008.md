# Concurrent Logins and Enforcement Guarantees Across Multiple Nodes

Spring Security provides a mechanism to limit login session counts via `maximumSessions` and `SessionRegistry`. When combined with Spring Session, `SpringSessionBackedSessionRegistry` can look up sessions by principal in a shared Redis or JDBC store. This lets multiple instances see each other's session state, yet the "count existing sessions then register a new session" operation remains a read-then-write sequence that can execute concurrently on multiple nodes.

If two logins for the same principal arrive at two instances almost simultaneously, both may read available capacity before either new session is written to the repository. Therefore, `maximumSessions(1)` is useful for standard session policies, but does not automatically create a cluster-wide atomic guarantee. When business rules require a hard limit, a centralized coordination point with an atomic per-principal admission operation is needed, along with synchronization rules tied to the Spring Session lifecycle.

## 1. Defining precisely what limit must be guaranteed

Before designing, define what "active session count" means. It could count:
- Logged-in sessions still within their idle timeout.
- Sessions granted an admission slot and not yet revoked.
- Sessions able to execute protected requests at check time.
- Connected devices, including WebSockets, if the product counts them under the same limit.

These definitions are not completely identical. A session record may remain in Redis/JDBC after logical expiration; a device may keep a socket open after logout until the close event is processed; an admission reservation may temporarily exist before the session is successfully saved.

A clear invariant can be:

```text
For every principal P:
The number of ACTIVE admission slots for P does not exceed MAX_SESSIONS(P).
```

If the goal is to limit the number of sessions actually permitted access, every request must verify that the session ID still holds an ACTIVE slot. When replacing an old session with a new one, the old slot must be revoked via a mechanism observable by all nodes before continuing to allow requests from that session.

Do not use the phrase "absolute guarantee" without also specifying behavior when the datastore loses connectivity, fails over, events are delayed, and the application cannot verify admission state.

## 2. Why is maximumSessions not yet an atomic operation?

Common Spring Security configuration:

```java
http.sessionManagement(session -> session
        .maximumSessions(1)
        .maxSessionsPreventsLogin(true)
        .sessionRegistry(sessionRegistry));
```

On login, the concurrency control mechanism typically needs to:
1. Obtain the authenticated principal.
2. Query the principal's current sessions.
3. Compare session count against the limit.
4. Reject the new login or mark an old session expired.
5. Register or save the new session.

This is check-then-update logic. If two requests both execute step 2 before either completes steps 4–5, both may observe the same stale state.

Example with a one-session limit:

```mermaid
sequenceDiagram
    participant A as Node A
    participant B as Node B
    participant R as Shared session repository
    A->>R: Find sessions for user-42
    B->>R: Find sessions for user-42
    R-->>A: 0 sessions
    R-->>B: 0 sessions
    A->>R: Save session A
    B->>R: Save session B
    Note over A,B: Both passed the check
```

A shared repository lets two nodes read the same data, but does not automatically combine lookup and registration into an atomic transaction. This is a check-then-act race condition.

## 3. Role and limitations of SpringSessionBackedSessionRegistry

`SpringSessionBackedSessionRegistry` connects Spring Security's `SessionRegistry` with `FindByIndexNameSessionRepository`. It supports finding sessions by principal index, enabling node A to see sessions created by node B.

To use it, the repository must support principal indexing, for example:
- `RedisIndexedSessionRepository`.
- `JdbcIndexedSessionRepository`.
- Another indexed repository implementing the required contract.

A repository that only stores sessions by ID without a principal index is insufficient for this registry to query sessions by user. The principal name must remain stable across logins and all instances must use the same indexing scheme.

A repository-backed registry solves the per-JVM local-state problem. It does not automatically add a distributed lock, a transaction spanning the entire login, or an atomic compare-and-set on session counts. Therefore, it is a necessary foundation for shared concurrency control, but not yet a hard-limit coordinator under concurrent load.

## 4. Things that do not create cluster-wide guarantees

Several measures are often mistaken as sufficient:

| Measure | Why it is insufficient |
|---|---|
| Sharing Redis or JDBC | Sharing a datastore does not mean read/write sequences are atomic |
| Sticky sessions at the load balancer | Two devices or login requests can still hit two different nodes |
| `synchronized` in Java | Only locks threads within one JVM, not other nodes |
| `SessionRegistryImpl` | Registry keeps a local map per instance |
| Merely increasing cleanup frequency | Cleanup purges old data; it does not serialize admission |
| Relying on logout/expire events | Events may arrive late or be processed after a new login decision |
| Reading session count then inserting | Still races if two transactions read before either inserts |

A coordination mechanism with a shared synchronization point used by all nodes and invoked by every login path is required.

## 5. Centralized admission-control model

Admission-control is the component that decides whether a principal can be granted another session. It accepts the principal, new session ID, limit, and expiration info; then it executes an atomic operation on the coordination store.

A conceptual interface:

```java
public interface LoginAdmissionService {

    AdmissionResult admit(
            String principalKey,
            String sessionId,
            int maximumSessions,
            Instant expiresAt);

    void revoke(String principalKey, String sessionId);

    boolean isActive(String principalKey, String sessionId);

    void refresh(
            String principalKey,
            String sessionId,
            Instant newExpiresAt);
}
```

`AdmissionResult` can represent accepted, limit exceeded, old session replaced, or coordination error. The interface is a design example; the application must implement it on a datastore with suitable atomic semantics.

Crucially, every instance must call the same admission service. Do not let some login paths use local `maximumSessions` while OAuth2, remember-me, or other API login paths bypass admission-control.

## 6. Designing admission tables in a relational database

With a relational database, you can store a lock row per principal and session slots. Conceptual schema example:

```sql
CREATE TABLE LOGIN_ADMISSION_GUARD (
    PRINCIPAL_KEY VARCHAR(200) PRIMARY KEY,
    UPDATED_AT TIMESTAMP NOT NULL
);

CREATE TABLE LOGIN_ADMISSION_SLOT (
    PRINCIPAL_KEY VARCHAR(200) NOT NULL,
    SLOT_NO SMALLINT NOT NULL,
    SESSION_ID VARCHAR(256) NOT NULL,
    STATE VARCHAR(16) NOT NULL,
    EXPIRES_AT TIMESTAMP NOT NULL,
    UPDATED_AT TIMESTAMP NOT NULL,
    PRIMARY KEY (PRINCIPAL_KEY, SLOT_NO),
    UNIQUE (SESSION_ID),
    FOREIGN KEY (PRINCIPAL_KEY)
        REFERENCES LOGIN_ADMISSION_GUARD(PRINCIPAL_KEY)
);

CREATE INDEX IDX_LOGIN_ADMISSION_EXPIRY
    ON LOGIN_ADMISSION_SLOT (EXPIRES_AT);
```

Each principal has a guard row to serialize decisions. Each slot represents a permitted session. With a limit of N, the system grants no more than N slots for that principal.

The schema must adjust timestamp types, key lengths, and syntax per DBMS. If a session ID could appear across multiple environments or tenants, the unique key should include namespace or tenant key to prevent collisions.

## 7. Granting a slot in a locked transaction

An admission transaction can execute in the following sequence:

1. Create the guard row if it does not exist.
2. Lock the principal's guard row with `SELECT ... FOR UPDATE`.
3. Delete or release expired slots according to database time.
4. Check whether this session ID already holds a slot so the operation is idempotent.
5. Count remaining valid ACTIVE slots.
6. If the slot count is below the limit, grant an open slot and commit.
7. If the limit is reached, reject or revoke a selected slot per policy.
8. Write an audit/outbox record in the same transaction if events must be emitted.

Illustrative SQL for the locking step:

```sql
INSERT INTO LOGIN_ADMISSION_GUARD (PRINCIPAL_KEY, UPDATED_AT)
VALUES (:principal, CURRENT_TIMESTAMP)
ON CONFLICT (PRINCIPAL_KEY) DO NOTHING;

SELECT PRINCIPAL_KEY
FROM LOGIN_ADMISSION_GUARD
WHERE PRINCIPAL_KEY = :principal
FOR UPDATE;
```

`ON CONFLICT` is PostgreSQL syntax; other DBMSs may require an equivalent upsert statement. Once the guard row is locked, other transactions handling the same principal must wait. Different principals can still be processed in parallel.

If N pre-created slots exist per principal, the transaction can lock an open slot and update one slot. If using a dynamic table, the transaction locks the guard row, then counts and inserts. A unique constraint is an extra safeguard, but does not replace proper locking/transactions when the condition is a limit greater than one.

## 8. Rejecting or replacing old sessions

When the limit is reached, the policy must be explicit:

| Policy | Admission behavior | Impact |
|---|---|---|
| Reject new login | Do not grant a new slot | Existing sessions continue operating |
| Replace oldest | Revoke the oldest slot and grant a new slot in the same transaction | Old session must be rejected on its next request |
| Replace least recently active | Pick the session with the oldest activity | Requires reliable last-activity data updated consistently |
| Admin revoke | Revoke slot on administrative command | Requires auditing and admin authorization checks |

When replacing an old session, mark the old slot REVOKED or delete it in the same transaction that grants the new slot. Then emit the corresponding session invalidation command via an outbox or reliable mechanism.

If the session is only deleted from Redis/JDBC after the admission transaction commits, there is a window during which the old session can still be read by the repository. To guarantee access enforcement, protected requests must check that the admission slot is still ACTIVE or have an equivalent fencing mechanism. Closing sockets and deleting physical sessions are lifecycle cleanup steps; request authorization decisions must rely on the authoritative admission state.

## 9. Hooking admission-control into the Spring Security authentication flow

In Servlet applications, `SessionAuthenticationStrategy` is an appropriate extension point for enforcing policy after authentication succeeds. A custom strategy can obtain the authenticated principal and final session ID, then call `LoginAdmissionService`.

Skeleton example:

```java
public final class AdmissionSessionAuthenticationStrategy
        implements SessionAuthenticationStrategy {

    private final LoginAdmissionService admissionService;
    private final int maximumSessions;

    public AdmissionSessionAuthenticationStrategy(
            LoginAdmissionService admissionService,
            int maximumSessions) {
        this.admissionService = admissionService;
        this.maximumSessions = maximumSessions;
    }

    @Override
    public void onAuthentication(
            Authentication authentication,
            HttpServletRequest request,
            HttpServletResponse response) {

        HttpSession session = request.getSession(true);
        String principalKey = authentication.getName();

        AdmissionResult result = admissionService.admit(
                principalKey,
                session.getId(),
                maximumSessions,
                calculateIdleExpiry());

        if (!result.accepted()) {
            throw new SessionAuthenticationException(
                    "Concurrent login limit reached");
        }
    }
}
```

This is an illustrative skeleton; expiry calculation, replacement handling, and error mapping must be implemented per application policy. When using session fixation protection, admission must bind to the session ID after it has been rotated. Ordering of `SessionAuthenticationStrategy` inside `CompositeSessionAuthenticationStrategy` must be verified per Spring Security version.

Do not invoke admission before knowing the final session ID and then allow session fixation to change the ID without updating the slot. On ID change, transfer the slot atomically or revoke the old ID and reissue for the new ID.

Every login mechanism must go through the same admission point: form login, OAuth2 login, SAML, remember-me, custom authentication filters, and dedicated login endpoints. If any authentication path bypasses the strategy, the limit is no longer guaranteed.

## 10. Synchronizing slots with the Spring Session lifecycle

Admission records do not automatically vanish when a Redis/JDBC session is deleted. Events must be synchronized:

- When a session is created and saved successfully, the reservation transitions to ACTIVE.
- On logout or session deletion, the slot transitions to REVOKED or is deleted.
- When a session expires, the slot must expire or be revoked.
- When the session ID changes, the slot must be migrated to the new ID.
- When a valid request refreshes the idle timeout, the admission expiration must be extended accordingly.

Spring Session emits lifecycle events such as session created, deleted, or expired depending on the repository and configuration. Listeners can update the admission store, yet event handlers must be idempotent because events may be retried or arrive late. With Redis, configure keyspace notifications and understand expiration lag; with JDBC, cleanup tasks may run on a schedule.

A resilient design can use a `PENDING` state before the session is saved, then confirm `ACTIVE` once the repository confirms the session exists. If the request fails between those two steps, pending reservations need a short TTL and a sweeper to reclaim them. Pending reservations must still count toward the limit so two concurrent logins cannot both claim the last slot.

## 11. Extending slots with idle timeouts

If an admission slot has `EXPIRES_AT`, it must reflect the actual session lifetime. If expiry is only set once at login, an active user could lose their slot even while their session keeps being renewed.

There are two strategies:

**Extend on activity:** every authenticated request updates `lastAccessedTime` and concurrently extends the admission slot per the idle timeout. Updates should use timestamps from the same trusted source or a consistent rule.

**Non-expiring slots with reconciliation:** hold the slot until receiving a logout/expire event and run a periodic reconciliation task against the session repository. This avoids premature slot expiration, yet lost events can leave old slots lingering and rejecting new logins longer.

Many systems combine both: slots carry a lease slightly longer than the idle timeout by a grace period, refreshed on requests; a sweeper checks the session repository to purge orphaned reservations. Do not use a TTL shorter than the session timeout unless you can guarantee slot refresh on every request that extends the session.

## 12. Redis Lua script for atomic admission

If using Redis as the admission store, a Lua script can perform pruning, counting, and slot granting in one atomic operation on the Redis primary.

Example structure:
- A sorted set storing session IDs per principal.
- Score is the admission expiration timestamp.
- Script calls Redis `TIME` to get the current time.
- Script removes expired members.
- Script checks whether the session ID already exists.
- Script compares member count against the limit.
- If capacity remains, script adds the new session ID with its expiry.
- If capacity is full, script returns a rejection result or replaces a member per policy.

Lua pseudocode:

```lua
local now = redis.call('TIME')
local nowMs = now[1] * 1000 + math.floor(now[2] / 1000)

redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', nowMs)

if redis.call('ZSCORE', KEYS[1], ARGV[1]) then
    return 1 -- idempotent: slot already exists
end

local count = redis.call('ZCARD', KEYS[1])
local maximum = tonumber(ARGV[2])

if count >= maximum then
    return 0 -- limit reached
end

redis.call('ZADD', KEYS[1], tonumber(ARGV[3]), ARGV[1])
return 1
```

This is skeleton code; parameter validation, refresh, revoke, slot replacement, key TTL, and error handling must be added. With Redis Cluster, keys accessed by one script must reside in the same hash slot; use a hash tag by principal, such as `login-admission:{user-42}`.

An atomic Lua script on a single primary avoids two nodes both passing the count/grant step. However, do not interpret that as a zero-data-loss guarantee under all failures. Redis replication/failover can have different semantics from a synchronous transactional database; if an acknowledged write is lost during failover, admission slot state can roll back. Evaluate durability, persistence, replication, and failover of your actual Redis setup.

## 13. Distributed locks: proper usage and understanding limitations

Another approach is locking by principal before checking the registry and registering the session. Locks can be implemented via database advisory locks or Redis locks with a random token and TTL.

Workflow:
1. Acquire lock by principal.
2. Read session and admission state.
3. Decide whether to reject or replace.
4. Write admission state.
5. Wait for the required session save step to confirm, or treat the reservation as the source of truth.
6. Release the lock via compare-and-delete so only the token owner can delete the lock.

Never use `SET key value NX EX` followed by an unconditional `DEL key`. If the lock TTL expires and another node acquires it, the old node could accidentally delete the new node's lock. Token ownership and fencing mechanisms are needed if work can outlast the lease.

A distributed lock alone does not replace an admission record either. If the lock is released before the new session appears in the repository, the next login may still read stale state. Keep an atomic reservation as the coordination state, or release the lock only after the cluster-visible commit point has completed.

## 14. Fencing tokens and tasks outliving lock leases

A lock lease can expire while a node is paused, undergoes a long GC pause, or experiences a slow database. Another node may acquire a new lock and complete admission. Later, the old node wakes up and continues writing data based on expired lock ownership.

A fencing token is a monotonically increasing sequence number issued each time a lock is acquired. The datastore receiving operations only accepts tokens greater than or equal to the latest recorded token. Thus, an old worker with a lower token cannot overwrite a newer decision.

If using a Redis lock without fencing at the store holding admission state, the token is mere metadata and does not automatically stop stale workers. Embed the token into conditional update statements or use a database row version to reject stale writes.

For admission-control, you can keep a version column on the principal's guard row. Each transaction increments the version; slot updates must verify the version or hold the row lock until commit. This protects against updates based on stale state.

## 15. Fail-open or fail-closed when the admission store fails?

If the admission store becomes unreachable, the application must have an explicit policy:

| Policy | Behavior | Consequence |
|---|---|---|
| Fail-open | Allow logins when the limit cannot be checked | Increases availability, but may exceed the limit |
| Fail-closed | Reject new logins when admission cannot be verified | Preserves the invariant better, but interrupts logins |
| Bounded degraded mode | Allow only certain groups or a single coordinating node | More complex; requires dedicated design and testing |

If the requirement is a hard limit, fail-closed is usually the more consistent choice. You cannot simultaneously guarantee the limit is never exceeded and always permit logins when the coordinator loses decision-making capability without an alternative mechanism providing equivalent semantics.

Requests from existing sessions also need a policy when the admission store fails. If the system cannot verify whether a session still holds an ACTIVE slot, it can reject sensitive operations or use a very short-lived lease/cache per acceptable risk levels. Long-lived local caches weaken immediate revocation across other nodes.

## 16. Separating admission state from the session repository

The Spring Session repository stores HTTP session state. The admission store holds decisions about who occupies login slots. Both stores might be Redis or the same database, yet they are not automatically inside the same transaction.

If the session repository is Redis while the admission store is PostgreSQL:
- The admission transaction cannot be atomic with saving the session in Redis.
- You can grant the reservation first and then create the session; if session creation fails, compensation is needed.
- You can create the session first and then run admission; if admission is rejected, the session must be invalidated immediately.
- An outbox can emit synchronization events post-commit.
- Reconciliation must find orphaned reservations or sessions lacking a slot.

If both use the same relational database and a transaction manager can span the operations properly, a shared transaction can be designed. However, do not assume Spring Session JDBC automatically participates in every business or custom admission transaction. Inspect `TransactionOperations`, propagation, and the repository's specific transaction manager.

The design should establish one source of truth for admission. Do not let a Redis registry, a database slot table, and a local map all hold independent decision authority.

## 17. Replacing old sessions safely

Under the "new login replaces old session" policy, a safe sequence can be:

1. Lock or run a transaction for the principal's admission.
2. Select the old slot according to the published rule.
3. Mark the old slot REVOKED and grant the new slot in the same atomic operation.
4. Write an outbox event requesting invalidation of the old session.
5. Commit admission.
6. Dispatch the event to relevant nodes or listeners.
7. Invalidate the session in the Spring Session repository and close associated WebSockets.
8. Any request from the old session must check the slot and be rejected even if physical session data has not yet been deleted.
9. Reconciliation cleans up leftover sessions or reservations.

If the system relies solely on `ConcurrentSessionFilter` to detect expired old sessions, verify how expired state is shared and when the filter re-reads state. For immediate revocation requirements, a centralized admission check or token-version check on the authorization path may be necessary.

## 18. Distinguishing idle session limits from absolute login lifetime

Admission slots typically have an expiration to clean up orphaned reservations. Distinguish:

- **Idle timeout:** session expires after a period of inactivity.
- **Absolute lifetime:** session forcibly ends after a maximum total duration since login, even with activity.
- **Admission lease:** temporary lifetime of the slot in the coordinator; must be refreshed or reconciled.
- **Transport lifetime:** duration a WebSocket or device connection stays open.

Do not use an admission lease in place of an absolute lifetime. If the lease is refreshed on every request, an active user can keep a session alive indefinitely; if the product requires capping total login duration, store `authenticatedAt` and check absolute expiry independently.

Timestamps should rely on the coordinator's or database's clock to avoid clock skew across nodes. Do not use each instance's OS clock as the sole source when admission decisions require consistency.

## 19. Testing race conditions across multiple nodes

Tests must generate real contention, not just run two sequential calls in one JVM.

A scenario for a one-session limit:
1. Start two independent application contexts, A and B.
2. Configure both to use the same Spring Session repository and the same admission store.
3. Use the same principal to send two concurrent logins.
4. Use a barrier/latch so both requests start admission nearly simultaneously.
5. Verify only one admission is granted.
6. Verify the other login is rejected or replaces the session per policy.
7. Read the admission store after the test and verify only one slot is ACTIVE.
8. Send requests with each client's session ID to both nodes.
9. Verify only the session with the ACTIVE slot is allowed access.

Additional cases:
- Limit N greater than one with N+1 concurrent logins.
- Two different principals do not block each other.
- Two logins sending the same session ID are idempotent.
- A node crashes after reserving but before the session is saved.
- A node crashes after revoking the old session but before invalidating the repository.
- Logout/expire events are delayed or delivered repeatedly.
- Coordinator timeouts and failover.
- Session ID changes after session fixation.
- Whether secondary login paths like OAuth2 or remember-me bypass admission.

Tests using a mocked `SessionRegistry` do not prove store atomicity. Use real Redis/database via Testcontainers or an equivalent test environment and run multiple independent application contexts.

## 20. Measuring and operating admission-control

Metrics to observe:
- Number of ACTIVE/PENDING/REVOKED admissions over time.
- Counts of accepted, rejected, or replaced logins.
- Lock wait duration and admission transaction duration.
- Counts of lock timeouts, deadlocks, and transaction retries.
- Number of expired PENDING reservations.
- Number of slots without a corresponding session.
- Number of sessions without an admission record.
- Latency from revocation until another node rejects requests.
- Coordinator error count and fail-closed rate.
- Number of WebSockets remaining open after session destruction.

Logs should use a normalized principal key or appropriate reference code; do not log raw session IDs, cookies, or tokens. Audit records should capture who/which flow made the decision, handling node, policy version, and outcome while complying with data protection policies.

Reconciliation tasks must be idempotent. They can compare slots against the session repository, reclaim orphaned reservations, and replay incomplete invalidation commands. Never let a cleanup task delete slots based solely on a stale snapshot without locking or version checks.

## 21. Implementation roadmap by guarantee level

Implementation can proceed across levels:

| Level | Mechanism | Practical guarantee |
|---|---|---|
| Basic | `maximumSessions` with local registry | Suitable for one instance; decisions not shared across nodes |
| Shared state | `SpringSessionBackedSessionRegistry` and indexed repository | Nodes query shared sessions; check-then-act races remain |
| Atomic admission | Transaction/row lock or Redis Lua per principal | Serializes slot allocation in coordinator; requires lifecycle sync |
| Checked request revocation | Admission slot as source of truth, checked before protected actions | Revoked sessions can be rejected on every node despite delayed physical cleanup |
| Strict coordinator fault tolerance | Store with suitable durability/consistency, fail-closed, fencing, and reconciliation | Reduces overrun risk on failover; requires verifying infrastructure semantics |

The highest level of complexity is not needed for every application. If the policy only aims to curb duplicate logins in ordinary user flows, Spring Security concurrency control with an indexed repository may suffice. If the limit is a mandatory security or compliance constraint, design and test admission-control as a dedicated domain component.

## 22. Pre-release checklist

- Define active session semantics and the per-principal limit value.
- All instances use the same Spring Session repository and principal index.
- Do not use local `SessionRegistryImpl` as the cluster-wide decision source.
- Have a single shared admission coordinator across all login methods.
- Slot grant/revoke is atomic per principal.
- Have a unique constraint, row lock, Lua script, or equivalent synchronization mechanism.
- Session fixation ID rotation is coordinated with the admission slot.
- Slots refresh with idle timeouts and are cleaned up on logout/expiration.
- Event handlers and reconciliation are idempotent.
- Protected requests check admission state if immediate revocation is required.
- Fail-open/fail-closed policy is explicitly decided.
- Fencing or stale-writer protection exists if using lease locks.
- Test multiple nodes, N+1 concurrent logins, mid-step crashes, and failover.
- Monitor admission counts, stale slots, latency, and revocation propagation.

`SpringSessionBackedSessionRegistry` enables instances to query shared sessions by principal, yet it does not automatically turn session-count checks and session creation into an atomic operation. For hard limits when multiple nodes process requests concurrently, an admission coordinator with atomic per-principal slot allocation is needed, synchronized with the session lifecycle and checked on protected requests. That mechanism must have clear policies for session replacement, timeouts, datastore failures, delayed events, and mid-flight node crashes. The ultimate guarantee depends on the actual transaction, durability, and consistency semantics of the coordination store.
