# Disconnection During Writes and Ambiguous Update Outcomes

When Spring Session writes a session to Redis or JDBC, the application sends an operation to the datastore and waits for confirmation. If the connection drops or times out after the command was sent but before the application receives a reply, the application cannot conclude that the operation failed. The datastore may never have received the command, may have received it without executing, may have executed and committed it, or may have executed it while the reply was lost in transit. This is an **ambiguous outcome** (ambiguous commit) state.

This problem differs from validation errors or connection errors guaranteed to occur before sending any command. Blindly retrying every exception can execute a non-idempotent operation twice. Treating every timeout as a failure can report an error even though the session or business state actually updated. Treating every timeout as a success can let the application proceed based on state that was never saved.

In `SPRING_SESSION`, session writes must be separated from business commits. A session holds experience and authentication state; it should not serve as the sole source of truth for orders, payments, or transactions. This lesson covers classifying Redis/JDBC write outcomes, designing safe retries, handling sessions and cookies when responses fail mid-flight, preventing duplicate business mutations, observing incidents, and testing network faults.

## 1. What Happens When a Connection Drops During a Write?

A network write operation passes through several stages:

1. The application prepares data and acquires a connection.
2. The client encodes and transmits a command or SQL statement.
3. The network delivers the payload to Redis/database.
4. The datastore receives and executes the operation.
5. The datastore commits or applies the change.
6. The datastore sends an acknowledgement/response.
7. The client receives the response and returns the result to Spring Session code.
8. The application completes the HTTP response; the session cookie may be sent to the browser.

Disconnection at each stage carries a different meaning. If the client knows for certain it could not acquire a connection and sent no bytes, the operation could not have executed over that connection. Yet if the request was sent and the connection dropped before receiving acknowledgement, the application generally does not know whether the datastore applied the change.

```mermaid
sequenceDiagram
    participant A as Spring application
    participant C as Redis/JDBC client
    participant D as Redis or database
    A->>C: save(session)
    C->>D: write command / SQL
    D->>D: apply change or commit
    D--xC: acknowledgement lost / connection closed
    C-->>A: timeout or connection exception
    Note over A,D: Application cannot be sure whether change was applied
    A->>A: Classify error and choose recovery policy
```

A timeout only indicates the client did not receive a result within the allowed window. It does not prove the datastore failed to execute. This is the central point when handling `RedisConnectionFailureException`, Lettuce/JDBC timeouts, `DataAccessException`, or connection reset errors.

## 2. Distinguishing Three States of a Write Operation

| State | Example | What can be concluded |
|---|---|---|
| Definitely not sent | Failed to acquire connection before sending command; validation failed before persistence | The write operation was not sent over that connection |
| Ambiguous outcome | Client sent command/SQL then timed out, socket closed, or lost acknowledgement | The datastore may or may not have applied the change |
| Confirmed | Client received success response or transaction manager confirmed commit | Client has evidence the operation completed per datastore contract |

In practice, exceptions do not always reveal the exact stage. An apparent connection failure may happen after bytes were transmitted. Never deduce commit status from an exception class name alone; inspect the driver, protocol, logs, and timing. Without definitive proof, treat the state as an ambiguous outcome.

### 2.1. A Timeout Is Not a Rollback

Rollback is only meaningful when the transaction manager/datastore actually rolls back and the client receives confirmation. If the connection drops during commit, the client may not know whether the transaction committed. An application-side transaction timeout does not automatically undo changes already committed on the server.

With Redis, a single command usually executes atomically on the server, yet the client can still lose the reply after execution. With JDBC, the database can commit the transaction and then lose the connection before the client receives acknowledgement. Both cases can produce an ambiguous outcome.

### 2.2. Do Not Turn Datastore Errors into Missing Sessions

If a repository session read times out, never catch the exception and return `null` as though the session expired. `session not found` and `datastore unavailable` mean entirely different things:

- Session missing/expired: can follow unauthenticated flow or mint a new session per policy.
- Redis/JDBC unreachable: authentication state cannot be verified; requests requiring sessions must be handled as infrastructure errors.

Turning outages into empty sessions logs users out en masse, lets applications overwrite newer state with fresh sessions, and blinds dashboards from distinguishing store failures from expired sessions.

## 3. Ambiguous Writes in Spring Session

Spring Session may save the session at request completion depending on stack and repository. In the Servlet stack, `SessionRepositoryFilter` coordinates saving `HttpSession` before the response commits. In WebFlux, `WebSessionManager` and reactive repositories participate in `WebSession` lifecycle. If saving fails, the response may fail before the browser receives the cookie or full response body.

However, datastore state and browser state are two separate things:

- A new session may have been written to Redis/JDBC while the response failed before the cookie reached the browser. That session may become orphaned and expire by TTL.
- An existing session may have updated in the datastore while the browser never received the response. The browser still holds the old cookie, yet its next request may read the new state.
- A session ID may have rotated after login/session fixation protection; if saving succeeded yet the new cookie never reached the browser, the browser keeps sending the old ID and may have to re-authenticate.
- Logout may have deleted the session in the datastore while the cookie-expiration header failed to reach the browser. The browser still sends the old cookie; the server must treat the invalidated ID as having no valid session.

Never assume a failed response means the session save failed, or that an existing cookie means the old session remains valid.

## 4. Redis: Command Executed but Acknowledgement Was Lost

With Redis, the client sends commands over TCP. The server may execute the command and send a reply; if the connection closes after server execution yet before client receipt, the client sees only a timeout/connection error. For example:

```text
Client                         Redis
  |                              |
  |--- HSET session key ... ---->|
  |                              | apply HSET
  |<--- lost response -----------X
  |                              |
  |--- client timeout -----------|
```

If you retry the exact same `HSET field value` with the same field and value, the final state for that field is usually identical. However, that does not guarantee the entire session repository `save` is idempotent: the repository may execute multiple commands to save the session, update expiration keys/indexes, or publish notifications. Command sequences vary by repository and Spring Session version.

Checkpoints to verify:

- Which commands were sent and may already have executed?
- Does repository `save` involve multiple commands, scripts, or transactions?
- Is TTL reset or updated alongside attributes?
- Could auxiliary keys/indexes be partially updated?
- Does the client auto-retry commands at the driver layer?
- Do subsequent reads hit the primary or a lagging replica?

Never assume one `sessionRepository.save(session)` call maps to a single atomic Redis command. Check the contract/version and measure actual behavior before making recovery guarantees.

## 5. JDBC: Disconnection Around Commit Time

With JDBC, a save operation may run inside a transaction. If the connection drops before sending `COMMIT`, the database generally rolls back upon detecting the closed socket. Yet if the database committed and the acknowledgement was lost, the application does not know the transaction succeeded.

```mermaid
sequenceDiagram
    participant A as Spring application
    participant T as JDBC driver / transaction manager
    participant DB as Database
    A->>T: update session attributes
    T->>DB: UPDATE / INSERT
    DB-->>T: statement executed
    T->>DB: COMMIT
    DB->>DB: Commit transaction
    DB--xT: Commit acknowledgement lost
    T-->>A: connection exception
    Note over A,DB: Transaction may have committed despite client error
```

Retrying a transaction that sets identical absolute values may be idempotent depending on SQL, triggers, and side effects. If the transaction increments counters, inserts rows without unique keys, or emits external side effects, retrying can produce duplicate results.

With Spring Session JDBC, writing a session can touch both the session row and attribute rows. Exact transaction boundaries depend on repository implementation, transaction manager, and how the repository is invoked. Never assume the entire request's business transaction and session save always share one transaction or commit atomically together.

## 6. Session Save Does Not Equal Business Transaction Commit

A single request may perform two tasks:

1. Update business data in a database, e.g., creating an order.
2. Update the session, e.g., storing `lastOrderId` or wizard step.

These two operations may span separate resources or transaction boundaries. For instance, the business database commits while Redis session save times out; or the session save succeeds while the business transaction rolls back. Never assume Spring automatically creates a distributed transaction across Redis and JDBC.

| Business DB | Session store | Resulting state to handle |
|---|---|---|
| Commit succeeded | Save succeeded | Both business state and session updated |
| Commit succeeded | Save definitely failed | Business work completed; session may not reflect new state |
| Commit succeeded | Save ambiguous | Business work completed; never retry business action just because session save timed out |
| Rollback | Save succeeded | Session may reference business state that does not exist |
| Business DB outcome ambiguous | Any session save outcome | Must resolve business outcome via idempotency/transaction record before retrying |

Sessions should hold only UX-supporting state such as current step, temporary selections, or reference IDs. Critical business data needs its own source of truth. If the session records `orderCreated=true` while the order transaction never committed, that flag must never serve as proof the order exists.

## 7. Safe Retries Require Idempotency

An idempotent operation can be executed multiple times with the same input yielding the same final state as executing once. For example, setting a session attribute to a deterministic value:

```java
session.setAttribute("ui.locale", "vi-VN");
```

Retrying with the same value leaves the attribute's final state unchanged. By contrast, the following operations are not naturally idempotent:

```java
session.setAttribute("cart.item.count",
        currentCount + requestedQuantity);
```

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :id;
```

Executing the same command twice changes quantity or balance twice. Setting a new attribute with an incrementing value, appending to a list, or sending an email can likewise duplicate side effects.

Before retrying, classify the operation:

- **Writing an absolute value:** may be idempotent given the same key, same value, and no extra side effects.
- **Increment/decrement or append:** usually not idempotent without an operation ID/deduplication.
- **Creating records:** requires a unique key or idempotency record to avoid duplicates.
- **Sending events/payments/emails:** requires deduplication or a transactional outbox/inbox.
- **Saving an entire session snapshot:** may overwrite newer updates from concurrent requests even when retrying the same snapshot.

Never label an operation idempotent merely because its HTTP method is `PUT` or the repository method is named `save`. Idempotency depends on data semantics and side effects.

## 8. Idempotency Keys for Business Operations

For endpoints with side effects, clients can send a stable idempotency key per business intent. The server stores this key in the database with a unique constraint and the execution result. When the client retries after a timeout, the server finds the processed key and returns the prior result instead of re-executing side effects.

Example idempotency tracking table:

```sql
CREATE TABLE operation_deduplication (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    result_reference VARCHAR(100),
    created_at TIMESTAMP NOT NULL
);
```

High-level processing flow:

1. Receive the idempotency key and canonicalize the request.
2. Compute a request hash to detect key reuse with a different payload.
3. Inside a transaction, insert the unique-key record or read the existing record.
4. If already completed, return the stored result.
5. If unprocessed, perform the business mutation and record the outcome in the same transaction.
6. Commit the transaction.
7. If connection drops around commit, the retry looks up the key to learn whether the operation was recorded.

If the same idempotency key arrives with a different request hash, return a conflict error; never reuse a key for a different intent. Keep idempotency records longer than the client retry window and aligned with reconciliation windows.

An idempotency key is not a session ID. A session ID identifies a browser session; an idempotency key identifies one business intent. Never use the session cookie as a deduplication key for payments or order creation.

## 9. Keeping Business Updates and Deduplication in the Same Transaction

To avoid committing a business mutation without the idempotency record—or vice versa—store both inside the same database transaction when backed by one database:

```java
@Transactional
public OrderResult createOrder(
        String idempotencyKey,
        CreateOrderCommand command) {

    String requestHash = hash(command);
    OperationRecord existing = operationRepository
            .findByKey(idempotencyKey)
            .orElse(null);

    if (existing != null) {
        existing.assertSameRequest(requestHash);
        return existing.toResult();
    }

    Order order = orderRepository.save(Order.from(command));
    operationRepository.save(OperationRecord.completed(
            idempotencyKey, requestHash, order.getId()));

    return OrderResult.from(order);
}
```

This is a logical sketch; concurrent execution must rely on the unique constraint and handle races when two requests insert the same key simultaneously. Checking `findByKey` first and inserting without handling unique violations is insufficient. Catch the conflict appropriately, read the existing record in a fresh transaction if needed, and return the committed result.

When side effects hit external systems—such as publishing messages or calling payment providers—use the provider's idempotency key and/or a transactional outbox. Avoid holding database transactions open while waiting on external network calls whenever possible.

## 10. Retrying Session Operations: When Safe and When Not

Retrying session store operations requires more care than retrying pure reads:

| Operation | Suggested retry policy |
|---|---|
| Reading session after connection error | Bounded retry if error is transient and reading from the right source; if still failing, return infrastructure error |
| Setting attribute to a fixed absolute value | Bounded retry possible if repository operation is safe and will not overwrite a newer snapshot |
| Incrementing counters/appending lists in session | Do not retry blindly; require operation ID or move critical state to a store with atomic updates |
| Creating a new session | Retries may create orphan sessions; accept TTL cleanup and verify cookie lifecycle |
| Invalidating/deleting a session | Deletes are usually idempotent by key, though events/side effects and response outcomes still require checks |
| Rotating session ID | Do not retry blindly; may mint another new ID or desynchronize browser and server |
| Business operation + session save | Retry business via its own idempotency key; handle session state as an independent step |

Retries can absorb brief transient glitches yet worsen load during an outage. Retry only recoverable errors, cap attempts, use exponential backoff with jitter, and enforce a total deadline shorter than the request timeout. Never retry authentication/ACL failures, serialization incompatibilities, schema errors, or invalid data.

## 11. Retrying an Entire Request Can Duplicate Business Work

An anti-pattern is automatically replaying the entire HTTP request when session save times out. The request may already have executed business side effects before failing at session commit.

Example:

1. Controller calls `orderService.createOrder()`.
2. Database commits the order successfully.
3. Response finishes and Spring Session attempts to save the session.
4. Redis connection times out.
5. Server returns an error or closes the connection.
6. Browser/client retries the `POST`.
7. A second order is created if the business endpoint is not idempotent.

The solution is protecting the business operation with an idempotency key/unique business reference, not merely retrying the session repository. A session save failure must never cause a retried request to create a second order.

If an endpoint has side effects, define the business commit point and how clients query outcomes by request ID. Session state can be refreshed afterward via a separate action, rather than serving as the sole proof of whether business work ran.

## 12. Stale Session Snapshots and Lost Updates After Retry

Even when setting an attribute is idempotent on a single snapshot, retrying a full save of a stale session snapshot can overwrite newer data updated by another request.

Example:

1. Request A reads session version V1 with `cartStep=1`.
2. Request B reads V1, updates `cartStep=2`, and saves successfully.
3. Request A times out while saving a partially modified V1 snapshot.
4. A retries the stale snapshot.
5. B's `cartStep=2` may be overwritten by A's older data, depending on repository/save semantics.

Therefore, retrying cannot just examine whether a command is idempotent with itself; it must consider concurrency and snapshot freshness. Mitigations:

- Keep session attributes small, storing temporary state only.
- Avoid updating the same attribute from concurrent requests.
- Use immutable values and replace entire attributes intentionally.
- Use versioning/compare-and-set in the business store when optimistic concurrency control is required.
- Move critical counters or workflows to a repository supporting atomic updates.
- Never retry an old snapshot after learning a newer request ran unless version checks exist.

## 13. Do Not Assume Redis and JDBC Share Identical Semantics

Redis and JDBC share network failure modes, yet execution and observation differ:

| Aspect | Redis | JDBC |
|---|---|---|
| Write unit | Command, script, or repository command sequence | SQL statement/transaction |
| Ambiguous outcome | Command may have run, reply lost | Transaction may have committed, acknowledgement lost |
| Atomicity | Single command atomic; multi-command sequences not automatically atomic | Atomicity inside transaction per database/transaction manager |
| Retry | Depends on command, script, and repository `save` semantics | Depends on SQL, transaction boundaries, unique constraints, and side effects |
| Checking state | Read key/session from proper primary; watch replica lag | Query from fresh DB connection/transaction; watch isolation/replica lag |
| Data cleanup | TTL/expiration and eviction | Expiration cleanup queries/jobs and batch deletes |

Do not apply one blanket recovery policy to all repositories. Inspect your exact deployed Spring Session version, Redis client, JDBC driver, transaction manager, and datastore topology.

## 14. Reading Back After a Timeout Helps, but Does Not Always Prove Outcomes

After an ambiguous write, one diagnostic technique is reading the session back from the Redis primary or database primary:

- Seeing the new value provides evidence the operation had been applied by read time.
- Seeing the old value does not prove the operation never ran: the command may still be in flight, rolled back, overwritten by another request, or read from a lagging replica.
- If the read-back also times out, the outcome remains unknown.

Read-backs must avoid accidentally creating a new session or refreshing TTL if doing so alters state. Use an appropriate repository/API lookup by known ID; never test with a fresh cookie-less browser request.

With JDBC, reading on a new connection/transaction after the failed transaction closes can reveal committed state. Yet reading from an asynchronous replica can return stale data. With Redis replication, replica reads can return pre-write state. Know your client routing before drawing conclusions from read-after-write.

Read-after-write is an investigation/reconciliation tool, not a replacement for idempotency. Under concurrent updates, the current value does not necessarily reveal which exact request committed.

## 15. Handling Cookies and Responses When Session Save Is Ambiguous

A session ID cookie proves the browser sent back an identifier, not that the session record still exists or the latest save committed.

Scenarios:

| Scenario | What might the browser hold? | Safe behavior |
|---|---|---|
| Create new session, save fails before confirmation | May not have received cookie | Return appropriate error; any orphaned written session expires by TTL |
| Update existing session, save committed but reply lost | Old ID cookie remains | Next request reads current state; do not repeat business side effects |
| Update session not committed | Old ID cookie remains | Next request may read older snapshot; treat as un-updated state |
| Rotate ID, new cookie never reached browser | Browser holds old ID | May require re-login; never accept invalidated old ID |
| Logout deleted session, cookie expiration lost | Browser sends old cookie | Server treats non-existent ID as unauthenticated; may re-send cookie expiration |

Never return fake success just to preserve UX when the session store fails. For endpoints requiring sessions to authenticate or guard state, if the session cannot be verified, fail closed per security policy. Sessionless public endpoints may continue operating if they do not depend on that state.

## 16. Error Handling at the Web and Service Layers

Distinguish business errors, validation errors, and infrastructure errors:

- Validation/domain error: return 4xx per contract.
- Session missing/expired: treat as unauthenticated or create new session per normal flow.
- Datastore timeout/unavailable: return appropriate infrastructure error, typically 5xx/`503` per API contract; never pretend it is 404 or anonymous.
- Ambiguous business commit: instruct client to reuse idempotency key or provide an operation status lookup endpoint.

An example boundary exception handler that preserves correlation IDs and returns a stable response:

```java
@RestControllerAdvice
class InfrastructureExceptionHandler {

    @ExceptionHandler({
            RedisConnectionFailureException.class,
            QueryTimeoutException.class
    })
    ResponseEntity<ProblemDetail> handleStoreUnavailable(
            RuntimeException exception) {

        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Session store temporarily unavailable");
        problem.setDetail(
                "Unable to confirm save state. Please retry with the same request key if the endpoint supports it.");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(problem);
    }
}
```

This is a conceptual example; exact exception classes depend on your Redis client, Spring Data Redis, JDBC driver, and transaction manager. Do not catch all `DataAccessException` instances and always return `503` if some are unrecoverable schema/serialization errors. Classify exceptions by cause and log safely internally.

Responses should avoid leaking Redis hostnames, SQL, credentials, or stack traces. If an API supports retries, return correlation/operation IDs and instruct clients to preserve the same idempotency key rather than minting a new key for the same intent.

## 17. Bounded Retries, Backoff, and Circuit Breakers

A retry policy should include:

- An allowlist of transient errors eligible for retry.
- Low maximum retry attempts and bounded total duration.
- Exponential backoff with jitter so instances do not retry in lockstep.
- Total deadline smaller than the request deadline or coordinated by policy.
- Cancellation if the client already aborted the request.
- Metrics for retry counts and final outcomes.
- Circuit breakers/bulkheads when datastore outages persist.

For instance, backoff intervals might step like 50 ms, 100 ms, 200 ms with jitter and at most 2–3 attempts, though exact figures must reflect real latency/SLOs. Never hardcode one set of numbers for all systems.

A circuit breaker stops requests from piling into a failing datastore. When open, session-requiring endpoints can fail fast with `503` instead of waiting through repeated timeouts. Health/readiness policies must reflect datastore dependencies; however, never let liveness probes execute heavy query chains.

Retries in client libraries, Spring Retry, Resilience4j, and service code can stack multiplicatively. Calculate total attempts across the whole stack: three layers each retrying three times can generate far more sends than intended.

## 18. Do Not Arbitrarily Fall Back to a Local Session Store

When Redis/JDBC is unavailable, switching an instance to an in-memory session store creates divergent state:

- Request to instance A reads session from Redis.
- Redis fails; A temporarily stores session locally.
- Next request hits instance B, which cannot see A's local session.
- Once Redis recovers, local data may never merge or may overwrite newer state.

This is split-brain session state. Never silently fall back to local memory unless the architecture explicitly designs consistency, affinity, recovery, and security. For authenticated sessions, failing closed/`503` is usually far safer than spinning up unsynchronized temporary stores.

If a product requires degraded mode, define upfront which endpoints work sessionless, which data is ephemeral, how long degraded mode lasts, and how recovery works. Never swap repositories silently during an outage.

## 19. Observing and Logging Without Exposing Sessions

When recording ambiguous writes, log this metadata:

- Correlation/request ID and business operation ID.
- Application instance, deployment version, and repository type.
- Operation class: find/save/delete/rotate, without full session IDs.
- Start timestamp, duration, and timeout stage if known.
- Exception class/cause, retry count, and circuit breaker state.
- Classification outcome: known-not-sent, confirmed, ambiguous, or reconciled.
- Redis primary/cluster shard or JDBC datasource name at a safe abstraction level.

Do not log:

- Session cookies or full session IDs.
- Serialized session attributes, `SecurityContext`, or access/refresh tokens.
- Passwords, secrets, or raw SQL bind values holding sensitive data.
- Principals/emails/user IDs as high-cardinality metric labels.

Metrics should track session save timeout rate, repository error rate, unknown outcome counts, retry attempts, prevented duplicate operations, recovery duration, and datastore latency. Alert when unknown outcomes spike, while avoiding counting connection failures that definitely never sent commands as ambiguous.

## 20. Testing Disconnections at the Exact Moment

A unit test mocking a `TimeoutException` only tests exception handling code. It does not prove whether the datastore executed the command before dropping the connection. Testing ambiguous outcomes requires fault injection close to the wire protocol.

### 20.1. Testing Redis

Use Redis Testcontainers with a proxy/fault injector such as Toxiproxy in test environments:

1. Start Redis and the application using Spring Session Redis.
2. Create a session and save a baseline marker.
3. Configure the proxy to forward the command to Redis yet sever the response/connection before the client receives acknowledgement.
4. Send a session-updating request through the application.
5. Verify the application receives a timeout/connection error.
6. Use a separate admin connection to read the key from the primary to verify whether the server applied the update.
7. Restore the network and send the next request with the valid cookie.
8. Verify behavior neither duplicates side effects nor overwrites newer updates.

To simulate "server applied but reply lost", ensure the proxy cuts the reply after Redis processes the command; cutting the network before the command reaches the server tests a different scenario.

### 20.2. Testing JDBC

With JDBC, use a database container and network-layer proxy/fault injection:

1. Create an operation record and baseline session.
2. Send an update transaction.
3. Sever connectivity right around commit acknowledgement.
4. Verify the client receives an error.
5. Open a fresh connection and verify whether state committed.
6. Retry with the same idempotency key.
7. Verify the business row exists only once and the operation result remains stable.

The tricky part is pinpointing exact database commit timing versus network cut timing. Use proxy logs, database logs, or test transaction instrumentation to verify where the fault landed. A test that kills the connection before `COMMIT` is sent does not test post-commit acknowledgement loss.

### 20.3. Failure Matrix to Test

| Fault point | Possible state | Key assertion |
|---|---|---|
| Cannot acquire connection | Definitely not sent via that connection | No side effect; error classified transient |
| Cut before command reaches server | Not executed | Policy-bounded retry creates no duplicate |
| Server executed, reply lost | Ambiguous | Read/reconcile resolves state; business work not repeated |
| JDBC commit finished, ack lost | Ambiguous | Same idempotency key returns committed result |
| Session save fails at response commit | Session may or may not be saved | Cookie/response behavior verified; business operation not repeated |
| Extended Redis/JDBC outage | Store unavailable | Circuit breaker/`503`; no silent local fallback |
| Concurrent retries from multiple clients | Duplicate attempts | Unique key/atomic dedupe guarantees one outcome |

## 21. Example Idempotency Test on Client Retry

Service tests should send the same key twice and verify only one order is created. Illustrative pseudocode:

```java
@Test
void repeatedRequestWithSameKeyReturnsSameOrder() {
    String key = "checkout-req-9f3a";
    CreateOrderCommand command = sampleCommand();

    OrderResult first = service.createOrder(key, command);
    OrderResult second = service.createOrder(key, command);

    assertThat(second.orderId()).isEqualTo(first.orderId());
    verify(orderRepository, times(1)).insert(any());
}
```

The test above covers unit-level behavior; add database integration tests to verify unique constraints, transactions, and concurrent requests. A concurrent test should run two invocations with the same idempotency key and prove one transaction wins while the other reads the stored result. If payload differs under the same key, tests must verify conflict rejection.

Session updates also require dedicated tests: retrying an absolute-value write can preserve identical state; retrying increments must be guarded by operation IDs/atomic operations or disallowed from retrying. Never substitute business idempotency tests for session repository semantics tests.

## 22. Recovery After the Datastore Returns

Once Redis/JDBC is healthy again:

1. Restore connection pools/clients and verify primary/topology.
2. Do not blindly replay timed-out requests lacking idempotency keys.
3. For business operations carrying operation IDs, look up state and return committed results or proceed per policy.
4. For sessions, let subsequent requests read from the primary repository; missing/expired sessions follow authentication policy.
5. Verify cookie rotation/logout prevents accidental acceptance of old IDs.
6. Confirm orphaned sessions expire via TTL/cleanup policy.
7. Cross-check error rates, retry rates, queue backlogs, and datastore latency.
8. Ease retry/backoff pressure as the system stabilizes; avoid post-outage stampedes.

You do not need to recover every orphaned session if they hold temporary state bounded by TTL. Avoid running immediate full scans post-outage solely to hunt suspicious keys; rely on metrics, sampling, and existing cleanup mechanisms.

## 23. Common Issues and Fixes

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Timeout treated as definite failure | Lost acknowledgement after server commit | Mark outcome unknown and reconcile via operation ID/appropriate read |
| Retrying `POST` creates two orders | Non-idempotent business operation | Use idempotency key and database unique constraint |
| Retrying session save loses newer updates | Stale snapshot retry overwrites another request | Avoid shared mutable state; use version/CAS for critical state |
| Users logged out on Redis timeout | Exception converted to session-not-found | Distinguish datastore outage from expired session; fail closed/`503` per policy |
| New cookie never reached browser after login | Save/response failed around session ID rotation | Require safe re-login; never accept invalidated old ID |
| Logout response failed yet session deleted | Delete committed, cookie expiration lost | Subsequent requests must reject old ID; may re-issue cookie expiration |
| Retry storm when Redis recovers | All instances retry simultaneously | Backoff+jitter, concurrency limits, and circuit breakers |
| Local fallback creates divergent node sessions | Split-brain state | Never silently fall back; define degraded mode upfront |
| JDBC transaction timeout misread as rollback | Commit acknowledgement lost | Look up operation record via fresh connection/transaction |
| Read-back returns stale state | Reading lagging replica or overwritten by concurrent request | Read appropriate primary; account for concurrency and topology |
| Duplicated events/side effects | Retries or duplicate event delivery | Make listeners/consumers idempotent and deduplicated |

## 24. Design and Operations Checklist

- [ ] Distinguish known-not-sent, confirmed, and ambiguous outcomes.
- [ ] Never treat timeouts as proof of rollback.
- [ ] Classify errors by stage and driver/repository behavior.
- [ ] Never turn datastore outages into session-not-found or anonymous state.
- [ ] Never retry entire requests with side effects without idempotency.
- [ ] Use dedicated idempotency keys for business operations; never use session IDs.
- [ ] Enforce unique constraints and persist operation outcomes inside matching transactions.
- [ ] Retry session operations only when semantics and concurrency permit.
- [ ] Never retry stale session snapshots that can overwrite newer updates.
- [ ] Bound retries, backoff, jitter, deadlines, and concurrency.
- [ ] Track cookie issuance, session ID rotation, and logout behavior when responses fail.
- [ ] Never fall back silently to local session stores when Redis/JDBC is unavailable.
- [ ] Log correlation/operation IDs and exception metadata; never log cookies/session payloads.
- [ ] Test reply loss after a Redis command or JDBC commit has already been applied.
- [ ] Test concurrent retries, duplicate prevention, and post-outage recovery.

A disconnection during a write does not tell you for certain whether the session or transaction failed. Redis may have executed the command while the reply was lost; JDBC may have committed while the acknowledgement never reached the client. Therefore, classify ambiguous outcomes explicitly, avoid blind retries, and decouple session persistence from business transactions. For business actions with side effects, idempotency keys paired with unique constraints/transaction records make client retries safe. For sessions, retry only operations with safe semantics, avoid overwriting newer state with stale snapshots, and handle cookies according to actual state. When the datastore cannot verify sessions, treat it as an infrastructure error rather than an expired session; combine backoff, circuit breakers, observability, and fault-injection tests to recover predictably.
