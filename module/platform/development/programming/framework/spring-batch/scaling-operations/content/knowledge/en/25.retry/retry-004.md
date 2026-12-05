# Per-Item Retry Limits in Spring Batch

When Spring Batch processes millions of items, some items may encounter transient errors: an API returns `503`, the database hits a deadlock, a connection resets, or a writer collides with a contended lock. **Per-item retry limits** allow an item to be reprocessed a finite number of times instead of failing the entire job on the first error. However, configuring `retryLimit(3)` is easily misunderstood: it is **neither a three-retry budget for the entire job** nor a guarantee that each non-transactional side effect will only be invoked three times across all restarts.

This lesson belongs to the **Retry** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. We focus on the meaning of per-item retry limits in a Spring Batch 5.x *fault-tolerant chunk step*, how items are identified across rollbacks, interactions with `skipLimit`, transactions, processors/writers, backoff, and what changes under parallel or remote execution. The goal is preserving **correctness, thread safety, retry/restart capability**, and meeting batch windows as data volume scales.

## 1. What Does "Per Item" Mean?

Suppose a step reads four items `A, B, C, D` and the processor calls a scoring service. A and C succeed immediately; B hits two transient errors then succeeds; D fails continuously.

| Item | Attempt 1 | Attempt 2 | Attempt 3 | Outcome with `retryLimit(3)` |
| --- | --- | --- | --- | --- |
| A | Success | — | — | Processed successfully |
| B | Transient error | Transient error | Success | Processed successfully |
| C | Success | — | — | Processed successfully |
| D | Transient error | Transient error | Transient error | **Exhausted**: handled per fail/skip policy |

With per-item retry in a fault-tolerant step, B uses **B**'s retry budget; A and C do not lose attempts because B failed. This differs from a "maximum three errors across the entire step" counter.

In Spring Batch 5.x, `retryLimit(3)` sets a cap of **at most three attempts, including the initial attempt** under the framework's standard retry policy. It typically equates to **at most two retries after the first failure**, not "three retries plus the initial attempt."

**Scope of this statement:** per-item semantics are especially intuitive for errors in `ItemProcessor`. For errors inside `ItemWriter` writing **the entire chunk**, rollbacks and isolating the failing item can cause multiple items to be invoked again; you must never assume writer/SQL/HTTP call counts equal `retryLimit` per item in every situation. Verify on the actual step.

## 2. How Does Retry Limit Differ from Retry Count and Skip Limit?

These terms are easily confused:

| Concept | Scope | Meaning |
| --- | --- | --- |
| `retryLimit(3)` | Retry policy applied to operations/items classified as retryable | Maximum attempts allowed in a retry cycle per framework semantics |
| Retry attempt count | A single retry context/unit | Number of tries executed so far for the current failure |
| `skipLimit(10)` | Number of skips permitted in a `StepExecution` per configuration | Step-level skip budget, **not** 10 skips per item |
| `retry(ExceptionType.class)` | Error classification | Specifies exceptions eligible for retry |
| `skip(ExceptionType.class)` | Error classification | Allows skipping an item when policy conditions are met |
| `noRetry(ExceptionType.class)` | Error classification | Excludes an exception from the retry policy |
| Job restart | Lifecycle of `JobInstance`, `StepExecution`s, and checkpoints | Recovers unfinished work, not simply a new attempt in the same retry context |
| Broker redelivery | Middleware | A message may be redelivered independently of Spring Batch's retry counter |

Example:

```java
.faultTolerant()
.retry(TemporaryServiceException.class)
.retryLimit(3)
.skip(InvalidInputException.class)
.skipLimit(10)
```

This snippet means: operations hitting `TemporaryServiceException` can be tried up to three attempts; items hitting `InvalidInputException` can be skipped up to a step budget of 10 skips. **Do not infer** "each item can be skipped 10 times" or "the whole job only calls the API three times."

If item D fails with a retryable error through all three attempts and is **not** classified as skippable, the step normally fails. If D belongs to a type configured as both retryable and skippable, once retries are exhausted Spring Batch can skip the item per configuration; business policy must permit this.

## 3. Item Processing Flow in a Chunk-Oriented Step

A typical chunk step has three roles:

1. `ItemReader<I>` reads items.
2. `ItemProcessor<I, O>` optionally transforms, filters, or calls services.
3. `ItemWriter<O>` writes the list of processed items.

A fault-tolerant step adds error classification, retry, skip, and rollback mechanisms. When retrying an item, Spring Batch must coordinate with **transactions and checkpoints**, not simply invoke `process()` a second time arbitrarily.

```mermaid
flowchart TD
    A["Read item"] --> P["Process item"]
    P --> OK{"Succeeded?"}
    OK -->|"Yes"| W["Add result to chunk for writing"]
    OK -->|"No"| R{"Retryable exception?"}
    R -->|"No"| S{"Skippable?"}
    R -->|"Yes"| L{"Attempts remaining?"}
    L -->|"Yes"| B["Backoff per policy"]
    B --> P
    L -->|"No"| S
    S -->|"Yes"| SKIP["Skip item, increment appropriate counter"]
    S -->|"No"| FAIL["Step FAILED"]
    W --> COMMIT["Writer and commit per chunk transaction"]
```

The diagram shows the **logical decision flow**, not an exact trace of every internal callback and transaction. In Spring Batch, errors can trigger transaction rollbacks, retry state is stored/looked up, and the framework must restore the right item after rollback. Therefore:

- Do not rely on assuming `read()` or `process()` is always called the exact number of times shown in the diagram.
- Do not perform non-transactional side effects without idempotency.
- Do not mark an item as finished simply because the processor returned a result once if the chunk ultimately still rolls back.

## 4. Spring Batch 5.x Java Config: Retry Up to Three Attempts per Item

Example of an order-enrichment step where the processor calls `CustomerProfileGateway`. The gateway must only throw `TemporaryProfileException` for recoverable errors; permanently invalid data must use a different exception.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PerItemRetryConfiguration {

    @Bean
    public ExponentialBackOffPolicy profileRetryBackOff() {
        ExponentialBackOffPolicy policy =
                new ExponentialBackOffPolicy();
        policy.setInitialInterval(200L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(1_500L);
        return policy;
    }

    @Bean
    public Step enrichOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<OrderInput> reader,
            ItemProcessor<OrderInput, EnrichedOrder> processor,
            ItemWriter<EnrichedOrder> writer,
            ExponentialBackOffPolicy profileRetryBackOff) {

        return new StepBuilder("enrichOrdersStep", jobRepository)
                .<OrderInput, EnrichedOrder>chunk(
                        100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(TemporaryProfileException.class)
                .retryLimit(3)
                .backOffPolicy(profileRetryBackOff)
                .build();
    }
}
```

**Explanation:**

- `chunk(100, transactionManager)` sets the commit interval; it does **not** mean each item gets 100 attempts.
- `faultTolerant()` enables the retry/skip features of a fault-tolerant chunk step.
- `retry(TemporaryProfileException.class)` selects only the **exception type** eligible for retry.
- `retryLimit(3)` defines at most three attempts, including the initial attempt, under the retry policy for failing operations.
- `backOffPolicy(...)` adds wait time between retry attempts; it does not change the attempt count.
- No `skip(...)` is configured here, so when an item still fails after exhausting retries, the step is expected to fail under the default policy.

This example targets Spring Batch 5.x; `OrderInput`, `EnrichedOrder`, reader, writer, exceptions, and gateway must be defined in the application. Builders and optimization configurations may vary across versions; match the deployed dependencies.

### First Three Scenarios to Test

- An item returns immediately: total attempts = 1.
- An item throws `TemporaryProfileException` twice then succeeds: total attempts = 3.
- An item throws `TemporaryProfileException` continuously: must not retry forever; once policy exhausts, the step fails or enters the defined skip policy.

If the HTTP client or gateway **has internal retries**, requests sent to the service can exceed the attempts counted by Spring Batch; verify the entire stack.

## 5. Translating Remote Errors into the Right Exception Types

Retry limits have no effect if every error becomes `IllegalStateException` or is wrapped in a type outside the retryable list.

Illustrative business processor example:

```java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;

record OrderInput(long orderId, long version, BigDecimal amount) {}

record EnrichedOrder(
        long orderId,
        long version,
        BigDecimal amount,
        String customerTier) {}

record CustomerTier(String name) {}

interface CustomerProfileGateway {
    CustomerTier findTier(long orderId, long version);
}

class TemporaryProfileException extends RuntimeException {
    TemporaryProfileException(String message, Throwable cause) {
        super(message, cause);
    }
}

class InvalidOrderException extends RuntimeException {
    InvalidOrderException(String message) {
        super(message);
    }
}

public final class OrderEnrichmentProcessor
        implements ItemProcessor<OrderInput, EnrichedOrder> {

    private final CustomerProfileGateway gateway;

    public OrderEnrichmentProcessor(CustomerProfileGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public EnrichedOrder process(OrderInput item) {
        if (item.amount() == null
                || item.amount().signum() <= 0) {
            throw new InvalidOrderException(
                    "Invalid amount for order " + item.orderId());
        }

        // Gateway must distinguish timeout/503 from 400/schema errors.
        CustomerTier tier =
                gateway.findTier(item.orderId(), item.version());

        return new EnrichedOrder(
                item.orderId(),
                item.version(),
                item.amount(),
                tier.name());
    }
}
```

The design should have two layers:

1. **HTTP/DB client adapter** translates specific failures into `TemporaryProfileException` or a permanent business exception, preserving the root cause.
2. **`ItemProcessor`** focuses on data-processing logic and lets retryable exceptions propagate up to the fault-tolerant step.

Never write `catch (Exception ex) { return null; }` just so "the job won't fail": in Spring Batch, returning `null` from a processor means **filtering out the item**, silently dropping it from the output without counting it as a retryable error. This is a severe bug when complete data processing is mandatory.

## 6. Propagating the Right Exception Type Across Layers

An HTTP request can fail in many ways. Not all errors deserve retries.

| Gateway Error | Recommended Classification | Action |
| --- | --- | --- |
| `503`, `502`, `504` from temporary service failure | Transient | Retry with backoff |
| Connection reset, connect timeout | Transient, though outcome may be unclear | Retry **if** operation is safe/idempotent |
| `429` and `Retry-After` | Conditionally transient | Respect quota, deadlines, and retry schedule |
| `400`/`422` invalid data | Permanent | Fail or skip per business policy |
| `401`/`403` from permission misconfiguration | Usually permanent | Investigate credentials/permissions, do not retry endlessly |
| Incompatible JSON schema | Permanent or deployment bug | Stop to fix contract |
| Java logic bug, NPE | Code bug | Fail; do not cover with `retry(Exception.class)` |
| Confirmed DB deadlock | Transient concurrency | Retry after transaction rollback |
| DB unique violation from bad business key | Usually permanent | Inspect idempotency/data integrity |

Catching `Exception.class` or `RuntimeException.class` too broadly can cause code bugs, schema mismatches, and bad data to be retried pointlessly three times for **every item**. On workloads of millions of items, the damage is huge.

If the root exception is wrapped, check whether the builder/retry policy classifies by **top-level exception** or traverses the cause chain depending on configuration. A clean option is normalizing exceptions right at the adapter, then writing tests verifying the exact exception the step receives.

## 7. Why Must Items Be Consistently Identified Across Rollbacks?

Per-item retry needs to know *"this second attempt belongs to item B from before."* In fault-tolerant chunk processing, the framework may need to track an item's retry context across multiple attempts and **possibly across transaction rollbacks**.

Risk arises when a reader returns a new object instance for the same record and the item lacks stable identification:

- One read constructs `OrderInput(id=42)` at object reference X.
- A rollback causes the framework to re-read that record as object reference Y.
- If item matching relies on object identity/reference or a mutable field that changes between reads, the retry context may fail to match as expected.
- The retry counter risks not being applied to the exact business unit you intended.

Therefore:

- Prefer immutable input objects with a clear business key.
- Ensure reader sort keys/checkpoints are deterministic.
- If needed, use a `KeyGenerator` compatible with your Spring Batch version to specify a **stable retry key for the item**, rather than relying on object identity.
- Never use a shared constant key like `"default"` for all items: retry contexts will collide, causing one item to affect another.
- If the same business key has multiple **distinct versions to process**, the key must include the version or exact operation identifier.

### Illustrative KeyGenerator

```java
// Placed in the fault-tolerant step configuration chain,
// using the same OrderInput type from the reader.
.faultTolerant()
.retry(TemporaryProfileException.class)
.retryLimit(3)
.keyGenerator(item -> {
    OrderInput order = (OrderInput) item;
    return order.orderId() + ":" + order.version();
})
```

This is a **configuration snippet** chained onto `StepBuilder`, not a standalone Java program. `keyGenerator(...)` specifies the item identification key in retry state when appropriate. Verify the uniqueness of the `orderId/version` pair within the `StepExecution` scope and how the reader/processor behaves on rollback.

**Not every step needs a custom `KeyGenerator`:** an immutable record with proper `equals/hashCode` and a deterministically recovering reader may not need customization. Only add a custom key when genuinely warranted, and avoid crafting keys prone to collisions.

## 8. Does Per-Item Retry Always Preserve Attempt Counts Across Restarts?

**Do not assume so.** Within a running execution, the retry policy can maintain context for a failing item and enforce the limit. However, a job restarted after a JVM crash, worker replacement, or in a new `StepExecution` **does not automatically have a globally persisted per-item retry counter across all runs**.

Distinctions:

| Context | What the Retry Limit Controls | What Must Not Be Inferred |
| --- | --- | --- |
| Same active fault-tolerant step | Item/chunk attempts per current retry state | All API side effects are "exactly once" |
| Transaction rollback then continuation | Framework can re-link retry context by key/item | Guarantee that reader never returns a fresh object |
| Step `FAILED` then job restart | New execution resumes from `JobRepository`/`ExecutionContext` | Prior attempts are permanently deducted from every item budget |
| Remote worker replaced | Depends on state saved in worker/broker and protocol | Prior worker's in-memory retry state survives |
| Business reprocess / new `JobInstance` | New processing run per business workflow | Shares old retry budget without a dedicated ledger |

If the business requirement is *"each business operation may be attempted at most 5 times across all restarts within 30 days,"* you need a **durable ledger table** or retry coordination by operation ID, rather than relying solely on step `retryLimit`.

Example schema:

```sql
CREATE TABLE operation_retry_budget (
    operation_id VARCHAR(120) PRIMARY KEY,
    attempts_used INTEGER NOT NULL,
    last_error_code VARCHAR(60),
    updated_at TIMESTAMP NOT NULL
);
```

The ledger must be updated **atomically** with proper reservation/commit rules when multiple workers handle operations concurrently. A counter table without locking/transactions can race; if updating attempts shares a transaction that rolls back with the chunk, the counter rolls back too and **no longer reflects attempted tries**. Therefore, designing a global retry budget is a dedicated business/orchestration problem.

## 9. When Errors Occur in ItemWriter, "Per Item" Must Be Understood Carefully

A Spring Batch 5.x writer receives a `Chunk<? extends T>`, usually containing many items. Suppose a chunk has A, B, C; the writer executes three SQL statements and hits a deadlock on C.

What can happen:

1. The entire chunk transaction rolls back; uncommitted writes for A and B are discarded.
2. The framework may retry the write/chunk operation under fault-tolerant retry.
3. If skip is configured, isolating the offending item may require re-executing with smaller subsets of items.
4. SQL call counts for A or B can increase, **even though A/B were not the failing items**.

Consequently, saying *"retryLimit(3) guarantees SQL for each item runs at most three times"* is **incorrect** in general.

### Illustration

```text
Chunk: [A, B, C]
Attempt write 1:
  SQL(A) -> OK, SQL(B) -> OK, SQL(C) -> deadlock
  => entire transaction rolls back

Attempt write 2:
  SQL(A) -> OK, SQL(B) -> OK, SQL(C) -> OK
  => chunk commits
```

A and B were sent to SQL twice, though only the final commit becomes the durable transaction outcome (assuming a single DB transaction). This is **unsafe** if the writer simultaneously sends emails, calls payment APIs, or writes to another non-transactional DB.

**Rule:** Writers must be idempotent under replay, and you must know which side effects a transaction actually covers. If a batch writer does not support full rollback, never use retry to mask non-atomicity.

## 10. Handling Transactions Properly During Retries

For errors like database deadlocks, retries must occur **after the failed transaction rolls back**, not by re-running the same SQL inside a transaction already aborted by the database.

```mermaid
sequenceDiagram
    autonumber
    participant B as Spring Batch Chunk Step
    participant T as Transaction Manager
    participant W as ItemWriter
    participant D as Database
    B->>T: Begin transaction
    B->>W: write(chunk)
    W->>D: UPDATE/INSERT
    D-->>W: Deadlock / transient lock error
    W-->>B: Throw exception
    B->>T: Rollback transaction
    B->>B: Check retry policy and attempt count
    opt Retryable, within limit
        B->>B: Backoff
        B->>T: Execute next try in valid transaction
        B->>W: Retry per chunk semantics
        W->>D: UPDATE/INSERT
        D-->>W: Success
        B->>T: Commit
    end
```

The diagram is a **conceptual view of rollback/retry boundaries**, not an exact representation of every internal callback or every stateless/stateful retry case. Test against your actual database and transaction manager.

### Rollback Does Not Undo Side Effects Outside the DB

For example, a processor calls an HTTP API to create an invoice, then the writer writes to the DB. If the writer deadlocks, the DB transaction rolls back, yet the invoice at the API may already have been created. When Spring Batch retries the item/chunk, the API may receive the request again.

Choose one or more solutions:

- Keep processors limited to computation/reads, minimizing side effects.
- Use stable operation IDs and idempotency keys at the target API.
- Write an **outbox** in the same transaction as DB changes and publish post-commit.
- Maintain a ledger and reconciliation/compensating actions when side effects cannot be transactional.
- Test crashes occurring after the side effect but before Spring Batch commits its checkpoint.

Never treat `retryLimit` as a substitute for transactions or idempotency.

## 11. Retry Limit and Skip Limit for Permanently Failing Items

A step may allow retrying transient errors, then skip an item per business policy if the error does not recover. However, this is a **business decision**, not merely a configuration detail.

Example where data needs enrichment, yet missing info is tolerated for up to 10 records:

```java
.faultTolerant()
.retry(TemporaryProfileException.class)
.retryLimit(3)
.skip(TemporaryProfileException.class)
.skipLimit(10)
```

In this configuration, Spring Batch can retry the transient exception and then allow skipping once exhausted, provided the step's skip threshold is not exceeded. That is inappropriate for workflows requiring complete processing of all financial or payroll transactions.

Caution:

1. **Skipping does not fix data:** skipped items may need a quarantine table, auditing, and a separate compensating job.
2. **Skip limit is step-scoped:** if 11 items are skipped in one `StepExecution` with `skipLimit(10)`, the step exceeds its budget; it does not mean each item gets 10 skips.
3. **Never use broad `skip(Exception.class)`:** it can turn infrastructure outages into silent data loss.
4. **Remote timeouts have indeterminate outcomes:** before skipping, determine whether any external side effect already occurred.
5. **Writer skips are more complex than processor skips:** the framework may need to isolate the failing item inside a chunk via multiple rollbacks/retries.

If the business requirement is **zero dropped items**, let the step fail after exhausting retries and use restart/recovery; never skip just to hit a "job completed" KPI.

## 12. Separating Retryable from Non-Retryable Errors in the Same Step

A step can encounter data errors and infrastructure errors at the same time. Maintain clear rules:

| Error | Retry? | Skip? | Suggested Action |
| --- | --- | --- | --- |
| Brief `503` service outage | Yes | Only if business rules permit | Retry with backoff, then fail/recover |
| DB deadlock | Yes, after rollback | Usually no for mandatory writes | Bounded transaction retry |
| `429` rate limit | Yes, per quota/`Retry-After` | Usually no if processing is mandatory | Rate limit, backoff, or controlled stop |
| Malformed JSON schema | No | Possibly if faulty item is non-critical | Quarantine + audit |
| Null required field | No | Per policy | Validation fail/skip |
| Bad credentials/permissions | Do not retry continuously | No | Fail to investigate configuration |
| Code `NullPointerException` | No | No | Fix code; do not mask bugs |

In Spring Batch, policies can be tuned with `retry(...)`, `noRetry(...)`, and `skip(...)`, or a custom `RetryPolicy`. However, a retry attempt only takes effect if the exception **actually reaches the step** with the classified type/cause.

## 13. Per-Item Backoff: Do Not Let All Workers Retry Together

Capping attempts without backoff can make matters worse:

- 100 items concurrently call an API returning 503.
- All 100 immediately retry a second time.
- The overloaded service gets hit by 100 more requests in rapid succession.
- The third round also fires simultaneously, creating a **retry storm**.

`ExponentialBackOffPolicy` spaces out retries. With initial interval 200 ms, multiplier 2, max 1,500 ms, the waits before the two retries of `retryLimit(3)` would be 200 ms and 400 ms in a simple case.

**Jitter** varies delays across workers, reducing synchronized retries. For multi-threaded steps or remote workers, inspect randomization policies supported by your Spring Retry version or use a tested custom backoff policy. `Retry-After` headers from HTTP services are not read automatically by standard `ExponentialBackOffPolicy`.

### Time Budget

If each attempt waits at most `t_call` and delays between attempts are `d_i`, the duration of a failing item is roughly:

\[
T_{\mathrm{max,item}}\approx
A\,t_{\mathrm{call}}+\sum_{i=1}^{A-1}d_i
\]

With `A=3`, 2-second timeout/attempt, and 200 + 400 ms backoff:

\[
T_{\mathrm{max,item}}\approx 3\times2+0.2+0.4
=6.6\text{ seconds}
\]

This is an **estimate**: connect/read timeouts are not necessarily total request deadlines; queuing, DNS, rollbacks, jitter, connection pools, and networking can lengthen real duration.

If a chunk holds 100 items and many exhaust retries, cumulative time can slow the entire step. Set timeouts, circuit breakers/rate limits, and total duration caps aligned with the batch window; do not choose `retryLimit` just because "three seems small."

## 14. Retry Budget on Large Workloads: Estimation Formula

Assume an item fails independently on each attempt with probability `p` (a simplifying assumption), with at most `A` attempts:

\[
E[\mathrm{attempts}]
=\sum_{k=0}^{A-1}p^k
=\frac{1-p^A}{1-p}
\quad (p\neq1)
\]

If `p=0.1` and `A=3`:

\[
E[\mathrm{attempts}]=1+0.1+0.01=1.11
\]

With 1,000,000 items, expected total remote attempts are roughly **1,110,000**, an extra 110,000 requests compared to calling once per item. This model excludes correlated failures and other retry layers.

During a system-wide outage, attempts are **correlated** and `p` can approach 1. Every item can consume nearly three tries and still fail; never use the 1.11 expectation for outage capacity planning.

### SLA Example

A job processing 2,400,000 items in 20 minutes requires:

\[
R_{\mathrm{business}}=
\frac{2{,}400{,}000}{20\times60}
=2{,}000\text{ items/second}
\]

At 1.11 average attempts/item, the API must sustain roughly:

\[
R_{\mathrm{remote}}=2{,}000\times1.11
=2{,}220\text{ requests/second}
\]

If the API quota is 1,800 requests/second, scaling from 8 to 16 workers will **not help**: the bottleneck is the quota, requiring fewer calls/item, caching, a batch endpoint, or a different SLA/quota agreement.

### Retry Limit Is Not a Requests-Per-Second Rate Limit

Even if each item only tries three times, dozens of workers processing thousands of items concurrently can still emit huge request bursts. You need a rate limiter or concurrency/bulkhead limit aggregated across **all worker JVMs** when downstream quotas apply cluster-wide.

## 15. What Changes with Multi-Threaded Steps, Parallel Steps, and Partitioning?

| Architecture | Concurrent Unit | What `retryLimit` Does Not Solve Automatically |
| --- | --- | --- |
| Single-threaded chunk step | Sequential items/chunks | External side effects, prolonged outages |
| Multi-threaded step | Multiple chunks processed concurrently | Reader/writer thread safety, business key collisions, retry storms |
| Parallel steps | Independent flows/steps | Two flows overwriting data, unclear dependency ordering |
| Local partitioning | Multiple `StepExecution`s in one JVM | Aggregate requests/second and shared DB contention |
| Remote partitioning | Partition `StepExecution`s across multiple JVMs | No cluster-wide retry budget, per-partition recovery |
| Remote chunking | Workers processing `ChunkRequest`s | Broker redelivery, lost `ChunkResponse`, worker idempotency |

Having 12 partitions, each processing items with `retryLimit(3)`, does not mean the whole job only has three attempts total. Each partition has its own lifecycle and items; system-wide remote attempts can be massive.

**Thread safety:** Retries can cause the processor to run again on the same item. If a processor uses an unsafe singleton counter variable, per-item results can break or metrics can undercount. With partitioning, `@StepScope` provides a reader per `StepExecution`, yet if a partition also processes chunks across multiple threads, evaluate thread safety inside that partition as well.

**Target data:** Even when input partitions are disjoint, all workers can still update a single summary table/hot account. Retry limits do not eliminate deadlocks; use lock ordering, smaller chunks, or partition by the contending business key.

## 16. Remote Chunking: Broker Redelivery Is Not Controlled by Per-Item retryLimit

In standard remote chunking, the manager reads items and sends a `ChunkRequest` to workers for processing. Workers may call APIs/DBs in the processor or writer. This is a **system with at least two failure boundaries**:

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Target DB/API
    M->>Q: ChunkRequest [A, B, C]
    Q-->>W: Receive request
    W->>D: Process A, B, C; commit
    D-->>W: Success
    Note over W,Q: Worker crashes or reply is lost
    Q-->>W: Redeliver request per config
    W->>D: Reprocess A, B, C
    W-->>M: ChunkResponse
```

If a worker finishes A and then the reply is lost, a redelivery can re-execute A **even though the previous run did not exhaust `retryLimit`**. A manager step's `retryLimit` does not automatically bound broker/worker retries and **does not protect side effects**.

Therefore:

- Workers must handle chunks idempotently, or operations within chunks must carry stable business keys.
- Broker retries have their **own** delivery attempts, DLQs, timeouts, and backoff.
- The manager must match `ChunkResponse` by proper correlation to complete the step.
- Distinguish worker processor failures from transport failures on missing replies.
- Never replay an unacknowledged chunk simply because "COMPLETED wasn't seen" without reconciling target data.

Remote chunking workers are built via Spring Batch Integration; **do not assume** a worker consumer inherently possesses all `faultTolerant().retryLimit(...)` semantics of a local chunk step unless worker processing and separate retry mechanisms have been explicitly configured and verified. Never copy a local step builder option into a worker integration flow assuming it works automatically.

## 17. Designing an Idempotent Writer for Retry/Restart

If output goes to a DB, use a unique business key and UPSERT/insert-on-conflict. For example, an enriched order record identified by `(order_id, source_version)`:

```sql
CREATE TABLE enriched_order (
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    customer_tier VARCHAR(40) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (order_id, source_version)
);
```

Illustrative PostgreSQL writer inside the chunk step transaction:

```java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
public ItemWriter<EnrichedOrder> enrichedOrderWriter(
        JdbcTemplate jdbc) {

    return chunk -> {
        for (EnrichedOrder item : chunk) {
            jdbc.update(
                """
                INSERT INTO enriched_order
                    (order_id, source_version, customer_tier, amount)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (order_id, source_version)
                DO UPDATE SET
                    customer_tier = EXCLUDED.customer_tier,
                    amount = EXCLUDED.amount
                """,
                item.orderId(),
                item.version(),
                item.customerTier(),
                item.amount());
        }
    };
}
```

Assuming `JdbcTemplate` uses the chunk step's `DataSource`/transaction manager. This UPSERT guarantees there are never **two rows with the same key**, though it does not prove correctness if input records with the same key carry conflicting values: you must define version semantics, detect payload mismatches, and prevent stale versions from overwriting newer results.

If the writer "credits balance," "deducts inventory," or "sends emails," UPSERTing a result table is insufficient. You need a unique operation ledger, atomic transactions, or appropriate API/outbox idempotency. If a side effect committed and the checkpoint/response was lost, input may be replayed on restart.

## 18. Unit Test Pattern: Three Attempts for a Failing Item

Testing retry policy independently before running the job prevents misunderstanding `retryLimit(3)`. This snippet uses Spring Retry `RetryTemplate` to demonstrate *max attempts* includes the initial try.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

class PerItemRetryPolicyTest {

    @Test
    void succeedsOnThirdAttempt() {
        AtomicInteger attempts = new AtomicInteger();

        RetryTemplate template = RetryTemplate.builder()
                .maxAttempts(3)
                .retryOn(TemporaryProfileException.class)
                .build();

        String result = template.execute(context -> {
            int current = attempts.incrementAndGet();
            if (current < 3) {
                throw new TemporaryProfileException(
                        "Temporary failure " + current, null);
            }
            return "OK";
        });

        assertEquals("OK", result);
        assertEquals(3, attempts.get());
    }

    @Test
    void stopsAfterThirdFailure() {
        AtomicInteger attempts = new AtomicInteger();

        RetryTemplate template = RetryTemplate.builder()
                .maxAttempts(3)
                .retryOn(TemporaryProfileException.class)
                .build();

        assertThrows(TemporaryProfileException.class,
                () -> template.execute(context -> {
                    attempts.incrementAndGet();
                    throw new TemporaryProfileException(
                            "Still unavailable", null);
                }));

        assertEquals(3, attempts.get());
    }
}
```

This tests **Spring Retry directly**, not proof that a Spring Batch writer calls HTTP exactly three times in all scenarios. Nor does it test step transactions, rollbacks, checkpoints, or skips. You need processor unit tests and **integration tests via Spring Batch Job/Step** to verify actual `faultTolerant()` behavior.

Running the test requires compatible JUnit and Spring Retry dependencies; `TemporaryProfileException` is defined in section 5. You can add step test suites with Spring Batch Test to verify retries, rollbacks, and metadata together.

## 19. Integration Tests to Prove "Per Item" Actually Works

Run the step on a deterministically ordered input set using an HTTP stub or mock service and a test DB to verify the full execution path.

| Test | Input/Injected Error | Assertions Required |
| --- | --- | --- |
| Immediate item success | A succeeds on attempt 1 | One business output, zero retries |
| Recovering item | B fails twice, succeeds on 3rd | B written exactly once; HTTP stub records 3 attempts |
| Exhausted item | C fails all 3 attempts | Step `FAILED` if skip disallowed; does not loop endlessly |
| Two distinct items failing | B and D each fail once then succeed | B and D retry independently, no shared counter |
| Permanent error | E hits `400`/validation | Zero retries; fails/skips per policy |
| Writer deadlock | Chunk write rolls back then recovers | Transaction never commits half a chunk; accurate output |
| Writer API partial commit | Remote API writes partially then times out | Replay does not duplicate side effects |
| Restart | JVM/step stops after several chunks | No dropped or duplicated business keys |
| Multi-threaded | Multiple threads hit `503` together | No race in retry state; retry storm bounded |
| Remote chunking | Worker commits then reply is lost | Redelivery does not duplicate results |
| Data key collision | Two different items share custom retry key | Test catches bad key; no shared retry context |
| Large job | Hundreds of thousands of items with realistic error rate | Duration, attempts, and throughput meet SLA |

**Never assert only `StepExecution.getWriteCount()`:** this figure does not reveal how many HTTP requests were actually sent, nor does it verify that external DBs/APIs avoided duplicate side effects. Reconcile business keys, attempts observed by the HTTP stub/gateway, and committed output counts.

### A Concrete Scenario

Input has 100 items, chunk size 20. Two items B and D fail twice and then succeed. With `retryLimit(3)` and a transactional/idempotent writer:

- B and D **succeed** on their own third attempt.
- Zero items need skipping or cause the step to fail.
- Expected HTTP calls specifically for B and D are 3 per item **assuming no client retries, triggered rollbacks, or extra HTTP logic**.
- Final business output should have all 100 unique keys.
- Never assume `JobRepository` will show "104 HTTP calls" solely from `readCount`/`writeCount`.

Add another test with writer rollbacks to verify exceptions to the per-item attempt assumption for remote side effects.

## 20. Observing Retry Limits in Production

Dashboards should distinguish **Spring Batch counters** from **actual remote attempts**.

| Metric | Meaning | Notes |
| --- | --- | --- |
| `batch.step.read.count` / `StepExecution.readCount` | Items recorded in step lifecycle | Not equal to processor/HTTP invocation counts |
| `writeCount` | Items written per step metadata | Does not replace destination reconciliation |
| `processSkipCount`/`writeSkipCount` | Items skipped by phase | Not attempt counts |
| `rollbackCount` | Step rollbacks | A rollback can have many causes |
| Attempts per operation (client/stub tracing) | Requests actually reaching the API | May include client/gateway retries |
| Retry exhaustion count | Processing units exhausting retry budget | Must be measured in appropriate policy/listener |
| Success after retry | True effectiveness of retries | Inspect both rate and latency |
| Backoff time / retry duration P95 | Time cost of retries | Directly affects SLA |
| Worker concurrency/rate | Total concurrent requests | Must aggregate across multiple JVMs |
| DLQ/redelivery count | Broker-level retries | Independent of step per-item retries |
| Duplicate business operation | Replay/idempotency hits | Measures end-to-end correctness |

Illustrative structured log:

```json
{
  "jobName": "enrichOrdersJob",
  "stepName": "enrichOrdersStep",
  "operationId": "enrich:order-450:version-2",
  "attempt": 2,
  "maxAttempts": 3,
  "errorCode": "PROFILE_SERVICE_503",
  "retryable": true,
  "durationMs": 820
}
```

This is an application-defined log schema, **not data Spring Batch emits automatically for every request**. Never place `operationId` in metric labels due to extreme cardinality; use structured logs/traces for detailed lookup and aggregate metrics by service/step/error category.

## 21. Runbook When Too Many Items Exhaust the Retry Budget

When a large percentage of items exhaust retries:

1. **Confirm the error:** 503/429/deadlock, configuration error, or data bug? Do not raise `retryLimit` before classifying.
2. **Measure real attempts:** inspect retries at HTTP client/gateway, broker, writer, and step; prevent layers from multiplying each other.
3. **Check downstream load:** API quota, connection pool waits, DB lock waits, P95/P99 latency, backlog.
4. **Curb retry storms:** cap concurrency, enforce cluster-wide rate limits, apply backoff/jitter, circuit breakers, or fail fast if SLA is nearly out.
5. **Decide fail vs. skip:** mandatory data must fail/recover; optional items may be quarantined per approved policy.
6. **Reconcile side effects:** for timeouts with unclear outcomes, check operation IDs in API/DB before replaying.
7. **Recover the right `JobInstance`:** once resolved, restart via `JobRepository` and checkpoints without arbitrarily altering identifying `JobParameters`.
8. **Verify data correctness:** missing/duplicate business keys, output versions, and retry ledger if present.
9. **Update capacity plan:** attempt budget against SLA, rate limits, worker scaling headroom, and backlog traffic.
10. **Retest failure windows:** worker crashes, deadlocks, lost replies, rollbacks, and restarts.

**Never manually edit** `BATCH_STEP_EXECUTION` to bypass failing items without reconciliation or while old workers may still be running. A low retry limit is no excuse to skip transaction verification.

## 22. Case Study: How Much Retry Limit Is Enough?

A job must process **1,800,000 items** in **30 minutes**, calling a remote API per item; the API enforces a **1,500 requests/second** quota. Healthy baseline:

- Each worker sends up to 150 HTTP calls/second on a representative workload.
- 10 workers total; ideal aggregate 1,500 calls/second.
- Roughly 5% of attempts hit random transient errors during peak hours.
- Attempts are assumed independent for calculation ease, with no hidden client/gateway retries.
- The API supports idempotency by operation ID.

**Question 1 — Minimum business throughput?**

\[
R_{\mathrm{needed}}=
\frac{1{,}800{,}000}{30\times60}
=1{,}000\text{ items/second}
\]

**Question 2 — With `retryLimit=3`, expected attempts/item?**

\[
E[\mathrm{attempts}]
=1+0.05+0.05^2=1.0525
\]

Expected API demand is roughly:

\[
1{,}000\times1.0525=1{,}052.5\text{ calls/second}
\]

In the idealized model, the 1,500 calls/s quota has headroom. However, retries add latency, some items still exhaust retries, and the job may need recovery; never guarantee SLA compliance from expected averages alone.

**Question 3 — Probability an item fails all three attempts?**

With independent error probability `p=0.05`:

\[
P(\text{exhausted})=p^3
=0.000125=0.0125\%
\]

Out of 1,800,000 items, expected exhausted items are roughly **225**. If business rules require processing everything, the job **still risks failing** due to those items. Raising `retryLimit` must be weighed against SLA, attempt overhead, and real error frequency; off-window recovery may be needed rather than making every item wait longer.

**Question 4 — What if an outage causes 100% of requests to fail for 10 minutes?**

Errors are no longer independent. Every item can burn through all three attempts and still fail; concurrent workers saturate the API and local resources. You need rate limiting, circuit breakers/backoff, controlled failure, and a post-incident restart plan. Never bump `retryLimit` from 3 to 30 without a time budget.

**Question 5 — Can `retryLimit=3` serve as a guarantee that each item is called at most three times across the entire lifetime of a `JobInstance`?**

No. An item can be reprocessed due to transaction rollbacks, a new `StepExecution` after restart, client/gateway retries, or broker redeliveries. If you need a **full business-lifetime limit**, implement a durable operation ledger/budget and test ledger concurrency.

**Question 6 — When scaling to 20 workers, what should you monitor?**

Total calls/s (not just items/s), `429/503` rates, latency, active connections, retries exhausted, rollbacks, queues, quota usage, and unique business outputs. If the API quota stays at 1,500/s, adding workers will not raise sustainable throughput and can trigger a retry storm.

## 23. Per-Item Retry Limit Design Checklist

- [ ] Clarified that `retryLimit(3)` means **three attempts including the initial attempt** under standard retry policies.
- [ ] Distinguished per-item retry from step-level `skipLimit`, job restarts, and broker redeliveries.
- [ ] Retryable errors are mapped accurately; data/code bugs are not accidentally retried.
- [ ] Inputs carry stable business keys and reader checkpoints/restarts are deterministic.
- [ ] Evaluated whether `KeyGenerator` is needed when object identity/`equals` is unstable.
- [ ] Processor performs no non-rollbackable side effects without idempotency.
- [ ] Writer has proper transactions, replays safely, and reconciles target data.
- [ ] Understood that a chunk writer may re-execute SQL for multiple items on rollback.
- [ ] Configured bounded backoff/time limits and accounted for jitter, `Retry-After`, and rate limiters.
- [ ] Planned behavior on retry exhaustion: fail, audited skip, or quarantine per business rules.
- [ ] Did not assume retry counters persist globally across restarts or worker replacements.
- [ ] If lifetime operation budgets are required, implemented a durable, atomic, concurrency-safe ledger.
- [ ] Calculated total attempts/API throughput from retry rates and batch window/SLA.
- [ ] Tested per-item independent failures, exhaustion, deadlocks, rollbacks, restarts, and redeliveries.
- [ ] Instrumented metrics for HTTP attempts, retries exhausted, rollbacks, skips, and unique business outputs.
- [ ] Refrained from adding workers/partitions if downstream quotas or lock contention are the bottleneck.

## 24. References

- [Spring Batch Reference — Configuring Retry](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-retry.html): retry limits and retryable exception classification.
- [Spring Batch Reference — Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retry in chunk processing.
- [Spring Batch Reference — Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip limits and skip policies.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): transactions, stateful retry, rollbacks, and chunk reprocessing.
- [Spring Batch 5.2 API — FaultTolerantStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): `retryLimit`, `retry`, `skipLimit`, `keyGenerator`, `backOffPolicy`.
- [Spring Retry — RetryTemplate](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/support/RetryTemplate.html): retry policies, max attempts, and callbacks.
- [Spring Retry — ExponentialBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): bounded backoff.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): increasing concurrency in steps/partitions/remote execution and practical limits.
- [Spring Batch Reference — ExecutionContext](https://docs.spring.io/spring-batch/reference/domain.html): metadata/checkpoints of `JobExecution` and `StepExecution`.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): delivery/retry and message correlation in remote chunking.

> **Remember:** Per-item retry limits **are an attempt cap within a fault-tolerant step's retry context**, not a global job clock or an exactly-once guarantee. An item can be reprocessed due to rollbacks, restarts, HTTP client retries, or broker redeliveries. Configure the right exceptions, apply appropriate backoff and rate limits, keep item keys stable, design idempotent writers, and measure both **actual attempts and committed business outcomes**. At scale, reliability comes from transactions, checkpoints, and data verification—not merely the number inside `retryLimit(...)`.
