# Fencing Tokens to Prevent Stale Processes from Writing Results

In systems using leases or distributed locks, lock ownership is typically time-bounded. If worker A hangs longer than the lease duration, the system can grant ownership to worker B so work does not stall. The problem is that A may wake up later and resume running as though it still owns the resource. If A writes its result after B, the newer state can be overwritten by a process that already lost ownership.

A **fencing token** solves this problem using a monotonically increasing sequence number issued for each ownership grant. Every time a new actor acquires a lease, it receives a token strictly greater than the token of the previous grant. The protected resource stores the highest token it has accepted and rejects any operation carrying a smaller token.

The decisive point is that the destination receiving writes must validate the token. Simply issuing a token at the lock service without requiring the database, object store, or target service to verify it does not protect data. An old process can still send commands; a fencing token lets the target resource recognize that the command comes from a stale ownership generation and reject it.

## 1. Why Lease Expiration Alone Is Not Enough

Distributed locks typically use time-bounded leases rather than indefinite locks. The owner must renew the lease periodically. If a worker dies, loses connectivity, or fails to renew, the lease expires so another worker can take over.

However, a lease only informs the lock service that ownership has expired. It does not automatically kill the old process, revoke its CPU, cancel statements already executing on another system, or erase messages already in flight over the network.

Consider a worker executing a synchronous task:

```text
Time --------------------------------------------------------------->

Worker A: acquires lease ------------- paused ---------------- wakes up
          processes data               (GC/network)            writes result

Lease A:  [------------- valid -------- expired ]
Worker B:                                acquires new lease
                                         processes and writes result
```

If A is paused longer than the lease, B can acquire ownership and complete the work. When A wakes up, it does not necessarily know its lease expired. It can proceed to write stale data after B's result.

Common causes include:

- Stop-the-world garbage collection or process suspension.
- VM/container pauses, overloaded hosts, or OS scheduler delays.
- Network partitions where a worker cannot reach the lock service but can still reach the database.
- Timeouts or lease renewal errors mishandled in application code.
- Write requests sent before lease expiration that arrive late at the target resource.

Even having A check "is my lease still valid?" right before writing is not enough. A can pass the check, then pause; the lease expires, B acquires a new lease and writes; finally A resumes and dispatches the prepared command. You need a mechanism where the target resource checks ownership ordering at the exact moment of the write.

## 2. What Is a Fencing Token?

A fencing token is an ordered value, typically a 64-bit integer, incremented every time the lock service grants a new ownership lease for the same logical resource.

Example:

| Grant | Actor | Fencing token |
|---|---|---:|
| 1 | Worker A | 41 |
| 2 | Worker B | 42 |
| 3 | Worker C | 43 |

A token is not a password or a random UUID. The target resource can compare the incoming token against the highest accepted token:

```text
last_token = 41

request(token = 42) -> accept, update last_token = 42
request(token = 41) -> reject because 41 < 42
request(token = 43) -> accept, update last_token = 43
```

The token identifies which ownership generation a request belongs to. It need not be strictly contiguous; gaps can exist if a token grant never leads to a write. What matters is that a new ownership token must always be strictly greater than the tokens of all prior grants for the same protected resource.

A fencing token is typically scoped to a lock key or logical resource, such as `inventory-sync:warehouse-7`, `report:2026-11`, or `account-reconciliation:branch-12`. Two independent resources can use separate token sequences if their protection scopes do not overlap. If one token protects multiple resources, every write target must share the same token ordering.

## 3. Timeline: How Stale Processes Are Blocked

Suppose A's lease expires and B receives a new lease:

```text
1. A acquires lease for job-7, receives token 41.
2. A reads data and begins computing.
3. A pauses longer than TTL; lease expires.
4. B acquires new lease for job-7, receives token 42.
5. B finishes and writes result with token 42.
6. Target resource stores last_token = 42.
7. A wakes up and sends stale result with token 41.
8. Target resource sees 41 < 42 and rejects the write.
```

The lock service does not need to hunt down and kill A. A may keep running, yet it cannot overwrite newer results at any resource enforcing fencing checks.

```text
A: token 41       Lease expires        B: token 42
------------┐          |               +--------------
process     +-- pause -+---------------+ process, write 42
            |                          | last_token=42
            +--------------------------+
                 A sends write token 41
                        |
                        v
                  41 < 42: REJECT
```

This is why fencing tokens are usually paired with leases: leases transfer authority when a worker stops responding on time; tokens protect resources against late requests arriving from former owners.

## 4. Three Essential Components

A fencing token design requires at least three parts:

1. **Lock/lease authority:** grants ownership and issues a monotonically increasing token on each new grant.
2. **Worker/client:** attaches the issued token to every write operation within the lease scope.
3. **Protected resource:** persists the highest accepted token and rejects requests bearing older tokens.

```text
              acquire / renew
Worker A --------------------------> Lock service
   ^                                      |
   |                                      | grant lease + token 41
   +--------------------------------------+
   |
   | write(value, token=41)
   v
Protected resource
   - read last_token
   - compare request token
   - write only if token is not stale
```

Without validation at the protected resource, the token is merely logging metadata. If the worker omits the token, the resource has no basis to distinguish old requests from new ones. If tokens can reset to lower values after a lock service restart or backup restore, the comparison also breaks down.

## 5. Issuing Monotonically Increasing Tokens

Tokens must be issued in the order of successful ownership grants. Do not generate tokens using:

- Random UUIDs: unique, yet lacking greater/less ordering reflecting ownership sequence.
- Worker host clocks: clocks can drift, jump backward, or fall out of sync.
- Current millisecond timestamps: two grants can share a timestamp, clocks can be adjusted, and resolution does not guarantee order.
- In-process local counters: lost on process restart and uncoordinated across machines.

Suitable choices include:

- A durable sequence/counter in a database when that database also acts as the lease authority.
- A monotonically increasing revision or version issued by a strongly consistent coordination system.
- A counter updated atomically alongside the lease grant inside a coordination service providing ordering and durability guarantees.

A new token may jump from 41 to 45. There is no requirement to increment by exactly one; the requirement is never reissuing an older token to a newer grant.

### 5.1. Example Using a Database as Lease Authority

When the database serves as the lease authority, a durable sequence can be used. The lease row must exist beforehand for each lock key:

```sql
CREATE SEQUENCE fencing_token_seq AS BIGINT START WITH 1;

CREATE TABLE job_lease (
    lock_name    VARCHAR(200) PRIMARY KEY,
    owner_id     VARCHAR(200),
    lease_until  TIMESTAMP,
    fence_token  BIGINT NOT NULL DEFAULT 0
);
```

When the lease is free or expired, a transaction attempts to grant ownership and a token:

```sql
UPDATE job_lease
SET owner_id = :worker_id,
    lease_until = clock_timestamp() + INTERVAL '30 seconds',
    fence_token = nextval('fencing_token_seq')
WHERE lock_name = :lock_name
  AND (owner_id IS NULL OR lease_until < clock_timestamp())
RETURNING fence_token, lease_until;
```

If one row is returned, the worker receives the lease and new token. If zero rows are returned, another worker holds the lease or the lock key has not been created. The application must commit the lease grant before starting work; never hold a database transaction open for the duration of processing.

This example illustrates PostgreSQL. Handle lease renewals, voluntary unlocks, rolled-back lease transactions, and database clock behavior carefully. Renewals by the same owner typically keep the current grant's token; a fresh grant after expiration must receive a strictly larger token.

### 5.2. Tokens Must Follow the Same Grant Ordering

It is insufficient if the lock service grants leases in one system while tokens come from an independent counter that can race out of order. For example, if B receives a lease after A yet gets a smaller token due to a counter race, the protected resource will fail to recognize B as the newer owner.

Granting the lease and minting the token must be coordinated so token order reflects grant order. A counter may advance even if a grant attempt fails; that only creates harmless gaps without breaking monotonicity. What must never happen is two distinct grants receiving the same token or a newer grant receiving a lower token than an earlier one.

Nor is a token an authentication mechanism. If an untrusted client can fabricate an arbitrarily large number, it can push `last_fencing_token` high and lock out legitimate future owners. The protected resource must still authenticate callers, authorize token usage, and bind tokens to the authority-issued lock key/owner.

## 6. Checking the Token Directly at the Target Resource

The target resource must remember the highest token it has accepted. Upon receiving a write, it compares the request token against the stored token and updates both data and token in a single atomic operation.

Example table storing job state:

```sql
CREATE TABLE job_result (
    job_id             BIGINT PRIMARY KEY,
    result_payload     TEXT,
    last_fencing_token BIGINT NOT NULL DEFAULT 0,
    updated_at         TIMESTAMP NOT NULL
);
```

A write conditioned on the token:

```sql
UPDATE job_result
SET result_payload = :payload,
    last_fencing_token = :fence_token,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id
  AND last_fencing_token <= :fence_token;
```

If 1 row is updated, the request is accepted. If 0 rows are updated, the token is older than what the resource has already accepted or the job does not exist; distinguish the two cases if business logic requires.

The `<=` condition allows the same owner to perform multiple writes under the same token while rejecting any strictly smaller token. Once token 42 is accepted, a request with token 41 cannot overwrite it. Within the transaction, the DBMS must execute the comparison and update atomically on the row/guard record.

### 6.1. Progression Example

| Operation | Sent Token | Stored Token Before | Outcome | Stored Token After |
|---|---:|---:|---|---:|
| A writes first time | 41 | 0 | Accepted | 41 |
| B writes after new lease | 42 | 41 | Accepted | 42 |
| A wakes up and writes | 41 | 42 | Rejected | 42 |
| B writes again | 42 | 42 | Accepted | 42 |
| C acquires next lease and writes | 43 | 42 | Accepted | 43 |

Rejection must occur where the data is mutated. If the application only checks the token in worker memory and then issues an unconditional `UPDATE`, the stale process can still write.

### 6.2. Fencing Tokens and Optimistic Versions Are Distinct

Fencing tokens distinguish lease ownership generations. They do not by themselves resolve concurrent writes by the same owner.

If two threads inside worker B share token 42 and read the same value before overwriting each other, both requests carry a valid token. To prevent lost updates within the same generation, you may also need a record version, compare-and-swap, row locks, or intra-worker serialization.

Example combining a fencing token and optimistic versioning:

```sql
UPDATE job_result
SET result_payload = :payload,
    last_fencing_token = :fence_token,
    row_version = row_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id
  AND last_fencing_token <= :fence_token
  AND row_version = :expected_version;
```

The token predicate guards against stale owners; the `row_version` predicate guards against stale reads within the same generation. The two mechanisms serve distinct goals and are often used together.

## 7. An Important Detail: What If a New Token Was Issued Before Any Write Occurred?

A fencing token enforces ordering once the resource has observed the newer token. Suppose B receives token 42 from the lock service but has not yet sent any command to the database. The database still holds `last_fencing_token = 41`. If A wakes up and sends a write with token 41 before the database sees token 42, A's command can still be accepted.

Therefore, the baseline guarantee of fencing is: **once the resource has accepted a newer token, all requests with older tokens are rejected**. It does not magically perform instantaneous cross-system revocation at the exact instant the lock service issues a new lease.

If business rules require that once B receives a lease, A must never write again even before B writes business data, add a synchronization step: B must register/push its new token into the resource's guard record before processing, and start protected work only after registration succeeds. Once the guard stores 42, subsequent token 41 writes are rejected.

```text
B receives lease token 42
          |
          v
B registers token 42 at protected resource
          |
          v
Resource stores last_token = 42
          |
          v
B begins writing results

A sends token 41 ----------------------> rejected
```

Even this pattern must define clearly when ownership transfer takes effect: before or after guard registration. If updating the guard fails, B must not consider itself cleared to perform side effects. If atomicity across multiple independent systems is required, use an appropriate coordination protocol; an independent counter alone cannot provide atomic revocation.

## 8. Protecting Multiple Tables or Multiple Resources

A single job may write to multiple tables: job status, results, history, and summary tables. If only one table checks the token while others accept unrestricted writes, a stale worker can still corrupt part of the data.

There are two common approaches:

### 8.1. Shared Guard Row in the Same Database

Create one guard row per lock key storing the highest registered token. Any transaction modifying protected data must lock or update the guard and perform all business writes in the same transaction:

```sql
BEGIN;

UPDATE resource_guard
SET last_fencing_token = :fence_token
WHERE resource_key = :resource_key
  AND last_fencing_token <= :fence_token;

-- Application requires row count = 1.
-- If 0: ROLLBACK and report stale owner.

UPDATE job_result
SET result_payload = :payload
WHERE job_id = :job_id;

INSERT INTO job_history (...)
VALUES (...);

COMMIT;
```

The guard and business tables must reside in the same database transaction. Updating the guard in one transaction and business data in another leaves a window where a process can pause mid-flight and leave partial state. If multiple lock keys are involved, update guards in a consistent order to avoid deadlocks.

### 8.2. Each Target Resource Validates the Token

If data spans multiple services or storage backends, each backend can maintain the highest accepted token for its respective resource. Workers must send the token on every request, and each service must verify it before mutating state.

This requirement is end-to-end: a database checking tokens does not protect an object store if the object store accepts unguarded writes; an API checking tokens does not protect a message broker if downstream consumers ignore tokens. Every site capable of producing side effects needs a way to reject stale operations or process events under an ordered protocol.

## 9. Fencing Tokens in Worker Queues

A queue can redeliver the same job to another worker when a visibility timeout or lease expires. The old worker may still be running after the queue permits redelivery.

Example:

```text
Job J is delivered to Worker A
  A receives token 100
  A begins generating report

Visibility timeout expires
  Queue redelivers J to Worker B
  B receives token 101
  B finishes report and saves result with token 101

Worker A finishes late
  A sends result with token 100
  Storage sees 100 < 101
  Storage rejects write
```

In a queue-based system, separate three actions:

- **Receive work:** the queue/lease authority grants ownership and a new token.
- **Write results:** storage validates the token and accepts only tokens no older than the highest seen.
- **Ack job:** the worker acknowledges completion after results are durably saved. If ack fails, the job may be redelivered; idempotency and fencing remain necessary.

Never ack a job before committing results, or a worker crash can drop unpersisted work. Nor should ack serve as the data protection boundary: the queue tracks delivery state, whereas storage is where stale writes must be rejected.

## 10. Fencing Tokens Do Not Replace Idempotency

The two mechanisms solve different problems:

| Mechanism | What Problem Does It Prevent? | Example |
|---|---|---|
| Fencing token | Stale owner continuing to write after ownership transferred to a new owner | Worker A token 41 cannot write after resource accepted token 42 |
| Idempotency key | Same request processed multiple times due to retries or redelivery | Receiving the same payment request key twice creates only one business effect |
| Optimistic version | Overwriting based on stale data version, even by the same owner | Update only if `row_version` still matches the version read |
| Lease/heartbeat | Detecting unresponsive owners and allowing takeover | Worker B picks up work after A's lease expires |

A valid worker holding token 42 can still process the same message twice if retry logic lacks an idempotency key. Conversely, an idempotency key may not stop a stale worker from writing a different payload to a resource after a new worker has finished. Systems often need both.

## 11. Common Implementation Mistakes

**Using UUIDs as fencing tokens.** UUIDs identify an ownership grant but cannot tell which token is newer. You need a monotonically ordered value.

**Using worker timestamps.** Host clocks can drift or jump backward. Tokens must be issued by the authority in grant order, not derived from local time.

**Checking the lease only at the worker.** A worker can pause right after checking. The target resource must validate the token at write time.

**Not persisting the highest accepted token.** If the resource forgets prior tokens, it cannot detect late stale requests.

**Updating token and data in separate transactions.** Execution can stall between operations. Guard and business data should change atomically at the resource whenever possible.

**Protecting only one of several write targets.** One service may reject stale tokens while an object store or downstream API accepts stale commands. Identify every side-effect target.

**Resetting counters on restart or restore.** New tokens could fall below tokens already stored by resources. Counters must be durable, never reused, and backed by consistent recovery plans.

**Assuming minting a new token instantly revokes old tokens everywhere.** Enforcement takes effect once the resource observes the new token; for stricter handoff boundaries, register the new token at the resource before processing.

**Letting multiple threads write with one token without versioning.** Fencing distinguishes owner generations; it does not serialize concurrent operations within the same owner.

## 12. Operations and Observability

For diagnostics, logs should record:

- Lock key or resource key.
- Owner ID and issued fencing token.
- Lease acquisition, renewal, and expiration timestamps.
- Request ID/job ID and token attached to each write.
- Highest token currently stored at the resource when rejecting.
- Rejection reason: stale token, invalid lease, data version mismatch, or other error.
- Retry counts, lease expiration counts, and blocked stale requests.

Useful metrics include lease timeout rate, worker takeover counts, rejected stale writes, time from token issuance to first write, and job processing latency. A spike in rejected stale writes may point to long worker pauses, overly short TTLs, unstable networks, or processing times mismatched with lease durations.

Never log sensitive payloads or lock-service credentials. Normalized owner ID, token, resource key, and request ID are usually sufficient to correlate events.

## 13. Checklist for Designing Fencing on a Task

When applying fencing tokens, clearly determine:

1. Which resource key needs protection, and is the token scoped to a job, account, partition, or another entity?
2. Which component acts as the single authority issuing leases and tokens?
3. How is the token incremented monotonically and stored durably?
4. Is the token issued in the same atomic operation as the lease grant?
5. Where does the worker receive the token and how does it attach it to every write request?
6. Where does the target resource store the highest accepted token?
7. Are token comparison and data write atomic at the resource?
8. Across multiple tables or services, does every write target enforce fencing?
9. Must a new owner register its token at the resource before processing, or is first-write enforcement sufficient?
10. Does the same owner need optimistic versioning or intra-worker serialization to avoid lost updates?
11. Do retried requests carry idempotency keys?
12. How are counters and token state restored after failover, backup restore, or disaster recovery?

An essential test is intentionally pausing worker A after it receives token 41, letting the lease expire, letting B acquire token 42 and write successfully, and then resuming A. The expected outcome is that the resource rejects every write carrying token 41 after storing token 42. Also test the case where B received 42 before registering it at the resource to verify the system's guarantee boundaries.

## 14. Conclusion

Leases let a system reclaim ownership when a worker fails to renew on time, yet cannot automatically stop an old process or recall already-sent requests. Fencing tokens add a generational ordering: each new grant receives a larger token, workers attach that token to writes, and target resources reject tokens smaller than the highest accepted token.

For the mechanism to work, tokens must be monotonic and durable, lease grants must be coordinated with token issuance, and token comparisons must execute where data is mutated. When multiple tables or services participate, every site capable of producing side effects must enforce the same rule. Fencing protects against stale owners; idempotency protects against duplicate requests; optimistic versioning protects against stale updates within the same generation. Properly combined, these mechanisms enable worker queues and distributed tasks to maintain correct results even across lease expirations, process pauses, and delayed messages.
