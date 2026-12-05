# Read, Check, Then Write Does Not Automatically Become an Atomic Transaction

A request often performs three steps on session state: read the current value, check a condition, and then write the new value. These three steps look like one simple operation, but they do not automatically become an atomic transaction. When two requests use the same session, they can read the same stale value, both pass the condition check, and overwrite each other's results.

Spring Session enables multiple requests and multiple instances to access the same session through a shared repository such as Redis or JDBC. Sharing this data does not mean the repository automatically serializes all application business logic. If a rule must be guaranteed atomically, the application must choose an appropriate synchronization mechanism where authoritative data resides.

## Objectives

After this lesson, you can:

- Explain race conditions in a read-check-write sequence.
- Identify lost updates and conditional checks based on stale data.
- Distinguish an atomic write operation from a multi-step workflow.
- Understand why a shared session does not mean a lock or transaction across all requests.
- Choose atomic SQL, optimistic locking, pessimistic locking, or Redis atomic operations based on the scenario.
- Design concurrency tests across multiple requests and multiple instances.

## 1. What Steps Make Up a Read-Check-Write Sequence?

Suppose a session stores the number of remaining attempts. Each request wants to decrement the count if the value is still greater than 0:

1. Read `remainingAttempts` from the session.
2. Check `remainingAttempts > 0`.
3. Write `remainingAttempts - 1` back to the session.

If only one request runs at a time, the outcome looks right. However, browsers can send multiple concurrent requests: a user opens two tabs, double-clicks a button, the frontend fires parallel requests, or a client retries on flaky connectivity.

Example when the session starts with `remainingAttempts = 1`:

~~~text
Request A                         Request B
---------                         ---------
Read value 1
                                  Read value 1
Check 1 > 0: true
                                  Check 1 > 0: true
Write value 0
                                  Write value 0

Result: both A and B think they used the last attempt.
The final stored value is 0, yet the rule "only one request may use the last attempt"
has been violated.
~~~

The problem is not subtraction. The problem is that reading, checking, and writing are not executed as a single atomic unit.

## 2. Lost Update: One Request Overwrites Another's Result

A common example is a counter:

~~~java
HttpSession session = request.getSession();

Integer count = (Integer) session.getAttribute("viewCount");
if (count == null) {
    count = 0;
}

session.setAttribute("viewCount", count + 1);
~~~

Suppose two requests both read `viewCount = 10`:

| Timestamp | Request A | Request B |
|---|---|---|
| T1 | Read 10 | |
| T2 | | Read 10 |
| T3 | Compute 11 | |
| T4 | | Compute 11 |
| T5 | Write 11 | |
| T6 | | Write 11 |

The final result is 11, whereas two valid requests occurred so the expected result is 12. One request's update was lost. This is a lost update.

With Spring Session, both requests can load the same snapshot of the session. Sharing a repository across instances only ensures nodes access the same datastore; it does not automatically turn the Java code above into an atomic increment.

## 3. Checking Conditions Against Stale Data

Race conditions are even more dangerous when the condition involves limits or usage entitlements:

~~~java
Integer seats = (Integer) session.getAttribute("availableSeats");

if (seats != null && seats > 0) {
    session.setAttribute("availableSeats", seats - 1);
    return "Seat reserved";
}

return "Sold out";
~~~

Two requests can both see one seat left, both return "Seat reserved", and both write zero remaining seats. The system confirmed two people when only one seat existed.

Similar variants:

- Two requests simultaneously check whether a promo code still has remaining uses.
- Two tabs simultaneously check that a user has not exceeded a session or action limit.
- Two requests simultaneously check that an order's status is `PENDING` before confirming.
- One request checks a permission in the session while another concurrently revokes or changes it.
- Two requests simultaneously update the next step of a workflow.

If a condition enforces a business rule, the check must execute together with the update at the authoritative datastore. Checking in Java and writing to the session afterward is insufficient.

## 4. Why Doesn't Spring Session Automatically Provide Atomicity for Application Logic?

Spring Session provides abstractions to create, find, save, and delete sessions. The `HttpSession` API lets applications read/write attributes; the repository persists session state according to its implementation.

The following guarantees are not equivalent:

| Capability | Meaning | Automatically Protects Read-Check-Write? |
|---|---|---|
| Shared session repository | Instances read/write the same session store | No |
| Single write command | One save operation executed per store semantics | Does not protect prior read and check steps |
| JDBC transaction | Group of database operations inside a transaction | Only if all reads, checks, and writes join the same transaction at a proper isolation level |
| Atomic Redis command | A Redis command executed without interleaving with other commands | Can protect a single update, does not cover multi-step Java code automatically |
| Distributed lock | Processes coordinate so only one enters a critical section | Can serialize a code block if properly implemented and respected by all callers |

For example, `session.setAttribute("viewCount", count + 1)` only sends a value computed on the application side. The repository cannot infer that this value came from a stale snapshot or that one should be added to the latest value.

Spring Session storage details can differ between JDBC and Redis, between standard and custom repositories, and across versions. Never rely on internal key structures, SQL queries, or internal field-write mechanics to infer a concurrency guarantee not promised by the API.

## 5. Sessions Should Hold Navigation State, Not Serve as a Business Database

Sessions fit small, temporary data tied to a single client's interaction, such as:

- Language or UI preferences.
- Current cart ID or active workflow ID.
- Flash messages after a redirect.
- Reconstructible navigation state.

Data such as balances, remaining seats, inventory, promo usage counts, payment status, or order status belong in the business database or a system with atomic update mechanisms.

For instance, instead of storing remaining seats in the session:

~~~java
// Do not use the session as the authoritative source for remaining seats.
Integer remaining = (Integer) session.getAttribute("remainingSeats");
~~~

Store `remainingSeats` in a business table and use a conditional update statement. The session can simply hold `reservationId` after the reservation succeeds.

## 6. Solution 1: Conditional Update in a Single SQL Statement

If authoritative data lives in a relational database, the simplest and strongest approach is often placing the condition directly inside the update statement:

~~~sql
UPDATE EVENT_SEAT
SET AVAILABLE = AVAILABLE - 1
WHERE EVENT_ID = :eventId
  AND AVAILABLE > 0;
~~~

The database executes the update atomically on the affected row. The application checks the updated row count:

- `1`: one seat was reserved.
- `0`: no seats left or no matching event found.

Service example:

~~~java
@Transactional
public boolean reserveSeat(long eventId) {
    int updated = jdbcTemplate.update("""
            UPDATE EVENT_SEAT
            SET AVAILABLE = AVAILABLE - 1
            WHERE EVENT_ID = ?
              AND AVAILABLE > 0
            """, eventId);

    return updated == 1;
}
~~~

This illustrates the pattern with `JdbcTemplate`. Text block syntax requires Java 15+; for earlier Java versions, use ordinary SQL strings. If reserving requires creating a reservation record, creating that record and updating the count must live in the same business transaction.

Another SQL statement can increment a counter:

~~~sql
UPDATE USER_COUNTER
SET VALUE = VALUE + 1
WHERE USER_ID = :userId;
~~~

There is no need to read the old value into Java and add one. The database performs the increment against the current value inside the update statement.

## 7. Solution 2: Optimistic Locking via Version

When you need to read an object, inspect multiple fields, and write back, optimistic locking can detect requests operating on stale snapshots.

A table can include a `VERSION` column:

~~~sql
CREATE TABLE WORKFLOW_STATE (
    ID BIGINT PRIMARY KEY,
    STATUS VARCHAR(30) NOT NULL,
    VERSION BIGINT NOT NULL
);
~~~

The application reads the state along with its version, e.g., `STATUS=PENDING`, `VERSION=7`. When updating:

~~~sql
UPDATE WORKFLOW_STATE
SET STATUS = 'APPROVED',
    VERSION = VERSION + 1
WHERE ID = :id
  AND VERSION = :expectedVersion
  AND STATUS = 'PENDING';
~~~

If only one request succeeds in updating version 7, that request bumps the version to 8. Another request still using version 7 updates 0 rows and knows its snapshot is stale. The application can reload state and return a conflict error or retry per policy.

With JPA, `@Version` supports optimistic locking:

~~~java
@Entity
public class WorkflowState {

    @Id
    private Long id;

    @Version
    private long version;

    private String status;
}
~~~

When two transactions concurrently update an entity, the provider checks the version. One transaction may receive `OptimisticLockException` or its corresponding translated exception if the version has changed.

Optimistic locking fits when conflicts are infrequent and you do not want to hold row locks throughout processing. It requires explicit conflict handling; never swallow the exception and report success.

## 8. Solution 3: Pessimistic Locking When Row Locks Are Needed

For workflows where multiple transactions frequently contend for the same record, pessimistic locking can serialize reads and updates.

SQL example inside a transaction:

~~~sql
SELECT AVAILABLE
FROM EVENT_SEAT
WHERE EVENT_ID = :eventId
FOR UPDATE;
~~~

After acquiring the lock:

1. Read the current count.
2. Check the condition.
3. Update the count if the condition holds.
4. Commit or roll back the transaction to release the lock.

The lock must be acquired and held within the same transaction. Reading on one connection and updating in another transaction leaves the lock ineffective.

Pessimistic locking can block other requests, reduce throughput, or cause deadlocks if threads lock rows in inconsistent orders. Keep transactions short, lock in a consistent order, and configure appropriate timeouts. Never hold database locks while calling external APIs, sending emails, or waiting on users.

## 9. Solution 4: Redis Atomic Operations

If data requiring atomic updates genuinely lives in Redis, use appropriate Redis operations instead of Java read-check-write.

For a simple counter, `INCR` or `DECR` is atomic at the Redis level:

~~~text
INCR feature:counter:user-42
~~~

If you need to check a condition and update in one operation, use a Lua script so Redis executes the entire script as a unit without interleaving other commands:

~~~lua
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local limit = tonumber(ARGV[1])

if current < limit then
    current = redis.call('INCR', KEYS[1])
    return current
end

return -1
~~~

The application invokes the script with the corresponding key and limit. The script returns the new value on success or `-1` if the limit has been reached.

Do not apply `INCR`, `DECR`, or Lua directly to Spring Session's internal keys to modify session attributes. Storage layouts and serialization are managed by the repository; external manipulation can corrupt metadata, indexes, or data formats. If you need an atomic counter, create a separate business-domain key or table and manage its TTL/namespace explicitly.

Redis `WATCH` combined with `MULTI/EXEC` can also implement optimistic concurrency across keys. The application must handle aborted transactions and perform bounded retries; never loop infinitely under high load.

## 10. Why Isn't synchronized(session) Enough?

Some code attempts to guard a critical section with:

~~~java
synchronized (session) {
    Integer count = (Integer) session.getAttribute("count");
    if (count == null) {
        count = 0;
    }
    session.setAttribute("count", count + 1);
}
~~~

A `synchronized` block only locks an object within the same JVM. When an application runs multiple instances, Request A may hit instance 1 and Request B may hit instance 2. Each JVM has its own `session` object, so the two monitors do not coordinate with each other.

Even within a single JVM, session wrappers or objects can be created per request. Never assume two requests sharing a session ID share the same Java object and the same monitor.

If a distributed lock is genuinely needed, you must use a cluster-wide locking mechanism with timeout/lease, handling owner tokens, renewal, safe release, and mid-flight client crashes. Distributed locks add complexity and can reduce availability. For relational data updates, atomic SQL or optimistic/pessimistic locking is usually easier to verify.

## 11. A Service Transaction Does Not Automatically Cover Session Persistence

In a Servlet application using Spring Session JDBC, the repository may flush session changes during request completion. A `@Transactional` service method typically finishes its transaction before the filter saves the session at the end of the request.

Therefore, do not assume that:

~~~java
@Transactional
public void update(HttpSession session) {
    // read, check, update business database
    // and setAttribute in the same method
}
~~~

causes both business data and session state to commit/roll back as one single transaction. Actual boundaries depend on the transaction manager, repository, flush mode, and request lifecycle.

If a rule requires atomicity, place its read/check/write inside the same business transaction and update authoritative data there. The session only receives the outcome once the business operation has decided success or failure.

## 12. Idempotency and Retries

Race conditions often accompany retries. Users double-click, reverse proxies retry requests, or clients resend when no response arrives. Even when updates are transaction-protected, an operation can execute twice if the API lacks idempotency.

For creating a reservation or payment, you can use an idempotency key:

1. The client sends a unique key for a logical intent.
2. The server stores the key along with the processing result in the database.
3. The transaction checks the key and creates the business record only if the key does not exist yet.
4. Repeated requests with the same key return the stored result without repeating the business action.

Idempotency keys should be scoped to the user and operation type, have an appropriate retention window, and be enforced by database constraints/transactions. Do not store the key solely in the session, because concurrent requests can still read stale state and both pass the check.

## 13. Testing Concurrent Read-Check-Write

A sequential test will not uncover race conditions. You must launch multiple requests simultaneously and verify the final invariant.

Counter example:

- Initial value is 0.
- Send 100 concurrent increment requests.
- Expected result is 100.
- If the result is less than 100, a lost update likely occurred.

Single remaining seat example:

- Initial value is 1.
- Send 20 concurrent reservation requests.
- Exactly one request succeeds.
- Remaining count never becomes negative.
- Only one reservation record is created.

Test scenarios should:

1. Use a real database/Redis test instance.
2. Use a barrier or latch so multiple requests start almost simultaneously.
3. Send the same session cookie when testing contention on a single session.
4. Run across multiple instances or multiple application contexts when verifying cluster behavior.
5. Check both individual request responses and the final state in the datastore.
6. Repeat the test multiple times under varying load and latency.

With WebFlux, use `WebTestClient` or an async HTTP client to fire requests in parallel. With Servlet, use an executor and multi-threaded HTTP client. Do not merely invoke service methods in parallel inside the same JVM if your goal is to test behavior through filters and the session repository.

## 14. Solution Selection Matrix

| Requirement | Suitable Solution to Evaluate | Reason |
|---|---|---|
| Increment/decrement a database counter | Atomic SQL `SET value = value + 1` | Eliminates read-then-write round trip |
| Reserve if count remains above 0 | Conditional SQL update | Checks and updates in one statement |
| Update a versioned entity | Optimistic locking | Detects stale snapshots |
| High contention on a single row | Pessimistic row lock | Serializes transactions on that row |
| Simple Redis counter | `INCR`/`DECR` | Single atomic Redis command |
| Conditional check and multi-key Redis update | Lua or `WATCH`/`MULTI` | Executes conditionally and handles conflicts |
| Store per-request UI preference | Session attribute | Ephemeral data without atomic business invariants |

No single mechanism fits every case. Pick the authoritative datastore first, define the invariant to protect, and then choose the transaction or atomic operation provided by that datastore.

## 15. Common Pitfalls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Counter under-increments | Multiple requests read one value and write the same result | Use atomic increments in the database or Redis |
| Two users both reserve the last resource | Check and update occur in two separate steps | Use a conditional update or lock inside a transaction |
| `synchronized` fails to prevent bugs when scaling out | Monitor scope is a single JVM | Use atomic store operations or distributed coordination |
| Service transaction rolls back while session still changes | Session flush has a separate transaction boundary | Do not store authoritative business state in the session |
| Retries create duplicate business records | Non-idempotent API | Use idempotency keys and unique constraints |
| Single-threaded tests pass but production loses updates | Concurrent requests or multi-instance setup not tested | Add concurrency integration tests with a shared store |
| Direct Redis commands break session reads | Manual edits to Spring Session internal keys/hashes | Update only via repository API; use separate business keys for atomic counters |

## 16. Pre-Deployment Checklist

- [ ] Distinguish which data is session state and which is business truth.
- [ ] Identify invariants that must hold under concurrent requests.
- [ ] Never assume read–check–write in Java is atomic.
- [ ] Move conditions into the SQL update statement where appropriate.
- [ ] Use optimistic or pessimistic locking when conflict control is needed.
- [ ] Use Redis atomic commands/Lua for appropriate business Redis data.
- [ ] Never rely on `synchronized(session)` to lock across multiple instances.
- [ ] Never modify Spring Session internal keys with ad-hoc Redis commands.
- [ ] Verify transaction boundaries between services and the session repository.
- [ ] Design idempotency for operations that can be retried.
- [ ] Test multiple concurrent requests sharing a session cookie across multiple instances.
- [ ] Measure conflict rates, retry counts, latency, and persistence errors.

Read, check, then write are three separate steps until the datastore executes them within a transaction or atomic operation with appropriate guarantees. Spring Session shares session state across requests and instances, but it does not automatically lock application logic. Keep sessions for temporary state; for business rules, use conditional SQL, optimistic/pessimistic locking, or Redis atomic operations at the authoritative datastore, and test with concurrent requests to prove invariants hold.
