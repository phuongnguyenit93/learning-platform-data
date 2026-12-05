# Checking Thread Safety of Third-Party Libraries in Spring Batch

## Lesson Objectives

When increasing parallelism in Spring Batch, many development teams carefully inspect `ItemReader`, `ItemProcessor`, and `ItemWriter` while overlooking the libraries they call: JSON/XML parsers, HTTP SDKs, file-processing libraries, mappers, formatters, database clients, cryptography engines, or caches. A Spring component that looks stateless at first glance can still call into **a shared mutable object** inside a dependency. Passing on a single thread is then insufficient to prove the job behaves properly with eight threads or multiple workers.

This lesson belongs to the **Thread Safety** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its scope is how to **verify thread safety of third-party libraries** before scaling large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models. It also addresses data correctness, bottlenecks, retries/restarts, performance, and operational responsibilities.

After completing this lesson, you will be able to:

- Identify which libraries and instances are actually shared across threads or `StepExecution`s.
- Read and verify thread-safety contracts for the exact library version in use, instead of guessing from class names.
- Distinguish thread-safe instances, thread-safe methods, thread confinement, and resources that must not be used concurrently.
- Organize concurrency tests, stress tests, fault injection, and data reconciliation for dependencies with mutable state.
- Choose appropriate mitigations: immutable/stateless APIs, isolated instances, per-partition scoping, synchronization, or bounded pooling.
- Explain why **`@StepScope`** does not automatically create one instance per chunk thread in a multi-threaded step.
- Evaluate the impact of synchronization locks on throughput, connection pools, and Spring Batch restartability.

## 1. At What Level Must Thread Safety Be Verified?

**Thread-safe** means an object or API preserves its documented invariants when used concurrently by multiple threads **in the exact manner permitted by its documentation**. No blanket thread-safety claim applies universally to all classes, all methods, and everything passed into those methods.

Consider the dependency chain:

~~~mermaid
flowchart LR
    A["Worker chunk thread"] --> B["ItemProcessor"]
    B --> C["Spring singleton service"]
    C --> D["Third-party SDK client"]
    D --> E["Mutable parser / cache / session"]
~~~

Even when `ItemProcessor` declares no mutable fields, a service may hold an SDK client as a singleton, and that client may hold an unsafe parser or cursor. When multiple threads call the processor concurrently, what gets shared is not only the processor, but **the entire reachable object graph**.

Ask questions at multiple levels:

| Level | Verification question |
| --- | --- |
| **Class/instance** | Can one instance be invoked concurrently by multiple threads? |
| **Method** | Are read-only methods safe while configuration methods mutate state? |
| **Resource** | Does a connection, session, parser, stream, or buffer belong to a single thread? |
| **Configuration** | Must the entire object be configured before being shared? |
| **Lifecycle** | Can `close`, `reset`, `flush`, token refresh, or reconnect happen while another thread is using it? |
| **Nested dependencies** | Even if the client is safe, are callbacks, interceptors, mappers, or request builders passed into it safe? |
| **End-to-end flow** | Individual calls may be safe, yet does a read–modify–write sequence require atomicity? |

An API safe for concurrent `get()` calls does not guarantee a **`get() → modify → put()`** sequence is atomic. Likewise, a client supporting concurrent requests does not allow multiple threads to share **one mutable request builder**.

### Three Properties Often Confused

- **Thread-safe:** concurrent use preserves invariants per the API contract.
- **Reentrant:** an operation can be re-entered before the previous call finishes, under implementation-specific semantics; reentrancy is not identical to thread safety.
- **Stateless/immutable:** state does not change after initialization or carries no state across calls. This is usually a strong foundation for thread safety, yet end-to-end safety still depends on the resources and callbacks the object uses.

**Rule:** verify at the level of **the actual shared instance**, not merely the type name.

## 2. Where Do Third-Party Libraries Appear in a Batch Pipeline?

In large batch pipelines, third-party dependencies often participate across multiple stages simultaneously:

| Stage | Dependency examples | State to inspect |
| --- | --- | --- |
| **Reader** | JDBC driver, ORM session, S3/HTTP SDK, CSV/XML parser | Cursor, `ResultSet`, file position, pagination state, tokens, buffers |
| **Processor** | JSON mapper, date/time formatting library, crypto engine, rule engine | Mutable builders, formatters, caches, execution contexts, shared models |
| **Writer** | JDBC batch API, HTTP client, search/index SDK, object storage client | Connections/sessions, request builders, batch accumulators, flush behavior |
| **Cross-cutting** | Retry library, circuit breaker, rate limiter, metrics, tracing | Counters, timers, rolling windows, queues, and callbacks |
| **Infrastructure** | Connection pools, serializers, message converters, thread pools | Pool lifecycle, thread reuse, serialization contracts |
| **Framework bridges** | Custom SDK adapters, listeners, interceptors | Mutable fields, partition values, transaction state |

Do not inspect only application-authored packages. For example, a processor calls:

~~~java
return mappingService.convert(input);
~~~

This snippet does not reveal whether `mappingService` uses an immutably configured singleton JSON mapper, allocates a fresh parser per call, or shares a mutable `StringBuilder`. Trace dependency injection and the lifecycle of every object invoked.

## 3. Understand Spring Batch's Concurrency Model Before Auditing

A library may be safe in one model and unsuitable in another.

| Model | Unit of concurrent execution | What can be shared? |
| --- | --- | --- |
| **Sequential step** | One chunk sequence in one `StepExecution` | Singletons are called sequentially, though background SDK threads may still exist |
| **Multi-threaded step** | Multiple chunk threads within **the same `StepExecution`** | Reader, processor, writer, singleton services, and shared resources |
| **Parallel steps** | Different `StepExecution`s running concurrently | Singleton Spring beans and shared databases/clients across steps |
| **Local partitioning** | Multiple worker `StepExecution`s on threads in one JVM | Singleton beans, caches, `DataSource`; `@StepScope` beans isolated per `StepExecution` |
| **Remote partitioning** | Worker `StepExecution`s across multiple JVMs | No heap sharing across JVMs, yet DB, broker, APIs, and metadata are shared |
| **Remote chunking** | Manager sends items/chunks to worker JVMs | Instances inside one worker JVM may still serve multiple messages concurrently |

In a **multi-threaded step**, Spring Batch can use one `StepExecution` across multiple chunk threads. This leads to a crucial distinction:

> **`@StepScope` creates beans per `StepExecution`, not automatically one instance per thread or per chunk within the same `StepExecution`.**

In **partitioning**, each partition typically gets its own `StepExecution`; hence `@StepScope` readers or processors can be isolated across partitions. However, if a worker step also uses internal concurrency, or if the `@StepScope` bean injects a **mutable singleton SDK**, state can still be shared.

In **remote partitioning**, each JVM has its own heap so SDK instances in different JVMs do not share Java objects. Still, two threads inside **the same worker JVM** can share singletons, and databases, target files, or external services remain system-wide shared resources.

## 4. Gathering Evidence of Library Thread Safety

Do not start with a stress test when a library's documentation explicitly marks a class **not thread-safe**. Conversely, passing a test several times does not prove an API is safe when documentation makes no such commitment.

### Recommended Verification Order

1. **Identify the exact deployed version**: library coordinates, driver/SDK versions, Java runtime, and transitive dependency versions.
2. **Locate the official contract** of the class/method in use: Javadoc, reference guides, release notes, and lifecycle constraints.
3. **Inspect initialization**: is a singleton client fully configured before sharing? Are custom callbacks, interceptors, or caches attached?
4. **Check resource layering**: a pool-managing client may be shareable, while connections, sessions, or request builders it returns may not be.
5. **Watch version behavior changes**: upgrading a library can alter pooling, serializers, token refresh, retries, or concurrency behavior.
6. **Run targeted experiments** under production-like scenarios, followed by data reconciliation and failure-mode testing.

For a library lacking clear documentation, record its status as **"thread-safety unverified"** rather than guessing. Consult maintainers, inspect source code of the exact version when project policy allows, or isolate instances to lower risk. In this guide, no extra repository files are needed to demonstrate the methodology.

### Example Evaluation Matrix

| API category | Initial assessment | Conditions to verify |
| --- | --- | --- |
| **`java.time.format.DateTimeFormatter`** | Immutable, suitable for sharing | No mutable application-level state attached |
| **`java.text.SimpleDateFormat`** | Mutable, should not share one instance concurrently | Separate instance, synchronization, or migrate to `java.time` |
| **Jackson `ObjectMapper`** | Typically shareable **after configuration completes** | Do not reconfigure after concurrent use begins; are custom modules/deserializers safe? |
| **JDBC `DataSource` from a connection pool** | Designed to dispense connections to multiple threads | Pool limits, closing/returning connections, thread safety of the specific pool |
| **JDBC `Connection`/`PreparedStatement`/`ResultSet`** | Do not assume concurrent sharing | Driver contract; scope per transaction/reader |
| **HTTP SDK clients** | Varies by SDK and version | Client pool, auth refresh, interceptors, request/response bodies, shutdown |
| **XML/CSV parsers or Workbooks** | Depends on object and implementation | Parser instance, positional state, mutable document/model, callbacks |
| **Stateful crypto/hash objects** | Depends on API; many engines hold state | Can a separate instance per call/thread or dedicated concurrent API be used? |

This is an **investigation guide**, not a blanket certification across all library versions. For instance, Jackson `ObjectMapper` is shareable only under proper configuration and customization conditions; never extrapolate that safety to a custom serializer holding mutable state.

## 5. Classifying Shared State to Choose Verification Strategies

Two components may both "have fields," yet carry very different risks:

**Immutable state.** Built once and never changed, such as read-only configuration constructed from immutable values. If the entire dependency graph is immutable or concurrency-designed, it can be shared.

**Thread-safe mutable state.** The library uses locks, atomics, or concurrent collections; it can be called concurrently per contract, though atomicity boundaries must be understood. A `ConcurrentHashMap` does not turn multi-step business logic into a transaction.

**Thread-confined state.** A resource is bound to one thread, one request, or one `StepExecution`; the instance must never cross to another thread. Thread confinement holds only if lifecycle management strictly enforces that boundary.

**Unsafe mutable state.** Invocations can mutate the same buffer, cursor, parser, or configuration without synchronization. Usage patterns or the library itself must change.

**External shared resources.** Even if the Java client is thread-safe, two workers can write to the same record, file, or rate-limited API. This is **system-level concurrency safety**, beyond client thread safety alone.

Quick decision table:

| State | Safe to share one instance? | Example mitigation |
| --- | --- | --- |
| Immutable + safe dependencies | Usually yes | Immutable singleton configuration |
| API with explicit thread-safe contract | Yes, within documented limits | Shared client + per-call request objects |
| Unsafe mutable | No under concurrent use | Per-call, per-`StepExecution`, lock, or pool |
| Transaction-bound resource | Only within transaction scope | Acquire connection from `DataSource` and close per lifecycle |
| Shared side effects outside JVM | Depends on business rules | Unique keys, transactions, idempotency, rate limits |

## 6. Bug Example: Third-Party Library Using a Mutable Buffer

Suppose a legacy library provides the following encoder:

~~~java
public final class LegacyRowEncoder {
    private final StringBuilder scratch = new StringBuilder();

    public String encode(long id, String name) {
        scratch.setLength(0);
        scratch.append(id).append('|').append(name);
        return scratch.toString();
    }
}
~~~

This is an **illustrative hypothetical library**, not a real Spring Batch API. The class uses **one mutable `StringBuilder`** per instance. If two threads call `encode` concurrently, clear/write/read steps on the buffer can interleave:

~~~mermaid
sequenceDiagram
    participant A as Chunk thread A
    participant C as Shared LegacyRowEncoder
    participant B as Chunk thread B

    A->>C: setLength(0)
    A->>C: append("101")
    B->>C: setLength(0)
    B->>C: append("202")
    A->>C: append("|Alice")
    C-->>A: Output may be corrupted
    B->>C: append("|Bob")
    C-->>B: Output may be corrupted
~~~

In a sequential step, the encoder may work cleanly for years. Upon switching to a multi-threaded step, the singleton encoder begins receiving concurrent calls. The consequence can be silent, intermittent data corruption rather than obvious exceptions.

### Why Watching for Exceptions Alone Is Insufficient

Race conditions can swap or blend content between two results while still producing syntactically valid strings with zero exceptions. In the writer, corrupted data can commit cleanly. Tests must therefore assert **expected output per business key** and reconcile content, not merely check "no exceptions thrown."

## 7. Approach 1: Replace with Immutable/Stateless APIs When Possible

For date/time formatting, replacing a shared `SimpleDateFormat` with `DateTimeFormatter` is a classic example:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

public final class BusinessDateFormatter {
    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern("uuuuMMdd");

    public String format(LocalDate date) {
        return FORMAT.format(date);
    }
}
~~~

`DateTimeFormatter` is designed to be immutable and thread-safe. This allows sharing one instance without locking each call. Still, surrounding logic must remain safe—for instance, never writing results into a shared `StringBuilder` or an unsynchronized mutable cache.

**Preference:** choose libraries offering certified immutable, stateless, or concurrent APIs rather than wrapping an unsafe object in layers of complex locks.

### Configuration Immutability Matters Just as Much

Some mappers/clients can be shared once configuration completes, yet become unsafe if one thread alters modules, serializers, interceptors, or credentials while another thread is processing.

Good conventions:

1. Initialize and fully configure instances before jobs/workers start.
2. Publish instances as Spring beans with explicit lifecycles.
3. Never mutate runtime configuration on the shared object unless documentation guarantees safety.
4. Allocate request-specific objects or per-call readers/writers when required by the API.

## 8. Approach 2: Create Dedicated Instances per Usage Scope

If a library is not thread-safe but cheap to instantiate, create a fresh instance per item, request, or chunk. This eliminates shared mutable instances, though allocation/initialization overhead may impact throughput.

Example processor instantiating the encoder on every call:

~~~java
import org.springframework.batch.item.ItemProcessor;

public record InputRow(long id, String fullName) {}
public record EncodedRow(long id, String encoded) {}

public final class PerCallEncodingProcessor
        implements ItemProcessor<InputRow, EncodedRow> {

    @Override
    public EncodedRow process(InputRow item) {
        LegacyRowEncoder encoder = new LegacyRowEncoder();
        String value = encoder.encode(item.id(), item.fullName());
        return new EncodedRow(item.id(), value);
    }
}
~~~

Every `process` invocation owns an independent instance, eliminating encoder buffer contention. However, if the real encoder opens network connections, loads large models, or initializes expensive crypto contexts, **per-call** instantiation can be very slow. Measure CPU, allocation rate, and GC.

### Dedicated Instance per Partition with `@StepScope`

If each partition's worker `StepExecution` runs single-threaded, creating the dependency inside a **`@StepScope`** bean can strike a good balance:

~~~java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public ItemProcessor<InputRow, EncodedRow> partitionProcessor() {
    LegacyRowEncoder encoder = new LegacyRowEncoder();

    return item -> new EncodedRow(
            item.id(),
            encoder.encode(item.id(), item.fullName()));
}
~~~

In local/remote partitioning, partitions typically have distinct `StepExecution`s, so each partition receives its own `@StepScope` processor and encoder.

**Critical warning:** if a single worker `StepExecution` itself processes multiple chunks concurrently, the encoder inside this `@StepScope` bean **can still be shared by multiple threads**. `@StepScope` is not `@ThreadScope`. Verify the actual execution topology before assuming instance isolation.

### Why `ThreadLocal` Is Not the Default Choice

`ThreadLocal` gives each thread its own instance, yet thread pools routinely **reuse threads** across partitions or jobs. Without lifecycle-bound `clear`/`remove`, previous job state can linger or cause memory retention. `ThreadLocal` also provides no transaction/restart guarantees and complicates closing lifecycle-managed clients. Prefer transparent scoping/lifecycles or library-supported resource pools; use `ThreadLocal` only with clear justification and strict cleanup plans.

## 9. Approach 3: Synchronize Calls to an Unsafe Library

If a dependency cannot be replaced and one instance must be shared, wrap it in a synchronizing adapter:

~~~java
public final class LockedRowEncoder {
    private final LegacyRowEncoder delegate;

    public LockedRowEncoder(LegacyRowEncoder delegate) {
        this.delegate = delegate;
    }

    public synchronized String encode(long id, String name) {
        return delegate.encode(id, name);
    }
}
~~~

The adapter serializes `encode` calls through the same `LockedRowEncoder` instance. In the hypothetical class above, it prevents two threads from concurrently mutating `scratch` through this adapter.

Requirements:

- No other code bypasses the adapter to call `delegate` directly.
- No other delegate method mutates the same state outside the lock.
- `close`/`reconfigure` are also guarded if they alter shared state.
- Do not hold the lock across long network/I/O calls without measuring throughput and blocking impact.

**Trade-off:** if only one thread can use the encoder at a time, increasing to 16 threads will not make encoding 16x faster. A lock can turn the encoder into a **JVM-wide serialization bottleneck**.

### When Is Locking an Acceptable Temporary Choice?

When a legacy library cannot be swapped immediately, the operation is very brief, call frequency is low, and correctness outweighs throughput. Measure lock wait time; if it becomes a bottleneck, switch to isolated instances or a safer API.

## 10. Approach 4: Pool Non-Thread-Safe Objects

Some libraries construct expensive objects while allowing **one instance to be used by one caller at a time**. In that case, a bounded pool can fit well:

~~~text
Worker thread A ─┐
Worker thread B ─┼──> Pool of 4 parser instances
Worker thread C ─┤     ├── parser-1: single borrower only
Worker thread D ─┘     ├── parser-2: single borrower only
                      ├── parser-3: single borrower only
                      └── parser-4: single borrower only
~~~

A proper pool must:

- **Borrow/return** an instance with exclusive ownership.
- Reset state after each use according to library contracts.
- Close or evict broken/invalid instances.
- Bound pool size to control CPU, heap, connections, and licenses.
- Guarantee returning objects inside **`finally`** or equivalent even on exceptions.
- Monitor pool waits, pool exhaustion, and request latency.

**Do not confuse object pooling with connection pooling.** Most JDBC `DataSource`s already pool connections, while `Connection`/`ResultSet` themselves follow transaction/reader lifecycles. Do not build custom object pools around library components if the vendor already provides lifecycle-managed pooling.

Pooling also does not fix logic bugs when responses hold references into buffers of an instance already returned to the pool. Ensure outputs are copied or immutable per contract.

## 11. Writing Intentional Concurrency Tests

Testing a dependency's thread safety requires real parallelism, easily reconcilable inputs, and error reproduction. Below is a JUnit 5 example verifying `LockedRowEncoder` under concurrent `encode` calls from multiple threads.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

public class LockedRowEncoderTest {

    @Test
    void concurrentCallsProduceCorrectResults() throws Exception {
        int threads = 8;
        int itemsPerThread = 300;

        LockedRowEncoder encoder =
                new LockedRowEncoder(new LegacyRowEncoder());
        ExecutorService pool =
                Executors.newFixedThreadPool(threads);

        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int thread = 0; thread < threads; thread++) {
                final int threadNo = thread;

                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();

                    for (int i = 0; i < itemsPerThread; i++) {
                        long id = threadNo * 100_000L + i;
                        String name = "user-" + id;
                        String expected = id + "|" + name;
                        String actual = encoder.encode(id, name);

                        assertEquals(expected, actual,
                                "Corrupted value for id " + id);
                    }
                    return null;
                }));
            }

            assertTrue(ready.await(10, TimeUnit.SECONDS),
                    "Workers did not become ready");
            start.countDown();

            for (Future<?> future : futures) {
                future.get(30, TimeUnit.SECONDS);
            }
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

`LegacyRowEncoder` and `LockedRowEncoder` are the illustrative classes shown earlier. For a real library, swap in the actual dependency and expected business contract outputs. Run the test in a compatible JUnit 5 environment using the same library version as production.

**Purpose of the latches:** eight tasks wait at the `start` gate to maximize the likelihood that initial calls overlap closely. Using an eight-thread pool gives all eight tasks a chance to reach `ready`. This exposes races far better than sequential tests, though it does not guarantee the scheduler triggers every buggy interleaving.

### Additional Dimensions Beyond the Sample Test

| Dimension | How to verify |
| --- | --- |
| **Correctness** | Compare exact output per business key; assert zero drops/duplicates |
| **Shared-instance stress** | Multiple threads invoke **the exact same instance**, not accidentally creating one per task |
| **Lifecycle races** | Exercise `close`/`reset`/`reconfigure` alongside processing if used by the app |
| **Error races** | Interleave invalid inputs, timeouts, and exceptions with valid inputs |
| **Load** | Thread counts, payloads, and durations resembling production |
| **Repeated execution** | Run many iterations to increase odds of catching rare interleavings |
| **Performance** | Measure throughput, p95 latency, lock waits, allocations, and GC |
| **Real worker test** | Run real multi-threaded step/partitioning with DB and transactions |

**Passing tests do not prove complete absence of races.** They only provide evidence for the tested executions. API contracts, design analysis, and fault testing remain essential. Consider dedicated concurrency testing tools like **jcstress** for subtle invariants; do not assume end-to-end load tests substitute for memory-visibility verification.

## 12. Verifying Consistency Before and After Concurrency

Thread safety is more than **throwing no exceptions**. A broken library can return syntactically valid outputs attached to the wrong business key.

For example, a batch normalizing 1 million email addresses could suffer:

- Item A's data written under item B's key.
- Parser returning leftover content from a prior call.
- One row read twice while another is skipped.
- A writer flushing a buffer containing multiple chunks in mixed order.
- The system reporting `COMPLETED` even though valid records are incomplete.

Reconciliation should include:

1. **Valid source item count** accounted for after filters/skips.
2. **Distinct business key count** at the destination.
3. **Checksums/hashes or canonical representations** for reproducible outputs.
4. **Missing/duplicate key sets**, not just total row counts.
5. **Sequential vs. parallel run outputs** on the same snapshot and business rules.
6. **Post-crash/restart outputs** compared against an uninterrupted run.

If output order is not a business requirement, compare results as **sets keyed by business key**, without requiring identical write order. Multi-threaded steps and partitioning can complete chunks/partitions out of order and still be completely right.

### SQL Reconciliation Example

Suppose there is a `batch_result` table with `business_key` and `batch_id` columns:

~~~sql
-- Detect duplicate business keys within the same run
SELECT business_key, COUNT(*) AS occurrences
FROM batch_result
WHERE batch_id = :batchId
GROUP BY business_key
HAVING COUNT(*) > 1;
~~~

This query checks only one class of duplicates; also check missing keys and business output values. A DB unique constraint stops physical duplicate rows, yet cannot stop a writer from accidentally writing **the wrong value under a valid key**.

## 13. Why `@StepScope` Must Be Understood Correctly

This is one of the most common sources of bugs when scaling Spring Batch.

### 13.1. Multi-threaded Step

One `StepExecution` can process multiple chunks concurrently:

~~~mermaid
flowchart TB
    SE["Single StepExecution"]
    SE --> P["Single @StepScope processor"]
    A["Chunk thread A"] --> P
    B["Chunk thread B"] --> P
    C["Chunk thread C"] --> P
    P --> SDK["Single mutable legacy SDK"]
~~~

**Conclusion:** a `@StepScope` processor does not automatically supply three SDK instances to three chunk threads of the same `StepExecution`. If the SDK is not thread-safe, you need per-call instances, a safe adapter, or an architecture that does not share the instance.

### 13.2. Local Partitioning

Partitions have separate `StepExecution`s:

~~~mermaid
flowchart TB
    M["Manager"]
    M --> S1["StepExecution partition-1"]
    M --> S2["StepExecution partition-2"]
    S1 --> P1["Processor @StepScope 1"]
    S2 --> P2["Processor @StepScope 2"]
    P1 --> L1["Legacy SDK instance 1"]
    P2 --> L2["Legacy SDK instance 2"]
~~~

If each processor constructs **its own SDK instance**, SDK state is not shared across the two `StepExecution`s. However, if both processors inject **the same singleton SDK bean**, they still share one instance. Additionally, a worker step might enable internal multi-threading, requiring real-world verification.

**Do not infer scope solely from an annotation on `ItemProcessor`; inspect where the SDK instance is created, injected, and closed.**

## 14. HTTP SDKs: A Shared Client Differs from a Shared Request

In many batch applications, writers call external systems over HTTP. An SDK may encourage **reusing the client** because it manages a connection pool, yet that does not mean every object it produces is thread-safe.

Components to distinguish:

- **HTTP client:** may allow concurrent requests depending on the library and configuration.
- **Request builder:** frequently mutable; instantiate per call if required by the API.
- **Request body stream:** may be single-use; retries require payload regeneration.
- **Response stream:** must be consumed/closed in the proper lifecycle, never passed haphazardly across threads.
- **Authentication provider:** token refresh carries state; verify concurrent refresh behavior.
- **Interceptors/retry policies:** custom callbacks may touch mutable variables or unsafe caches.
- **Rate limiters:** may be thread-safe while still capping account/API-wide throughput.

### Hazard Example with a Shared Builder

~~~java
// Pseudocode: illustrates the anti-pattern, not a specific SDK API.
class UnsafeApiAdapter {
    private final MutableRequestBuilder sharedBuilder =
            new MutableRequestBuilder();

    ApiResponse send(String businessId, String payload) {
        sharedBuilder.setBusinessId(businessId);
        sharedBuilder.setBody(payload);
        return client.execute(sharedBuilder.build());
    }
}
~~~

If thread A sets `businessId` and thread B overwrites `payload` before A calls `build()`, the request can send mismatched data. The standard fix is allocating a **new request builder per call**, while sharing the client **if API docs guarantee safety**.

**Note:** even a thread-safe HTTP client can send the same request twice on retry after a timeout. That is a **business-level idempotency** issue, independent of the SDK's memory safety.

## 15. JDBC and ORM: A Safe Pool Does Not Mean Every Handle Is Safe

With JDBC, people often conflate a **pooled `DataSource`** with a **`Connection`**.

A pooled `DataSource` is designed to hand connections to many threads per its contract; however, **`Connection`**, **`PreparedStatement`**, and **`ResultSet`** carry transaction/cursor state and must not be used concurrently across chunk threads unless the driver explicitly guarantees it.

Anti-pattern example:

~~~java
// DO NOT follow: connection and statement shared across multiple chunks.
class UnsafeJdbcGateway {
    private Connection sharedConnection;
    private PreparedStatement sharedStatement;

    void write(Order row) throws SQLException {
        sharedStatement.setLong(1, row.id());
        sharedStatement.executeUpdate();
    }
}
~~~

Two threads can bind parameters onto the same statement, inadvertently share a transaction, or close the resource while another thread is mid-execution. Furthermore, DB failures may surface only under realistic load.

Better design:

- Use `DataSource`/transaction managers following Spring Batch's lifecycle.
- Let readers/writers or the framework own connections/statements per transaction scope.
- Avoid holding `Connection` in a shared mutable singleton field.
- Verify the actual versions of the JDBC driver and ORM session.
- With `JdbcBatchItemWriter`, review writer behavior and accessed state under a multi-threaded step.
- With JPA/Hibernate, never share one mutable persistence context/session across multiple threads without strict control.

**Performance:** each concurrent worker/chunk may require a connection; total pool limits must fit DB capacity, not just configured thread counts.

## 16. When Thread Safety Is Right Yet Results Are Still Wrong: Atomicity and Ordering

A thread-safe `ConcurrentHashMap` or HTTP client does not guarantee **atomicity of a multi-step business sequence**.

For instance, two workers read balance 1,000, each adds 100, and each writes 1,100. Both individual SDK calls may be thread-safe, yet the right final total is 1,200 if both transactions are valid; this is a **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Database
    participant B as Worker B
    A->>DB: Read total = 1000
    B->>DB: Read total = 1000
    A->>DB: Write 1100
    B->>DB: Write 1100
    Note over A,B: SDK may be thread-safe, business result is still wrong
~~~

Solve this at the transaction or data-model layer: atomic updates, optimistic/pessimistic locking, partition ownership, unique keys, or per-partition outputs merged later. Wrapping the SDK in a `synchronized` block **inside each JVM** does not guarantee serializable updates across a multi-JVM system.

Similarly, if a library provides thread-safe APIs yet business rules require per-customer ordering, chunks finishing out of order can still break correctness. Establish ordering and data-ownership boundaries before parallelizing.

## 17. Retries/Restarts Make Dependency Auditing Harder

A library may behave cleanly on happy paths yet leak corrupted state when a call fails mid-way:

- Parser/encoder leaves buffers unreset.
- HTTP client marks a request sent while the caller retries.
- Writer flushes partial data before throwing an exception.
- Failed connections/sessions are not returned to the pool.
- Token refresh fails, triggering a stampede of concurrent refresh attempts across threads.
- SDK cache retains data from a previous chunk after a worker retry.

In Spring Batch, a failed chunk can roll back and items can be re-read/reprocessed/rewritten per fault tolerance and checkpoints. **The SDK must tolerate whatever reuse pattern the framework performs**, or a clean instance must be created after errors.

### Fault Injection Matrix

| Failure | What to verify |
| --- | --- |
| Parser throws mid-item | Does the next call accidentally read old buffer contents? |
| DB timeout mid-write | Are statements/connections cleaned up properly with no unintended partial writes? |
| HTTP timeout after service received request | Does the retry carry an idempotency key and avoid duplicate side effects? |
| Worker dies mid-chunk | Does the checkpoint resume at the right spot without duplicating writer output? |
| One partition fails while another runs | Does any shared singleton propagate failure into the other partition? |
| Concurrent requests arrive during token refresh | Does auth provider avoid races and request pile-ups? |
| Shutdown while processing | Do `close`/cleanup hooks avoid destroying resources still used by other threads? |

Do not treat a passing concurrency test as proof of safe restartability. **Thread safety**, **transaction correctness**, and **recovery correctness** are tightly related yet remain three separate categories of evidence.

## 18. Observing Issues in Production

Race conditions can be rare and hard to reproduce. When operating parallel batch jobs, capture enough context to correlate bad outputs with threads, partitions, and SDK versions.

| Metric/log group | Purpose |
| --- | --- |
| **`JobExecution` ID / `StepExecution` ID** | Identify the execution and checkpoint state |
| **Partition name / worker instance** | Identify which slice of work produced the data |
| **Thread name** | Detect multiple chunks hitting the same instance |
| **SDK name/version** | Identify contracts and behavior changes |
| **Client identity** (technical identifier, not secrets) | Reveal unintentional sharing of one instance |
| **Per-operation rate/latency** | Expose lock/queue waits and saturation |
| **Retry/rollback/skip counts** | Spot errors appearing after raising concurrency |
| **Heap/GC, pool waits** | Assess cost of per-call/per-partition instances |
| **Business-key reconciliation** | Catch silent data corruption without exceptions |

Example log:

~~~text
jobExecutionId=9401
stepExecutionId=9430
stepName=normalizeOrders:partition-3
workerInstance=batch-worker-02
thread=batch-io-4
sdkComponent=legacy-row-encoder
sdkVersion=2.4
sharingPolicy=per-step-execution
readCount=125000
writeCount=125000
rollbackCount=0
status=COMPLETED
~~~

Values are purely illustrative. Avoid logging payloads containing sensitive data, tokens, passwords, or personal information. In labeled metrics systems, avoid high cardinality from dynamic IDs in labels.

### Common Signs of a Race

- Errors appear only when scaling threads from 1 to 4 or 8.
- Single-item unit tests pass while multi-threaded integration tests fail intermittently.
- Outputs mismatch business keys while batch status still reports `COMPLETED`.
- Errors vanish when adding `synchronized` or lowering concurrency (a clue, **not root-cause proof**).
- Exceptions such as concurrent modification, closed streams, invalid cursors, or parse corruption.
- GC or lock wait time spikes after adding wrappers or improper pooling.

Never "fix" a race by adding random sleeps or raising `retryLimit` indefinitely. Identify which stateful object is accessed outside its thread-safety contract.

## 19. Illustrative Problem: Normalizing 4 Million Transactions

A system processes **4,000,000 transactions** within a 12-minute window. The processor calls an external library to normalize descriptions and categorize transactions. Initially, the sequential job produces accurate data but misses the throughput target.

### Stage 1 — Baseline

Suppose measured throughput is:

| Configuration | Write throughput | Business-key reconciliation | Notes |
| --- | ---: | --- | --- |
| Single sequential step | 3,400 items/s | PASS | Misses 12-minute SLA |
| Four chunk threads, mutable singleton SDK | 8,800 items/s | FAIL | Corrupted normalized outputs |
| Four threads + synchronized adapter | 4,100 items/s | PASS | Lock limits parallelism |
| Four local partitions, dedicated SDK per `StepExecution` | 7,200 items/s | PASS | Effective if DB has headroom |
| Eight local partitions, dedicated SDK per `StepExecution` | 7,800 items/s | PASS | Diminishing returns |

These are **hypothetical numbers** illustrating the evaluation method. With 4 million items and a 720-second SLA, minimum ideal throughput is:

\[
R_{\mathrm{required}}=\frac{4,000,000}{720}
\approx 5,556\ \mathrm{items/s}
\]

The **4 threads + mutable singleton SDK** configuration is fast yet **invalid** because data is corrupted. The **synchronized adapter** preserves correctness yet misses the SLA. **Four local partitions** achieve the required pace at roughly 7,200 items/s with accurate output in testing.

### Stage 2 — Investigating the Root Cause

The team audits dependencies and discovers the singleton encoder holds an object-level **mutable buffer**. Multi-threaded tests on a single instance show one item's output containing fragments from another item. The processor itself has no mutable fields, yet the reachable object graph holds shared state.

### Stage 3 — Fixing the Design

Instead of placing one JVM-wide lock, the team splits inputs by ID range and creates a **dedicated encoder instance inside a `@StepScope` processor** per partition. The reader is also scoped per `StepExecution`. Each partition runs on a single thread, so encoders are never shared across partitions.

The team still audits remaining singleton dependencies and ensures **multi-threaded chunking is not turned on inside the same worker step** unless the `@StepScope` encoder is concurrency-safe.

### Stage 4 — Failure and Realistic Load Testing

- Kill a worker mid-chunk and test restarting.
- Reconcile business key sets, normalized values, and missing/duplicate counts.
- Measure throughput, heap, GC, CPU, pool waits, DB locks, and tail partition completion time.
- Feed malformed inputs that make the encoder throw exceptions; check whether the instance retains corrupted state.
- Increase partition and thread counts incrementally, stopping once DB or CPU nears saturation.

**Conclusion:** the right choice is not the architecture with the highest theoretical throughput, but the one that **meets the SLA, produces accurate data, and recovers cleanly**. Without a thread-safe SDK, adding workers may only make data corruption happen faster.

## 20. Remediation Decision Matrix

| Situation | Preferred solution | Trade-offs to measure |
| --- | --- | --- |
| Immutable/thread-safe replacement API exists | Adopt the new API | Compatibility and exact semantics |
| SDK is mutable but cheap to instantiate | Per-call instance | Allocation, GC, initialization cost |
| SDK is mutable, safe per partition | `@StepScope`/per-`StepExecution` | Instance count, lifecycle; unsafe if worker step is multi-threaded |
| SDK is mutable, short operation, low load | Synchronized adapter | Lock contention, throughput |
| SDK is mutable, expensive init, supports reset | Exclusive object pool | Pool waits, reset overhead, leaks, cleanup bugs |
| SDK client is thread-safe, request is mutable | Shared client + per-call request builder | Pool capacity, payload size, timeouts |
| SDK has transaction-bound session/connection | Per-transaction/per-step resource | Connection pool, close semantics, timeouts |
| External API has non-idempotent side effects | Add idempotency/outbox | Transaction and state design |
| Strict ordering required | Key-based partitioning or keep ordered section sequential | Critical path and business design |
| No safety evidence, cannot verify adequately | Isolate/disable concurrency for that component | Lower parallelism to preserve correctness |

You do not need a distributed model solely to work around a non-thread-safe parser. Conversely, if a workload suits partitioning and partitions have independent inputs, partitioning can be simpler than maintaining complex locks around a shared reader or SDK.

## 21. Common Mistakes

| Claim | Accurate understanding |
| --- | --- |
| "Spring singleton beans are thread-safe by default." | Singleton defines lifecycle/instance count only, not safety under concurrent access. |
| "My processor has no fields, so it is safe." | The processor may call a singleton service or mutable SDK underneath. |
| "`@StepScope` creates an object per thread." | `@StepScope` binds to **`StepExecution`**, not chunk threads. |
| "Multiple JVMs mean thread safety isn't needed." | Each JVM can still run multiple partitions concurrently and share singletons. |
| "If the HTTP client is thread-safe, the request builder is too." | Contracts differ per object; builders/bodies often hold mutable state. |
| "Because the `DataSource` pool is thread-safe, `Connection` can be shared." | Connections/statements/cursors have different lifecycles from pools and should rarely be used concurrently. |
| "Passing 100 test runs means no race exists." | Stress tests increase confidence, never prove absence of races. |
| "Adding `synchronized` costs no performance." | Locks can serialize hot paths and degrade throughput. |
| "`ThreadLocal` always solves state issues." | Thread pools reuse threads; strict lifecycle cleanup is required. |
| "On errors, just enable retry." | Retries can repeat failures or multiply side effects, especially outside transactions. |
| "Matching row counts means the output is right." | Values may still be corrupted, swapped across business keys, or cancel out between duplicates and drops. |
| "If the SDK is safe, business logic is automatically right." | Atomicity, ordering, and idempotency in DB/APIs still require explicit design. |

## 22. Dependency Review Checklist Before Increasing Concurrency

- [ ] Listed all libraries invoked by readers, processors, writers, and listeners.
- [ ] Identified **exact deployed versions** and thread-safety contracts of each API used.
- [ ] Documented where each instance is created, its scope, owner, and close/reset rules.
- [ ] Audited custom callbacks, interceptors, mappers, serializers, and stateful caches.
- [ ] Distinguished thread-safe clients from mutable requests/sessions/connections.
- [ ] Confirmed concurrency model: multi-threaded step, parallel steps, or partitioning.
- [ ] Never assumed `@StepScope` creates one object per chunk thread.
- [ ] Where instances are unsafe, selected appropriate per-call, per-step, lock, or pool isolation.
- [ ] Tested concurrent calls against **the same instance** and reconciled expected outputs by business key.
- [ ] Executed repeated stress tests at representative concurrency and payload sizes.
- [ ] Tested exceptions, timeouts, shutdown/close, and retries while other threads are running.
- [ ] Verified checkpoints, restarts, side effects, and idempotency.
- [ ] Measured speed before/after safety fixes alongside CPU, heap/GC, and lock/pool waits.
- [ ] Calculated aggregate connection/API limits across all worker JVMs.
- [ ] Added logs/metrics linking `StepExecution`, partition, thread, and SDK version.
- [ ] Raised concurrency only after **both correctness and throughput/SLA improvements** were proven.

## 23. Self-Check Questions

**1. An `ItemProcessor` has no mutable fields but calls a singleton JSON mapper. Can we conclude the processor is thread-safe?**

Not yet. You must check the mapper's contract along with every module, deserializer, and callback it uses, how it is configured, and whether configuration mutates at runtime. Only if the mapper supports sharing after configuration completes and related dependencies are safe is concurrent use justified.

**2. Why is `@StepScope` insufficient to fix a mutable SDK bug in a multi-threaded step?**

Because chunk threads of the same `StepExecution` can all access the single `@StepScope` bean. The underlying SDK remains a single shared instance called concurrently unless another isolation strategy is applied.

**3. With local partitioning, when can a per-`StepExecution` SDK instance be safe?**

When each partition has its own `StepExecution` and instance, no SDK instance is shared across partitions, each instance is not invoked concurrently by multiple threads, and its external dependencies also obey thread-safety contracts.

**4. A test runs 1,000 times without throwing an exception. Does that prove the SDK is thread-safe?**

No. Race bugs depend on thread scheduling and can silently corrupt values without throwing. You need API contracts, expected-output tests, concurrency/lifecycle/fault injection tests, and data verification.

**5. Why can `synchronized` improve correctness yet hurt throughput?**

It prevents multiple threads from entering the guarded region concurrently, creating a serialized section. If the SDK sits on the hot path, the lock caps throughput across the entire JVM.

**6. Does using a thread-safe pooled `DataSource` mean we can store a `PreparedStatement` in a singleton field and share it?**

No. `DataSource` and `Connection`/`PreparedStatement` have distinct contracts and lifecycles. Statements are normally tied to a connection/transaction and must be used strictly within framework/driver-permitted boundaries.

**7. If a writer calls an external API successfully and then the chunk retries, what risk remains even with a thread-safe HTTP client?**

The API may receive the same operation twice. An idempotency key or duplicate-prevention mechanism is required because client thread safety does not establish cross-system transactions.

**8. After switching to partitioning, outputs are accurate yet throughput drops. What should you investigate?**

Measure `StepExecution` creation overhead, partition/worker counts, CPU/GC from instantiating multiple SDK objects, connection pools, DB locks, API load, and partition duration distribution. Correctness is mandatory, yet the parallel model must also align with system resources.

---

**Takeaway:** Auditing third-party thread safety means verifying **the concurrent usage contract of each instance and its entire dependency graph** within Spring Batch's **actual concurrency model**. Never assume singletons, `@StepScope`, pooled clients, or happy-path tests automatically guarantee safety. Combine version-matched documentation, state isolation, concurrent tests checking expected outputs, fault injection, and post-restart reconciliation; scale threads/workers only when **both correctness and throughput gains** are demonstrated.
