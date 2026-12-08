# Leases, Lock Expirations, and Fencing Tokens When Ownership Changes

In distributed systems, multiple processes may want to operate on a shared resource: writing a file, updating a record, running a periodic job, or acting as leader. A lock helps processes coordinate access. However, if the process holding a lock hangs, loses connectivity, or pauses too long, the system needs a way to reclaim ownership so work can continue.

A **lease** is time-bounded ownership. The lease issuer permits a process to hold ownership for a duration; the process must renew before the lease expires. Once a lease expires, the system can grant ownership to another party without waiting for the previous owner to send an unlock command.

Automatic expiration aids failure recovery, yet creates a dangerous scenario: the old owner might merely be paused or temporarily disconnected rather than dead. When it resumes, it can still send write operations even though a new owner has received the lease. **Fencing tokens** solve this by attaching a monotonically increasing generation number to each grant, then requiring the target resource to reject operations coming from an older generation.

## 1. Why Are Ordinary Locks Not Enough?

Inside a single process, a mutex can protect shared memory across threads. When the thread or process holding a mutex terminates, the OS cleans up its resources. In a distributed system, however, locks are usually managed over a network by a coordination service. That service cannot always tell with certainty whether the lock holder is still running or dead.

Consider a shared report-generation service:

- Worker A acquires permission to update a report.
- A pauses for a long time due to resource starvation or runtime garbage collection.
- A fails to send heartbeats/renewals before the deadline.
- The lock service considers the lease expired and grants ownership to worker B.
- B begins updating the report.
- A resumes and sends an old write command.

From A's perspective, it may still believe it owns the lock. From the lock service's perspective, A's permission expired. If the data store relies solely on clients checking their own leases, A's stale operation can still overwrite B's data.

This is the **stale owner** problem: an outdated owner still capable of issuing operations.

## 2. How Do Leases and TTLs Work?

A lease (time-limited ownership grant) is typically issued by an authoritative coordinator. When issuing a lease, it records the owner and an expiration instant or TTL (Time To Live). The owner must renew periodically to retain ownership.

A simple lifecycle:

1. A worker requests a lease for a resource.
2. The coordinator grants the lease with a TTL, e.g., 15 seconds.
3. The worker performs work and sends renewal requests before the TTL expires.
4. If renewal succeeds, ownership remains valid until the new expiration.
5. If the worker stops renewing or the coordinator does not receive the renewal in time, the lease expires.
6. The coordinator can grant a new lease to another worker.

```mermaid
sequenceDiagram
  participant A as Worker A
  participant C as Lease coordinator
  A->>C: Acquire(resource)
  C-->>A: Lease TTL 15s
  loop While still working
    A->>C: Renew lease
    C-->>A: Renewal succeeded
  end
  Note over A,C: A fails to renew in time or lease expires
  C-->>A: Ownership no longer valid
  participant B as Worker B
  B->>C: Acquire(resource)
  C-->>B: Grant new lease
```

TTLs allow self-healing when an owner crashes or becomes unreachable. The coordinator does not have to wait forever for a release message that may never arrive. However, TTL expiration does not prove the old process has stopped. It only means the coordinator no longer recognizes the old owner's authority.

### Leases vs. Unbounded Locks

| Characteristic | Ordinary lock | Lease |
|---|---|---|
| Hold duration | Typically until owner releases | Time-bounded and requires renewal |
| Recovery on client crash | May require failure detection or owner-tracked locks | Can expire automatically after TTL |
| Main hazard | Lock held forever if never released | Old owner keeps running after lease expires |
| Resource protection | Coordinate lock ownership checks | Should pair with fencing tokens at the target resource |

Leases can be used for leader election, singleton jobs, data write locks, or shard ownership. Not every operation needs a lease; an in-process mutex or short database transaction may be more suitable.

## 3. Lease Renewal and Timing Issues

Workers typically renew leases periodically—for example, a 15-second TTL with renewals every 5 seconds. The renewal interval must be short enough for the coordinator to receive requests before expiration, yet not so short as to overload the network or coordinator.

Factors that can delay renewals:

- Worker paused by scheduler, garbage collection, or CPU starvation.
- Network partition, packet loss, or latency spikes.
- Coordinator overloaded or recovering.
- Machine suspended or process stopped by the OS.

**Do not use the worker's local clock as the sole authority to decide whether a lease is still valid.** Wall clocks across machines can differ due to clock skew or sync jumps. Monotonic clocks suit measuring intervals within a single process, yet their values cannot be compared directly across machines.

In a robust design, the coordinator or authoritative storage determines whether a lease has expired. Clients may use local monotonic time with a safety margin to stop issuing operations early as a precaution, yet that is only defensive. It does not replace ownership validation where writes actually happen.

If a renewal fails or times out with an unknown outcome, the worker should treat ownership as uncertain: stop starting new work and halt protected operations until ownership is reconfirmed. A renewal timeout does not automatically mean the coordinator rejected it; the response might have been lost after the coordinator renewed the lease. APIs should support state verification or safe retries.

## 4. What Is a Fencing Token?

A **fencing token** is an increasing, ordered value issued each time ownership is granted. Tokens are typically integers or monotonic revisions, not random strings. Each time the coordinator grants a new lease for the same resource, it generates a token strictly greater than the previous one.

Example:

- Worker A receives a lease with token 41.
- A's lease expires.
- Worker B receives a new lease with token 42.
- Worker C receives the next lease with token 43.

The token represents the ownership generation. Token 42 is newer than token 41, allowing the target resource to recognize A's command as coming from an outdated generation.

Fencing tokens are not passwords and need not be secret. Their purpose is providing verifiable order. To be effective, tokens must be issued strictly monotonically and never reused after coordinator restarts or data recovery.

## 5. The Target Resource Must Validate the Token

Merely issuing a token to a worker is insufficient. The resource the worker writes to must store the highest accepted token and reject operations carrying any smaller token.

Example:

1. A holds token 41 and is working.
2. A's lease expires; the coordinator grants token 42 to B.
3. Before B does work, B registers token 42 with the data store. The store updates its accepted generation to 42.
4. A resumes and sends a write with token 41.
5. The data store sees 41 < 42 and rejects the operation.
6. B writes with token 42 (or newer) and is accepted.

```mermaid
sequenceDiagram
  participant A as Worker A (token 41)
  participant C as Coordinator
  participant R as Resource
  participant B as Worker B (token 42)
  A->>C: Acquire lease
  C-->>A: Lease + token 41
  A->>R: Register token 41
  R-->>A: Accepted generation 41
  Note over A,C: A pauses; lease expires
  B->>C: Acquire new lease
  C-->>B: Lease + token 42
  B->>R: Register token 42
  R-->>B: Accepted generation 42
  A->>R: Write(data, token 41)
  R-->>A: Reject stale token
  B->>R: Write(data, token 42)
  R-->>B: Accept
```

The critical point in this sequence is that B must establish the new token at the resource before starting protected work. If the data store still only knows token 41, it has no basis to know token 42 was issued by the coordinator. Until then, an old command with token 41 could still succeed. Fencing protects operations once the new generation is established at the resource.

If there are multiple independent resources, each resource must check the token, or all operations must pass through an intermediary enforcing fencing rules. Checking tokens only on the client or in the lease service fails to protect the underlying database, object store, or device performing the final write.

## 6. Checking Fencing Tokens Atomically

Comparing the token and applying the data mutation must be a single atomic operation at the resource. If token validation and the write are split into two unprotected steps, a newer operation can interleave between them.

General rules:

- Store `highest_fence` (the largest registered token) alongside the resource.
- When a new owner acquires ownership, register the new token; accept only if the token is not smaller than the currently stored generation.
- On every write, compare the request's token against `highest_fence` inside the same transaction or atomic operation.
- If the token is smaller, reject the operation.
- If the token is equal or greater, apply the mutation and keep `highest_fence` at the maximum.

Illustrative pseudocode:

```text
register_fence(resource, token):
    atomically:
        if token < resource.highest_fence:
            reject
        resource.highest_fence = token
        accept

write(resource, token, data):
    atomically:
        if token < resource.highest_fence:
            reject STALE_OWNER
        apply(data)
        resource.highest_fence = max(resource.highest_fence, token)
        accept
```

Allowing equal tokens lets the same owner perform multiple writes within the same generation. Concurrent writes sharing the same token still need synchronization or appropriate update rules; fencing does not order operations from the same owner.

A database example using row-locking transactions:

```sql
BEGIN;

SELECT fencing_token
FROM shared_resource
WHERE resource_id = :id
FOR UPDATE;

-- Application checks: if :token is less than current fencing_token,
-- abort transaction and return STALE_OWNER error.

UPDATE shared_resource
SET value = :new_value,
    fencing_token = GREATEST(fencing_token, :token)
WHERE resource_id = :id;

COMMIT;
```

This illustrates atomicity rather than complete syntax for every DBMS. The comparison, row lock, and token update must execute inside the same transaction under the database's semantics. Reading the token first and writing in a separate transaction introduces a race condition.

## 7. Why Is Lease Expiration Still Insufficient to Block an Old Owner?

Suppose A holds token 41. A's lease expires, the coordinator grants token 42 to B, yet B has not yet registered token 42 at the resource. If the resource still stores `highest_fence = 40`, A's operation with token 41 still passes `41 >= 40`.

This is not a bug in the comparison. The resource simply does not yet know a new generation was granted. Therefore, proper fencing requires **establishing the new generation at the resource** before the new owner starts protected work. Once the resource records 42, any token-41 operation is rejected.

If business rules demand that no operation from the old owner can succeed the very instant the lease expires, ordinary fencing tokens alone are insufficient unless the resource synchronizes state with the coordinator. You need a tighter protocol—such as validating every operation online with a linearizable authority, or executing writes inside the same system that atomically couples generation handoff and mutations. Designs must clearly define when ownership transfer takes effect at the resource.

## 8. How Do Leases, Fencing Tokens, and Optimistic Concurrency Differ?

These mechanisms are related, yet solve different problems.

| Mechanism | Question it answers | Role |
|---|---|---|
| Lease | Who is currently permitted by the coordinator to hold ownership? | Automatically reclaims ownership when an owner fails to renew |
| Fencing token | Which ownership generation does this operation come from? | Rejects delayed commands from an old owner once a new generation is established |
| Optimistic concurrency / version | Has the record changed since I read it? | Prevents overwriting updates based on a stale read version |
| Idempotency key | Is this the exact same request sent previously? | Prevents duplicate processing when a client retries |

For example, a database can use a `version` column so updates succeed only if the current version still matches what the client read. That is optimistic concurrency control. A fencing token instead orders consecutive ownership grants. A system may need both: tokens to fence out stale owners, and versions to detect competing updates within the same generation.

## 9. Issuing Tokens Safely

Tokens must increase monotonically per resource or across a scope broad enough for the resource to compare consistently. You can use sequence numbers issued by a strongly consistent store, revisions from a coordination service, or atomically incremented counters.

Requirements:

- Each new ownership grant must receive a token strictly greater than the previous grant's token.
- Two concurrent grants must never receive the same token if they represent different generations.
- After restoring from backup or restarting, the token generator must never revert to an earlier value.
- Do not use client clock timestamps as tokens without mechanisms guaranteeing ordering and uniqueness.
- Tokens must be passed to every operation mutating the protected resource.
- The resource must persist the accepted token durably so fencing state is not lost on restart.

Tokens can be 64-bit counters or revisions issued by a strongly consistent system. A global token simplifies issuance at the cost of a shared contention point; per-resource tokens narrow coordination scope while requiring per-resource counter management. Choice depends on resource count and operational needs.

## 10. Error Handling and Edge Cases

**Worker loses connectivity to coordinator:** the worker cannot confirm its lease remains valid. It should stop starting new work and never treat lack of response as proof the lease is still active.

**Worker pauses and resumes:** its token may be stale. The target resource must reject its operations once the new owner's token is registered.

**Renewal times out after coordinator already renewed:** the client does not know the outcome. Renewal APIs should support safe retries or lease-state queries to avoid mismatched assumptions.

**Coordinator failover:** the token-issuing system must preserve monotonicity across failovers. If tokens regress, the resource could mistake a stale owner for a newer one.

**Target resource does not support fencing:** place a single gateway in front of the resource to enforce tokens, or change the storage protocol. If nothing validates tokens at write time, fencing exists only on paper.

**Operations with external side effects:** sending emails, calling payment APIs, or controlling hardware may not support tokens. Use idempotency keys, transactional outboxes, generation-checking gateways, or compensating business workflows. You cannot undo an already executed external effect merely by detecting a stale token afterward.

**Operations lasting longer than the lease:** an operation may begin while the lease is valid yet finish after expiration. Validating the token at commit/final-write time is essential; checking only at start time is insufficient.

## 11. Example: Two Workers Updating a Shared File

A reporting system maintains a shared output file. Only one worker may write at a time. The coordinator issues leases and fencing tokens to workers.

- Worker A receives token 120 and starts aggregating data.
- A pauses longer than the TTL.
- The coordinator issues token 121 to worker B.
- B asks the storage service to register generation 121. Storage records this token before allowing B to update the file.
- A wakes up and sends old output tagged with token 120.
- Storage rejects the operation because 120 < 121.
- B writes the output with token 121; subsequent writes from B still carry 121 and are accepted per storage policy.

If storage only accepts raw file bytes without a token, it cannot tell A from B. In that case, place an intermediary write service that validates tokens, or use storage supporting conditional writes/transactions.

## 12. Design and Testing Process

When building leases and fencing, explicitly answer these questions:

1. **What resource is locked?** Define token scope: a file, record, shard, or entire service.
2. **Who is the authority?** Pick a single authoritative component issuing leases and tokens in consistent order.
3. **What is the TTL?** Base it on processing time, network latency, runtime pauses, and recovery needs; define renewal cadence and safety margins.
4. **What if renewal fails?** Old owners must stop new work and handle uncertain ownership.
5. **Where does the resource check tokens?** Ensure token comparison and mutation execute atomically at the write point.
6. **When does the new owner activate the new generation?** Register the new token at the resource before starting protected work.
7. **How are tokens persisted?** Verify restarts, failovers, backup restores, and non-reuse of tokens.
8. **What if an operation is rejected?** Clients must distinguish stale-owner rejections from transient errors; never retry infinitely with a stale token.

Key tests include pausing a worker longer than TTL, dropping connectivity between worker and coordinator, timing out renewals, granting a lease to a new owner while the old owner keeps running, sending stale writes after the new token is registered, and restarting the coordinator/resource. Results must prove the resource rejects stale-generation operations once the new generation is established.

## 13. Key Takeaways

Leases grant time-bounded ownership and allow systems to reclaim ownership when holders stop renewing. TTLs handle disappeared owners, yet do not guarantee an old process has actually stopped. Fencing tokens tag each grant with an increasing generation; target resources store the latest generation and reject operations carrying older tokens.

To protect data, all three parts are needed: a coordinator issuing leases and strictly ordered tokens, the new owner registering its token at the resource before starting work, and the resource checking tokens atomically at write time. Local clocks, heartbeats, or client promises cannot substitute for that final check.

## Self-Check Questions

1. How does a lease differ from an ordinary lock, and how does TTL aid recovery?
2. Why can a worker continue running after its lease has expired?
3. What property must a fencing token satisfy to distinguish ownership generations?
4. Why must a new owner register its new token at the resource before writing data?
5. What bug occurs if tokens are checked only on the client and not at the write target?
6. What distinct problems do leases, fencing tokens, and optimistic concurrency solve?
7. Why must operations check tokens at commit time rather than only at start time?
