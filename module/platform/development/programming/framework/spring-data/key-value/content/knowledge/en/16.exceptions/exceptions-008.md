# Designing Safe Idempotent Operations and Retry Conditions After Errors

In a Spring Data KeyValue application, a save or update request may be sent multiple times due to client retries, network timeouts, a worker reprocessing a message, or an application restarting mid-flight. If each execution generates a new ID or repeats side effects, data can become duplicated, state corrupted, or a business action executed multiple times.

Two techniques must be designed together:

- **Idempotency (safe repeatability):** executing the same request multiple times leaves the system in the same business state as executing it once.
- **Retry:** re-executing an operation when an error is likely transient and a subsequent attempt has a chance of succeeding.

Retries are safe only when the operation is idempotent or an equivalent deduplication mechanism is in place. In particular, a timeout does not prove the previous write failed: the backend may have completed the write while the response failed to reach the application.

In Spring Data KeyValue, the **keyspace + ID** pair is the foundation for identifying a record. However, a repository or `KeyValueTemplate` does not automatically provide exactly-once guarantees for every operation. The application must define the idempotency key, write rules, adapter atomicity capabilities, and how uncertain outcomes are handled.

## 1. What Is Idempotency?

An operation is considered idempotent if repeating it with the same input does not change the business outcome after the first execution.

This can be expressed in terms of state S and operation f:

\[
f(f(S)) = f(S)
\]

For example, setting an order status to CONFIRMED can be idempotent if every call sets the same status. Conversely, incrementing a quantity by 1 is not idempotent because each call increases the value further.

| Operation | Can Be Idempotent? | Condition |
|---|---|---|
| Read entity by ID | Yes, regarding side effects | Does not mutate data; results may differ if data changes concurrently |
| Write the same entity to the same ID | Potentially | Backend has appropriate overwrite semantics and the payload does not generate changing values each time |
| Set a status to a fixed value | Potentially | Same request always sets the same status |
| Delete an ID | Usually idempotent regarding final state | Absence of the record is treated as the desired state; accompanying side effects must be deduplicated |
| Increment a counter | No | Each call mutates the value |
| Append an item to a list | Not by default | Needs an item ID or deduplication mechanism |
| Send email/payment/message | Not by default | Downstream system must support idempotency or deduplication |

Idempotency refers to **business effects**, not merely whether a line of code can run multiple times. For instance, saving the same entity again might keep the primary data intact yet emit another audit event, send a notification, or update a timestamp. In that case, the overall operation is not necessarily idempotent.

## 2. Distinguishing Idempotency from Exactly-Once

Idempotency ensures safe handling when the same request executes multiple times. Exactly-once is a stronger guarantee that an effect occurs strictly once within a defined scope.

In distributed systems, an application typically cannot know for certain whether a request was processed if the connection drops after the backend receives it. Therefore, the common design is:

1. Allow the request to be re-sent.
2. Use a stable idempotency key to identify the same logical request.
3. Store the outcome or processing state so subsequent calls can return the previous result.
4. Use atomic operations or suitable transactions to prevent two requests from claiming the same key concurrently.
5. Make event/message consumers capable of deduplication.

This achieves an effect close to single execution at the business level. Do not advertise a `KeyValueTemplate` operation as exactly-once if the backend and processing workflow lack the required guarantees.

## 3. Using Stable Keyspaces and IDs

With Spring Data KeyValue, entities are typically mapped to a keyspace and have an ID property:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

If each retry generates a new UUID, each attempt can create a different `Customer` record. Generate the ID once outside the retry boundary or derive a stable ID from a suitable business key.

Example:

```java
String customerId = request.customerId();

// Keep the same customerId across all retry attempts.
Customer customer = new Customer(
        customerId,
        request.name(),
        request.email()
);

return retryExecutor.execute(() -> repository.save(customer));
```

In this example, `request.customerId()` must remain stable across resends of the same request. If the ID is generated randomly, generate it before retries start and persist it so subsequent retries use that exact same ID.

Distinguish among:

- **Entity ID:** identifies the entity within a keyspace.
- **Idempotency key:** identifies the business request to recognize resends.
- **Event ID:** identifies an event so consumers can prevent duplicate processing.

These three values may coincide in a simple design, but they do not have to be identical. For example, multiple updates to the same `Customer` share the same entity ID while carrying different idempotency keys.

## 4. Designing an Idempotency Record

For an order- or customer-creation API, the client can send an `Idempotency-Key` header. The server uses that value to identify the logical request.

An idempotency record can store:

| Field | Purpose |
|---|---|
| id | Idempotency key, annotated with @Id |
| requestFingerprint | Hash of the canonicalized payload |
| status | IN_PROGRESS, COMPLETED, or other required processing status |
| resultReference | Created entity ID or result code |
| createdAt | Processing start timestamp |
| completedAt | Completion timestamp |
| expiresAt | Key expiration timestamp, if policy permits |

Entity example:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("idempotency-records")
public class IdempotencyRecord {

    @Id
    private String id;

    private String requestFingerprint;
    private String status;
    private String resultReference;
    private Instant createdAt;
    private Instant completedAt;

    protected IdempotencyRecord() {
    }

    // Constructors and accessors omitted in this example.
}
```

When receiving a request:

1. Canonicalize the payload according to stable rules.
2. Compute the request fingerprint.
3. Look up the record by idempotency key.
4. If already COMPLETED with a matching fingerprint, return the stored result.
5. If the key exists with a different fingerprint, reject because the same key is being reused for another request.
6. If absent, claim ownership of the key via an atomic operation.
7. Execute the business logic and persist the result.
8. Mark the record COMPLETED.

Do not include the current timestamp, a fresh UUID, or unstable field ordering in the fingerprint. Two semantically identical payloads must normalize to the exact same representation before hashing.

## 5. Avoiding Race Conditions When Claiming an Idempotency Key

A common mistake is executing the sequence:

```java
IdempotencyRecord existing =
        operations.findById(idempotencyKey, IdempotencyRecord.class);

if (existing == null) {
    operations.insert(newRecord);
}
```

This snippet does not guarantee uniqueness when two requests run concurrently. Both can read `null` and then both write. Checking before writing and writing afterward are two separate operations.

To prevent race conditions, the backend must provide an atomic primitive such as:

- Insert-if-absent or put-if-absent.
- A unique constraint on the idempotency key.
- Compare-and-set.
- Transactions with appropriate isolation.
- A bounded distributed lock with fencing tokens where needed.

The general `KeyValueAdapter` does not guarantee that every implementation supports compare-and-set or conditional insert. When using `KeyValueTemplate`, verify which atomic primitives the actual adapter supports. Do not assume `repository.save()` automatically creates a unique constraint or distributed lock.

You can encapsulate this capability behind a dedicated abstraction:

```java
public interface IdempotencyStore {

    /**
     * Atomically creates a record if the key is not already claimed.
     * Returns true only for the caller that successfully claims it.
     */
    boolean tryStart(
            String key,
            String requestFingerprint,
            Instant startedAt
    );

    IdempotencyRecord find(String key);

    void markCompleted(
            String key,
            String resultReference,
            Instant completedAt
    );
}
```

This is an application-defined contract. The implementation must use atomic backend primitives; an implementation that merely calls `find` then `save` does not satisfy the contract under concurrent requests.

## 6. Handling the Same Idempotency Key with a Different Payload

One idempotency key should represent only one logical request. If a client sends the same key with a different payload, the server must not silently return the old result or overwrite the idempotency record.

Example:

| Attempt | Idempotency key | Payload | Outcome |
|---|---|---|---|
| 1 | req-1001 | Create customer An | Process and save result |
| 2 | req-1001 | Create customer An | Return result from attempt 1 |
| 3 | req-1001 | Create customer Binh | Report conflict |
| 4 | req-1002 | Create customer Binh | A new request |

The fingerprint should include fields that determine business meaning. Do not hash raw JSON verbatim if field order, date formatting, or whitespace can vary across serializations.

When detecting the same key with a different fingerprint, return HTTP 409 Conflict or an equivalent business error. The response should instruct the client to use a new idempotency key for a new request.

## 7. Timeouts and Uncertain Outcomes

Timeouts are the most hazardous scenario when retrying data writes. For example:

1. The application sends a write command to the backend.
2. The backend writes successfully.
3. The response is lost over the network.
4. The application times out and does not know whether the data was written.

If a new ID is generated and resent, data may be duplicated. If a counter increment or payment dispatch is repeated, the effect can occur twice.

How to handle this:

- Reuse the same entity ID and idempotency key.
- Re-read state by the stable key if the backend allows.
- Compare the fingerprint or version to determine whether the earlier request was already applied.
- If the outcome is already complete, return the stored result.
- If no record exists and the error is classified as transient, proceed with retrying.
- If the state remains ambiguous, keep it pending/unknown and perform reconciliation rather than issuing a brand-new request.

Do not treat "not immediately visible on read" as definitive proof that the write failed if the backend has eventual consistency. When the backend exhibits consistency lag, establish appropriate re-read policies, wait times, and reconciliation mechanisms.

## 8. Classifying Errors Before Retrying

Not every exception deserves a retry. Classify failures by root cause and likelihood of self-resolution.

| Error Category | Example | Handling Approach |
|---|---|---|
| Transient error | Backend temporarily unavailable, connection reset, throttling | Can retry with limits |
| Timeout with ambiguous result | Write request may already have been applied | Reconcile via idempotency key before retrying |
| Concurrency conflict | Optimistic locking conflict, compare-and-set failure | Re-read state and recompute operation if business rules permit |
| Validation error | Missing field, malformed email | Do not retry; fix input data |
| Auth/permission error | Wrong credentials, access denied | Do not retry blindly; fix permissions or configuration |
| Mapping/serialization error | Unable to convert data types | Do not retry if input and config are unchanged |
| Configuration error | Wrong keyspace, missing bean, unsupported adapter operation | Fix configuration or code |
| Data not found | ID does not exist | Usually do not retry; retry only if backend is eventually consistent and business rules allow |
| Duplicate key | ID or idempotency key already exists | Read and compare the record; do not blindly retry the same payload |

Spring DAO provides branches such as `TransientDataAccessException` and `NonTransientDataAccessException` to describe error categories. However, a specific adapter may throw its own exceptions or not translate every failure into the same hierarchy. Inspect actual backend exceptions and normalize them at the adapter/service boundary.

Do not retry every `DataAccessException`. That hierarchy encompasses both transient and non-transient failures.

## 9. Retry Policy: Attempt Limits, Backoff, and Jitter

A sound retry policy constrains:

- **Max attempts:** maximum total executions, usually including the initial attempt.
- **Backoff:** progressively increasing delay between attempts.
- **Jitter:** randomness so multiple clients do not retry at the exact same instant.
- **Deadline:** maximum total duration for the entire request.
- **Retry budget:** cap on retry ratio to avoid overloading the backend.
- **Retry-After:** honor wait durations requested by the backend or gateway when present.

Exponential backoff can be expressed as:

\[
delay_n = \min(delay_{max}, delay_{base} \times multiplier^{n-1})
\]

Jitter adds a random component to the wait interval to spread load. Never retry infinitely or use a short fixed delay when the backend is already overloaded.

Example configuration with Spring Retry:

```java
import java.util.Map;

import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

RetryTemplate retryTemplate = new RetryTemplate();

SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy(
        3,
        Map.of(TransientDataAccessException.class, true),
        true
);

ExponentialBackOffPolicy backOffPolicy =
        new ExponentialBackOffPolicy();

backOffPolicy.setInitialInterval(100L);
backOffPolicy.setMultiplier(2.0);
backOffPolicy.setMaxInterval(1000L);

retryTemplate.setRetryPolicy(retryPolicy);
retryTemplate.setBackOffPolicy(backOffPolicy);
```

Then execute the operation:

```java
Customer saved = retryTemplate.execute(context ->
        customerRepository.save(customer)
);
```

Spring Retry is a separate library and is not added automatically simply because a project uses Spring Data KeyValue. Declare the dependency and configure it according to your project version. This example retries only `TransientDataAccessException`; in real systems, verify that adapter exceptions are classified accurately. The configuration above also illustrates basic exponential backoff without adding custom jitter or a deadline.

`RetryTemplate` does not make a non-idempotent operation idempotent. Use this wrapper only for operations that already have deduplication or are verified safe to repeat.

## 10. Do Not Regenerate IDs or Side Effects Inside a Retry Callback

A frequent bug is generating a new ID on every callback invocation:

```java
// Unsafe: each retry may create a different entity.
Customer saved = retryTemplate.execute(context -> {
    String id = UUID.randomUUID().toString();

    Customer customer =
            new Customer(id, request.name(), request.email());

    return customerRepository.save(customer);
});
```

The fix is to generate the ID once before retrying:

```java
String customerId = UUID.randomUUID().toString();

Customer customer =
        new Customer(customerId, request.name(), request.email());

Customer saved = retryTemplate.execute(context ->
        customerRepository.save(customer)
);
```

If clients can resend the request across independent HTTP calls, a random ID generated once during the first call is not enough. Accept a stable idempotency key from the client or store a mapping between request keys and results.

Similarly, do not send emails, publish messages, or invoke payment services inside a retry callback unless deduplication is in place. The callback may execute multiple times.

## 11. Designing Operations by Business Type

### 11.1. Creating Entities

Use an idempotency key or a stable entity ID. If the request has already completed, return the prior result. If the same key arrives with a different payload, return a conflict.

Do not rely on `findById` followed by `insert` as a uniqueness guarantee under concurrent requests. The backend must support atomic key-claiming operations.

### 11.2. Updating Entities

Setting a fixed value is generally easier to make idempotent than incrementing/decrementing:

```java
Customer updated = new Customer(
        existing.getId(),
        request.name(),
        request.email()
);

repository.save(updated);
```

When repeating the same payload and same ID, the desired state does not change. Still, account for auto-updated timestamps, versions, domain events, or audit side effects.

### 11.3. Incrementing Counters or Accumulating

The following operation is not idempotent:

```java
counter.setValue(counter.getValue() + 1);
repository.save(counter);
```

On retry, the counter can increment multiple times. Replace it with setting an absolute value if the client tracks versions, or use an operation ID to deduplicate each increment. The backend must provide atomic increments or compare-and-set if multiple writers update concurrently.

### 11.4. Deleting Entities

Deleting by ID can be idempotent in terms of final state if the goal is "the record no longer exists." However, events, audit logs, or notifications emitted during deletion can still repeat. If business rules require emitting exactly one deletion event, use an event ID or separate processing state for deduplication.

## 12. Optimistic Locking and Read-Modify-Write Operations

A read, compute, and write sequence can lose updates when two requests run concurrently:

1. Request A reads version 4.
2. Request B also reads version 4.
3. A writes the new value.
4. B writes based on stale data and overwrites A's result.

If the backend and mapping infrastructure support a version property/optimistic locking, conflicts can be detected and state re-read before recomputing. This capability depends on the adapter and backend; do not assume every `KeyValueAdapter` supports optimistic locking.

Example entity with version metadata in the Spring Data model:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("inventory")
public class InventoryItem {

    @Id
    private String id;

    @Version
    private Long version;

    private int quantity;
}
```

The `@Version` annotation only takes effect if the store/adapter and mapping infrastructure in use support versioning. If the adapter does not support it, adding a version field does not automatically create compare-and-set or concurrent update protection.

On conflict, retry only after re-reading the fresh state and recomputing the operation per business rules. Never replay an old stale object verbatim, as doing so can overwrite another request's changes.

## 13. Handling Failures After Partial Business Completion

A request may span multiple steps:

1. Write the entity to the KeyValue store.
2. Emit an event.
3. Call an external service.
4. Mark the idempotency record COMPLETED.

If step 3 fails after step 1 succeeds, retrying everything may rewrite the entity and re-emit the event. Define the consistency boundary clearly:

- If all operations fit within a single backend-supported transaction, use a transaction per that contract.
- If no cross-cutting transaction exists, design each step to be repeatable with progress state.
- Use an outbox when data and messages must be written within the same transaction boundary.
- Pass idempotency keys to downstream services if their APIs support them.
- Persist step outcomes so the next retry resumes from the completed state.

Do not mark COMPLETED before mandatory effects are confirmed. Conversely, if a side effect already completed but updating status to COMPLETED failed, subsequent retries need a way to verify or deduplicate at the receiving system.

## 14. The Map Adapter and Idempotency Implementation Limits

`MapKeyValueAdapter` is suitable for learning mapping, repositories, and in-memory key-value operations. However, it does not provide a durable, multi-instance idempotency mechanism.

Limitations to keep in mind:

- Map data is lost when the JVM exits.
- Each application instance maintains its own separate memory space.
- There is no shared unique constraint across multiple processes.
- A `find` followed by `save` sequence is not atomic.
- Using `KeyValueTemplate` alone does not grant durable transactions or distributed locks.
- Idempotency records stored in a Map are also lost on restart, so they cannot protect against retries across restarts.

In production environments, idempotency records and business data must reside in a backend with suitable atomic primitives. When using Redis, a relational database, or a dedicated key-value store, use that backend's integration module and corresponding atomic/transactional features.

## 15. Testing Idempotency and Retry Policies

Do not test only happy-path calls. Simulate duplicate requests, ambiguous timeouts, transient failures, and permanent errors.

Representative cases:

| Test Case | Expected Result |
|---|---|
| Same idempotency key, same payload sent twice | Same business outcome, no duplicate record created |
| Same key, different payload | Clear conflict error |
| Timeout after backend already wrote | Subsequent call recognizes completed result |
| Transient error before write | Retries within bounds and eventually succeeds or fails cleanly |
| Validation error | No retry |
| Two concurrent requests with the same key | Only one request claims the key |
| Retry callback executes multiple times | ID and request fingerprint stay stable |
| Consumer receives duplicate events | Downstream side effect applies once per deduplication policy |
| Retry budget exhausted | Returns observable error with clear fallback handling |

Example testing that the callback does not generate a new ID:

```java
String stableId = "customer-request-1001";

Customer customer =
        new Customer(stableId, "An", "an@example.com");

AtomicInteger attempts = new AtomicInteger();

Customer result = retryTemplate.execute(context -> {
    attempts.incrementAndGet();

    return repository.save(customer);
});
```

In real tests, configure a mock adapter/repository to throw a transient exception on the first attempt and succeed on the next. Assert that all invocations used the exact same `stableId` and payload.

Write concurrency tests against a real backend when the system relies on unique constraints, conditional inserts, or compare-and-set. Simple mocks cannot prove atomic operations work under multi-writer contention.

## 16. Observing and Operating Retries

Retries must be observable as part of the system, not just a hidden loop in code.

Track metrics for:

- Retry counts by operation type and exception category.
- Requests succeeding after retry.
- Requests exhausting their retry budget.
- Total wait time and end-to-end latency.
- Idempotency key conflicts.
- Requests remaining `IN_PROGRESS` past threshold.
- Reconciliations discovering that an operation completed before timeout.

Do not record high-cardinality idempotency keys or sensitive payloads as metric labels. Logs should mask personal data while keeping sufficient correlation IDs for tracing.

When the backend is overloaded, retries can amplify traffic and prolong an outage. Combine circuit breakers, rate limits, queues, or bulkheads where appropriate. Never retry across multiple layers without calculating total amplification; for example, an HTTP client retrying three times, a service retrying three times, and a worker retrying three times can multiply calls far beyond expectations.

## 17. Checklist for Designing Safe Idempotent Operations

1. Determine whether the operation is genuinely idempotent at the business level.
2. Keep entity IDs and idempotency keys stable across retries.
3. Generate IDs outside the retry callback; never create a new ID per attempt.
4. Compute fingerprints from canonicalized payloads.
5. Reject the same idempotency key if the payload differs.
6. Use atomic key claiming / unique constraints when handling concurrent requests.
7. Classify transient vs. permanent exceptions according to the actual backend.
8. For write timeouts, reconcile before resending.
9. Configure max attempts, backoff, jitter, deadline, and retry budget.
10. Do not retry non-idempotent side effects without deduplication.
11. Use optimistic locking/compare-and-set when read-modify-write protection is needed and supported by the backend.
12. Test duplicate requests, concurrency, ambiguous timeouts, and permanent errors.
13. Monitor retries and idempotency record states.
14. Verify whether the Map adapter satisfies lifecycle requirements; never use an in-memory Map as a durable production idempotency store.

Safe retry design starts by recognizing the same logical request across multiple submissions, keeping keyspaces and IDs stable, and retrying only failures that are potentially transient. Spring Data KeyValue provides abstractions for entities, keyspaces, repositories, and adapters; atomicity, durability, and duplicate-processing protection still depend on the backend and application design.
