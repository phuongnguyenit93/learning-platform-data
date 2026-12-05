# Unbounded Retries: The Anti-pattern Causing Retry Storms and Data Corruption in Spring Batch

A job processing 10 million transactions uses **Spring Batch remote chunking** with 12 worker Pods. When PostgreSQL or a partner API experiences a 3-minute outage, all workers retry continuously. Some items are retried inside `ItemProcessor`, chunks roll back and Spring Batch retries them, RabbitMQ redelivers unacked messages, and an operator launches a new `JobInstance` when the manager receives no replies. Within minutes, the system generates tens of thousands of attempts for the exact same dataset, connection pools exhaust, queue lag climbs, `JobRepository` fills with indistinguishable executions, and business side effects risk duplication.

This lesson **"Unbounded Retries"** belongs to the **Anti-pattern** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The focus is identifying and eliminating infinite retries—or retries that are **bounded per layer without a pipeline-wide budget**—when scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing models.

Examples are based on **Java 17+, Spring Batch 5.2.x, Spring Retry 2.x, Spring AMQP/RabbitMQ, and PostgreSQL**. API/metric names depend on library versions; numbers, SLOs, and thresholds in this lesson are **hypothetical for learning design and testing**, not measured benchmarks. Every snippet must be integrated with real `JobRepository`, transaction manager, and broker configurations before use.

## 1. Identifying the Anti-pattern

**Unbounded retries** occur when an operation keeps retrying on failure **without a finite stop condition, overall deadline, error classification, or clear terminal outcome**. It happens even when no literal `while(true)` loop appears:

```java
// ANTI-PATTERN: Never use in production batch jobs.
while (true) {
    try {
        externalApi.send(invoice);
        break;
    } catch (Exception ex) {
        // No attempt limit, no overall timeout, no error classification.
    }
}
```

A less obvious form:

```text
HTTP client:         retries 4 attempts per call
Spring Retry:        retries 4 attempts per operation
RabbitMQ:            unlimited requeue
Job restart script:  relaunches endlessly with new parameters

=> No reliable upper bound on total effects/requests.
```

**Core point:** "Unbounded retries" is not just **too many HTTP requests**. It can be **a business loop that never transitions to `FAILED`/quarantine**, breaking SLAs, building queues, pinning threads, and even double-charging or duplicating orders after an ambiguous timeout.

## 2. Distinguishing Retry, Redelivery, Replay, and Restart

| Term | Where It Happens | Unit Retried | Common Failure Mode |
| --- | --- | --- | --- |
| Local retry | `RetryTemplate`, HTTP/JDBC SDK | One API/DB call | Missing attempts cap or deadline |
| Chunk retry | `FaultTolerantStepBuilder` | Item/chunk per retry state | Misunderstanding rollback/buffering |
| Broker redelivery | RabbitMQ/Spring AMQP | Message delivery | Infinite NACK/requeue loop |
| Partition reassignment | Remote partitioning | Child `StepExecution`/partition | Two owners writing concurrently |
| Manager replay | Remote chunking | `ChunkRequest`/items | Commit-before-reply then resend |
| Job restart | `JobOperator`/`JobRepository` | One `JobInstance` | Confusing restart with a new `JobInstance` |
| Manual rerun | Operator/job scheduler | Dataset/business snapshot | Reprocessing non-idempotent work |

These layers **do not automatically share a single retry counter**. A limit in Spring Retry does not count broker redeliveries; a broker delivery limit does not count internal HTTP SDK retries; `JobRepository` cannot by itself prove whether an external API committed.

## 3. Consequences of Unbounded Retries

- **Retry storm:** failed requests are re-sent faster than downstream can recover.
- **Thundering herd:** hundreds of workers wake simultaneously after a fixed or un-jittered exponential delay.
- **Pool starvation:** worker threads sleep in backoff or wait for DB connections, leaving no slots for new work.
- **Unbounded queue:** requests/replies/retry tasks accumulate, leading to GC pressure or OOMs.
- **Indefinite SLA:** a step remains `STARTED` with zero committed progress.
- **Lock/transaction amplification:** deadlocks or timeouts cause repeated rollbacks and conflicts.
- **Poison message loop:** schema-invalid payloads are continuously requeued instead of quarantined.
- **Duplicate side effects:** timeout after business commit followed by retrying as if nothing happened.
- **Operational opacity:** nobody knows which attempt an operation is on, who owns it, or whether money was already transferred.
- **Infrastructure cost:** more pods, broker I/O, DB WAL, and monitoring cardinality with zero increase in successful throughput.

**Never evaluate retries solely by per-attempt success rate.** Observe **unique committed business outcomes, total retry amplification, oldest pending work age, and clean restartability**.

## 4. Overload Feedback Loop Diagram

```mermaid
flowchart TD
    A["Upstream / DB slows down"] --> B["Chunk/API attempts time out"]
    B --> C["Immediate or multi-layer retries"]
    C --> D["Request load and lock waits spike"]
    D --> A
    C --> E["Worker threads + pools occupied"]
    E --> F["Queue lag and pending replies grow"]
    F --> G["Timeout / reassign / replay"]
    G --> C
```

An already saturated system may **lack capacity to ever recover** because old attempts keep competing with new work. Adding more workers inside this loop usually worsens the outage. Breaking the feedback loop requires **throttling dispatch, bounding attempts, applying backoff/jitter, capping in-flight work, and enforcing terminal outcomes**.

## 5. Classify Errors Before Enabling Retries

| Error | Retry? | Prerequisites |
| --- | --- | --- |
| PostgreSQL deadlock / serialization failure | Yes, bounded | Proper transaction rollback; backoff; measure lock contention |
| DB connection reset on primary failover | Yes, bounded | Reconnect, resolve transaction outcome if ambiguous |
| HTTP 429 | Yes, respecting quota/`Retry-After` | Define deadline and rate budget |
| HTTP 502/503/504 | Yes, if API contract permits | Jitter, max attempts, server recovery |
| HTTP network timeout on idempotent GET | Usually yes | Per-attempt timeout and total deadline |
| HTTP timeout after POST that may have committed | **No blind retry** | Stable idempotency key / outcome lookup |
| HTTP 400/422 due to invalid data | Not by default | Quarantine/fix data |
| HTTP 401/403 due to auth/permissions | No blind retry | Fix identity/credentials; audit |
| Missing config, schema incompatibility | No | Fail fast, fix deployment |
| Permanent unique constraint violation | Not via normal retry | Check business duplicate and idempotency |
| OOM, thread deadlock, filesystem permissions | Do not treat as transient item error | Fix resource/code/permissions and restart properly |

**Misconfiguration errors will not vanish after sleeping 100ms.** Putting `Exception.class` into the retryable list can turn a permanent error into a job that never terminates.

## 6. Ambiguous Outcomes: Client Failure Does Not Mean Server Did Nothing

Example:

```text
T0: worker POST /charge with operationKey=X
T1: provider commits charge successfully
T2: TCP response is lost
T3: worker receives SocketTimeoutException
T4: worker retries with a different operationKey
T5: provider charges a second time
```

The danger is mistaking a **failed response** for a **failed business operation**. For external payments, emails, inventory reservations, or event publishing, distinguish:

1. **Known failure:** definitely no side effect applied.
2. **Known success:** durable receipt/outcome obtained.
3. **Unknown outcome:** cannot conclude from a timeout; must query/reconcile by stable key.

**Safe retries require the exact same idempotency key across attempts**, enforced by downstream deduplication or a dedicated business ledger as the source of truth. If downstream does not support idempotency, design reconciliation/manual review or appropriate compensation rather than promising exactly-once with `retryLimit` alone.

## 7. How Large Can Retry Amplification Get?

Suppose:

```text
100 original logical operations/s
every operation fails immediately
each operation makes 4 HTTP attempts

=> 400 outbound attempts/s ignoring backoff/queue effects
=> 300 extra retry attempts/s on top of 100 originals/s
```

With `N` operations/s and `A` attempts per operation:

```text
outbound_attempt_rate ≈ N × A
retry_amplification = outbound_attempts / original_operations
```

This is a **directional model**, assuming steady rates and excluding other layers. If 4 HTTP client attempts nest under 3 `RetryTemplate` attempts, the count **can reach 12 outbound attempts/operation** even before broker redeliveries; not every case hits the maximum.

When committed throughput is only 20 operations/s while outbound attempts exceed 1,000/s, adding concurrency goes the wrong way; find the root cause of failures and stop amplification.

## 8. Without a Total Retry Budget, Local Limits Are Insufficient

An operation may pass through:

```mermaid
flowchart LR
    I["Logical operation"] --> H["HTTP SDK max 3"]
    H --> R["RetryTemplate max 3"]
    R --> B["Unlimited broker deliveries"]
    B --> J["Repeated manual job relaunches"]
```

`3 × 3 = 9` is only the upper bound of **two directly nested layers**. If the broker requeues endlessly, **total attempts have no upper bound**. Even if the broker caps deliveries, an operator might accidentally create new `JobInstance`s and replay the same snapshot.

The fix is not setting the same number on every layer. Pick **which layer owns retry responsibility**, disable or account for hidden retries, and maintain a **logical retry budget** across replays/restarts when business requires it.

## 9. Six Guardrails of a Safe Retry Policy

1. **Exception/status classification:** retry only recoverable transient errors.
2. **Max attempts:** upper bound per retry context.
3. **Total elapsed/deadline:** stop or defer once a reasonable time window expires.
4. **Backoff + jitter + `Retry-After`:** avoid synchronized waves hitting a failing service.
5. **Concurrency/rate budget:** bound aggregate load across all worker replicas.
6. **Terminal state:** success, recoverable failure, quarantine/DLQ, or explicit step/job failure with auditing and offline replay plans if needed.

Two accompanying invariants: **work intent is never lost** and **business effects never duplicate** across crashes/retries. A policy that "stops retrying" by silently ACKing and dropping an item **replaces one anti-pattern with data loss**.

## 10. A State Machine Instead of an Infinite Loop

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: admit/claim
    RUNNING --> SUCCEEDED: outcome committed
    RUNNING --> RETRY_WAIT: transient + budget left
    RETRY_WAIT --> RUNNING: deadline valid and capacity ready
    RUNNING --> FAILED: permanent or attempts exhausted
    RUNNING --> UNKNOWN: ambiguous external outcome
    UNKNOWN --> SUCCEEDED: reconciliation confirms success
    UNKNOWN --> RETRY_WAIT: confirmed not applied + budget left
    UNKNOWN --> QUARANTINED: needs manual inspection
    FAILED --> QUARANTINED: business repair/review
    SUCCEEDED --> [*]
    QUARANTINED --> [*]
```

Do not let an operation cycle back to `PENDING` **indefinitely** just because an operator clicks "retry." Every transition needs **operation key, attempt count, first-seen timestamp, owner/fencing, last failure category, `nextAttemptAt`, deadline, and audit reason** if stored in a durable work ledger.

## 11. Choosing Which Layer Owns Retries

A sound design must answer: **"Which layer owns the retry count, and what happens when the budget runs out?"**

| Activity | Preferred Retry Owner | Why |
| --- | --- | --- |
| SQL update inside chunk transaction | Spring Batch fault-tolerant step | Ties rollback and skip/retry to chunk semantics |
| Idempotent HTTP read in processor | Client layer or a dedicated wrapper | Enforces deadlines/`Retry-After` per API contract |
| Irreversible external side effect | Business operation orchestrator | Needs idempotency/reconciliation; no blind retries |
| Message unconsumable during broker outage | Messaging transport/reconnect policy | Preserves messages without redelivery loops |
| Partition worker crashes | Job/partition recovery controller | Needs ownership, `JobRepository`, checkpoints |
| Schema-invalid poison payload | Quarantine/DLQ | Never retry malformed payloads repeatedly |

You do not strictly have to limit the entire system to **a single retry**, but you must **know exactly** how layers nest. If you configure 5 retries inside `ItemProcessor` and also turn on `faultTolerant().retry(Exception.class)`, measure actual API calls and pick one primary owner. Disable default SDK retries when you want an explicit upper bound.

## 12. Spring Batch 5.2: Fault-Tolerant Chunk With Finite Limits

A `Step` illustrating bounded retries for transient DB connection errors:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

public Step boundedInvoiceStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemProcessor<Invoice, NormalizedInvoice> processor,
        ItemWriter<NormalizedInvoice> writer) {

    ExponentialRandomBackOffPolicy backoff =
            new ExponentialRandomBackOffPolicy();
    backoff.setInitialInterval(200);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(3_000);

    return new StepBuilder("boundedInvoiceStep", jobRepository)
            .<Invoice, NormalizedInvoice>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .noRetry(IllegalArgumentException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .build();
}
```

`Invoice`/`NormalizedInvoice` are application domain types; readers/writers must have proper transaction and restart semantics. `TransientDataAccessException` is Spring JDBC's exception hierarchy; retry it only when your DB driver/dialect translates the target failures properly. Production jobs may also need `RetryListener`, `SkipListener`, and step metrics to explain failures.

**Do not interpret `retryLimit(3)` as "at most 3 HTTP calls across the whole system."** It belongs to **step fault-tolerance**, tied to item/chunk retry state and rollbacks; actual downstream calls also depend on processor/writer implementations, HTTP clients, and broker deliveries. Verify actual invocation counts at the lowest layer via integration tests.

### 12.1. Watch Out for `retryPolicy(...)` and `backOffPolicy(...)`

Per Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc, configuring `backOffPolicy` interacts conditionally with `retryPolicy` depending on builder APIs; **never add a custom `retryPolicy(...)` and assume the backoff policy still applies automatically**. Write a test throwing transient exceptions, log actual delays, and verify the builder configuration on **your exact version**.

## 13. Infinite Retries Inside a Processor Are Even Worse Than Step Failure

**Anti-pattern:**

```java
public NormalizedInvoice process(Invoice invoice) {
    for (;;) {
        try {
            return partnerClient.normalize(invoice);
        } catch (RuntimeException ex) {
            // Never even returns to the framework to roll back or fail the step.
        }
    }
}
```

When a processor never returns or throws:

- Spring Batch cannot finish the chunk or write a checkpoint.
- `JobOperator.stop` may not take effect promptly if the thread is trapped in the loop.
- Dozens of threads hold memory and connections indefinitely.
- `StepExecution` metrics show `STARTED` with zero progress.
- Pod termination can kill the process mid-side-effect.

**Fix:** let errors propagate out of the processor after **finite attempts/deadline**, or hand off to durable deferred retries when appropriate; the framework can then mark `FAILED` or execute skip/quarantine per business policy.

## 14. Spring Retry 2.x: `RetryTemplate` With Finite Attempts

Example `RetryTemplate` for **specific transient HTTP upstream errors** mapped by the application:

```java
import java.util.Map;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;

public final class PartnerRetryPolicy {

    private PartnerRetryPolicy() {}

    public static RetryTemplate build() {
        RetryTemplate template = new RetryTemplate();
        template.setRetryPolicy(new SimpleRetryPolicy(
                4,
                Map.<Class<? extends Throwable>, Boolean>of(
                        TemporaryPartnerException.class, true),
                true,  // traverse causes
                false  // unlisted exceptions are not retried by default
        ));

        ExponentialRandomBackOffPolicy backoff =
                new ExponentialRandomBackOffPolicy();
        backoff.setInitialInterval(250L);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(2_000L);
        template.setBackOffPolicy(backoff);
        return template;
    }
}
```

`TemporaryPartnerException` is an application-defined exception; the snippet omits the real client. Here `SimpleRetryPolicy` caps execution at **4 attempts including the initial call**, meaning **at most 3 retries** within one `RetryTemplate.execute`. Never replace the exception map with `Exception.class → true`.

Usage:

```java
RetryTemplate template = PartnerRetryPolicy.build();
PartnerResult result = template.execute(context ->
        partnerClient.lookup(invoiceKey));
```

**Important:** bounded `RetryTemplate` attempts **do not automatically set per-attempt network timeouts, global rate limits, total `JobInstance` retry duration, or idempotency**. The underlying client must enforce connect/read/request timeouts and clear replay semantics.

### 14.1. Unbounded Backoff Policies

```java
// WRONG: An infinite-attempts policy by design.
// Never use AlwaysRetryPolicy for production operations.
// template.setRetryPolicy(new AlwaysRetryPolicy());
```

Even `AlwaysRetryPolicy` paired with a 30-second backoff can keep an operation from ever reaching a terminal state. Backoff slows retries down—**it does not create a stopping point**.

## 15. Attempt Limits Differ From Elapsed-Time Budgets

Suppose 4 attempts, each HTTP call timing out after 30 seconds, with delays of 1, 2, and 4 seconds:

```text
Worst-case rough duration
  ≈ (4 × 30 s) + (1+2+4) s
  = 127 s
```

`maxAttempts=4` does not mean the operation finishes in 4 seconds. You must design:

| Guardrail | Sample Experimental Value | What Does It Protect? |
| --- | --- | --- |
| Connect timeout | 1s | Prevents waiting forever to connect |
| Per-call response timeout | 5s | Prevents hanging when server stops replying |
| Max attempts | 4 | Prevents infinite tries within context |
| Backoff max interval | 3s | Prevents overly long single sleeps |
| Overall logical deadline | 30s | Prevents exceeding defined SLA |
| Durable retry budget | 7 total attempts across deliveries | Bounds retries across crashes/restarts |
| Retention/quarantine deadline | 24h per business contract | Prevents retaining poison work indefinitely |

Values above are **hypothetical samples**. Deadlines must align with user-facing SLAs, job completion windows, broker message TTLs, worker termination grace periods, and downstream recovery capacity. **A caller-side timeout does not guarantee the background operation stopped**: the thread/HTTP call may still be running or the server may have committed after the client timed out.

### 15.1. Where Should Total Elapsed Timeout Be Checked?

With Spring Retry's `TimeoutRetryPolicy`, you can use a composite retry policy to stop based on **max attempts and timeout**; however, integration-test what happens if time expires mid-attempt or during backoff. A policy checked before the next attempt **does not interrupt** an already running socket read or SQL statement. Enforce **hard timeouts at the network/database client** and define how to fail/defer/quarantine once the deadline expires.

## 16. Exponential Backoff and Jitter Do Not Replace Retry Limits

With base delay `d₀`, multiplier `m`, and cap `dmax`:

```text
deterministic delay(k) = min(dmax, d0 × m^k)
k = 0,1,2,... for intervals between attempts

d0=250ms, m=2, cap=2000ms
=> 250ms, 500ms, 1000ms, 2000ms, 2000ms, ...
```

Because `dmax` is finite, retrying forever still takes infinite total time and keeps hitting the API **forever roughly every `dmax`**. If 1,000 workers start together at `t0`, a deterministic schedule creates retry waves:

```text
t0       1,000 failed calls
t0+250ms ~1,000 retry calls
t0+750ms ~1,000 retry calls
t0+1.75s ~1,000 retry calls
```

Jitter spreads out retry timing. Note that **Spring Retry's `ExponentialRandomBackOffPolicy` randomizes the multiplier per its own contract**, which is not identical to "full jitter" in other algorithms. Test the distribution/bounds against the exact policy rather than hardcoding a random delay vector in unit tests.

## 17. HTTP 429 and `Retry-After`: Do Not Retry Before the Server Allows

HTTP `Retry-After` can be **delta-seconds** or an HTTP-date. For example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
```

If client exponential backoff suggests 250ms while upstream asks for 4 seconds, the caller should not retry at 250ms. A sensible policy:

```text
clientDelay = boundedBackoffWithJitter()
serverDelay = validatedRetryAfter()
earliestNextAttempt = now + max(clientDelay, serverDelay)

if earliestNextAttempt > operationDeadline:
    defer to durable retry store or fail/quarantine
else:
    schedule next attempt with bounded concurrency
```

Do not override `Retry-After: 3600` with a 1-second delay just because your retry deadline is shorter; if the business cannot wait, **stop the operation and persist intent durably** for policy-driven handling. Test invalid headers, HTTP-dates, clock skew, timeouts, and failovers.

## 18. Why Sleeping Inside Worker Threads Causes Congestion

A `RetryTemplate` with blocking backoff sleeps on **the thread executing the callback**. If 32 chunk threads all sleep for 10 seconds:

```text
32 active worker slots sleeping
0 slots processing new work during that window
JDBC/HTTP resources may remain held depending on transaction scope
Ready queue and oldest work age climb
CPU looks low while throughput is also low
```

Never conclude "CPU is idle, double the worker count." Inspect **thread states, transaction boundaries, Hikari/JDBC pool pending counts, heap/chunk payload retention, and committed throughput**. If retries must wait minutes or hours, consider **durable delayed retries** offloaded from active chunk threads, preserving owner, attempt count, deadline, and reconciliation.

### 18.1. Treating `Thread.sleep` as Backpressure Is Wrong

`Thread.sleep(1000)` is not a substitute for rate limits, retry budgets, or finite admission queues. Inside a transactional `ItemProcessor`, it can needlessly stretch transaction lifetimes. On interrupt, code must respect shutdown/cancellation—never swallow `InterruptedException` and keep looping endlessly.

## 19. Concurrency and Retries Must Share One Resource Budget

Suppose 10 worker Pods, each running 8 active chunks, and each chunk retries 4 times:

```text
Nominal concurrent logical operations = 10 × 8 = 80
Max attempts if all fail simultaneously = 80 × 4 = 320
```

This is the **nominal total attempts across operations**, not 320 simultaneous attempts if each chunk uses one thread. However, if retries are enqueued as independent async tasks, in-flight attempts can exceed worker concurrency unless explicitly capped.

Enforce:

- Bounded `maxPoolSize` and executor queue capacity.
- Bounded JDBC/HTTP connection pools and timeouts.
- Bounded broker consumer prefetch and manager pending request windows.
- **Cluster-wide** rate budgets, not just per-JVM `Semaphore`s.
- Retry amplification alerts and per-logical-operation deadlines.
- Rejection/deferral paths that preserve work durably instead of silently dropping it.

A `Semaphore(8)` inside each JVM across 10 replicas allows up to 80 concurrent operations cluster-wide. To enforce a shared quota, use a distributed rate limiter or per-replica budgets recalculated safely on autoscale.

## 20. Exhausting the Retry Budget Must Produce a Transparent Outcome

Once transient attempts are exhausted, at least four valid actions exist depending on your contract:

1. **Fail the step/job** with a clear error; `JobRepository` persists state for operator investigation and proper restart.
2. **Skip** the item only when business rules permit dropping that record, with auditing and an appropriate `SkipListener`.
3. **Quarantine/DLQ** with payload/operation key, reason, and controlled replay authorization.
4. **Defer** to a durable ledger or delayed message with managed deadlines and future attempts.

Not every error is skippable. A failed payment or invoice must receive a terminal business status, compensation, or quarantine—**never** turn into `COMPLETED` by ignoring exceptions. Nor may a Spring Retry `RecoveryCallback` return a fake "success object" when the upstream operation never succeeded.

## 21. RabbitMQ: Infinite `NACK(requeue=true)` Is a Transport Loop

A consumer receives a schema-invalid message and throws an exception; the listener container may return a negative acknowledgement with requeue:

```text
Broker deliver #1 -> worker parse error -> NACK requeue
Broker deliver #2 -> worker parse error -> NACK requeue
Broker deliver #3 -> worker parse error -> NACK requeue
... can loop infinitely
```

If a message fails deterministically, repeating across one or more consumers **produces no new information**. It wastes CPU, network, and broker I/O, and can starve valid work behind it.

**Setting `defaultRequeueRejected=false` alone does not guarantee work is saved.** In RabbitMQ, rejecting/nacking **without requeue** routes to a **dead-letter exchange** only when DLX/routing is properly configured; without a valid DLX, messages may be dropped. Verify **by testing** that payloads land in the DLQ and have an assigned handler.

### 21.1. Redelivery and Retry Count Are Not Automatically Equal

RabbitMQ delivery tags are scoped to a **channel**, not a business operation counter. Messages are redelivered after consumer crashes, manual requeues, queue policies, or connection closures. The `redelivered` flag only tells you the broker believes the delivery was sent before—**not the total pipeline attempt count**.

The `x-death` header records **dead-lettering** events under matching broker policies/topologies; it is **not a reliable counter for every `basic.nack(requeue=true)`**. To bound logical operations across deliveries and restarts, use a durable attempt counter or a broker delivery-limit policy with verified semantics.

## 22. Spring AMQP: Finite Retries Followed by Controlled Rejection

An illustrative container advice setup for a listener—**shown at the transport level**, not a complete Spring Batch topology:

```java
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;

@Bean
Advice boundedAmqpRetryAdvice() {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(300, 2.0, 3_000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
}
```

**Attach this advice to the right listener container factory** in your application, paired with a properly designed queue, DLX, and ACK mode. A standalone bean snippet does not give all Rabbit listeners bounded retries. `RetryInterceptorBuilder` performs client-side retries around the listener invocation; **it does not limit total broker deliveries across crashes/reconnects or manual requeues elsewhere**.

Resulting flow:

1. Listener errors are classified, and the retry interceptor tries up to the configured max attempts per delivery context.
2. Once attempts exhaust, the recoverer fails the listener with **reject, do not requeue** semantics.
3. The broker dead-letters or drops the message per the active **queue DLX policy**.
4. Ops inspects the DLQ/operation ledger and reconciles unfinished work.

**Do not feed every exception into the retry interceptor** and let HTTP 400 or invalid schemas sleep for tens of seconds. You may need `BinaryExceptionClassifier`, a listener error handler, a fatal exception strategy, and separate rules for deterministic failures; test converter/deserialization failures occurring **before** the listener body runs.

## 23. Distinguish DLQ From Delayed Retry Architectures

```mermaid
flowchart TD
    Q["Main queue"] --> W["Worker"]
    W -->|success + committed| ACK["ACK"]
    W -->|transient, attempts & deadline left| S["Durable delayed retry"]
    S -->|schedule by nextAttemptAt| Q
    W -->|permanent / exhausted| DLQ["Quarantine / DLQ"]
    DLQ --> OPS["Review / repair / controlled replay"]
```

A **DLQ** holds unprocessable messages; a **delayed retry queue** waits an interval before the next valid attempt. Mixing the two can create a TTL/DLX loop:

```text
main -> retry queue (TTL) -> main -> retry queue (TTL) -> ...
```

Without attempts and deadlines checked against a **durable source of truth**, that loop still retries forever—only slower. Retention, retry queue TTLs, DLX routing, and publisher confirms must be verified alongside `JobRepository`.

### 23.1. Never ACK the Original Before Securing a Durable Handoff

A worker encounters a transient error and wants to schedule a delayed retry. If it **ACKs the original** and crashes before durably persisting the retry intent, business work can be lost. Options depend on topology:

- Atomic broker dead-letter routing per verified broker semantics and queue policies.
- Publish the delayed retry with **publisher confirms**, then ACK the original per protocol design.
- Transactional outbox/ledger when the business database is the source of truth, paired with a dispatcher/reconciler.

There is no magic default distributed atomic transaction spanning RabbitMQ, PostgreSQL, `JobRepository`, and external APIs. **Reconciliation and idempotency** are mandatory whenever no single transaction manager covers every side effect.

## 24. Broker Delivery Limits Help, But Do Not Replace Business Budgets

Some queue types such as **RabbitMQ quorum queues** support delivery limits and poison-message handling depending on version and policies. Check:

- Queue type: classic vs. quorum.
- Broker version and current delivery-limit semantics.
- What happens at the limit: dead-letter vs. drop depending on DLX.
- Whether the policy applies to the target queue without accidentally altering durability/topology.
- Counter/delivery-count semantics across broker restarts or queue migrations.

Even if the broker caps deliveries at 5, each delivery could execute **4 Spring Retry attempts × 3 HTTP SDK attempts**. One logical operation could still generate **60 network calls in the worst-case nested model**. Thus a broker limit only caps **one layer**.

## 25. Remote Chunking: Three-Layer Retries Invisible to the Manager

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as RabbitMQ
    participant W as Worker
    participant DB as Business DB
    M->>Q: ChunkRequest(id=K)
    Q->>W: Delivery #1
    W->>DB: Write/commit
    DB-->>W: Commit success
    Note over W: Crashes before ACK or ChunkResponse
    Q->>W: Delivery #2 to another worker
    W->>DB: Re-execution same business items
    W->>Q: ChunkResponse
    Q-->>M: Reply
```

If the writer is not idempotent, a chunk that already **committed business work** can re-execute because an ACK or reply was lost. Unbounded retries multiply these duplication opportunities.

In Spring Batch Integration remote chunking:

- The manager reads and batches items into `ChunkRequest`s; workers process `ChunkRequest`s and send back `ChunkResponse`s.
- The manager tracks pending requests/replies and timeouts; **a timeout does not mean the worker died or the DB did not commit**.
- `RemoteChunkingManagerStepBuilder.throttleLimit` (in versions supporting it) limits **pending requests**, not global retries or broker backlog.
- Across worker errors or manager restarts, track **chunk identity, operation keys, reply correlation, late/duplicate responses**, and `JobRepository` metadata.

**Never put a `while(true)` loop in the manager to endlessly republish pending chunks.** The manager may simply be waiting on a reply from a worker that already committed while the broker/network is slow; blind republishing duplicates business effects.

## 26. Remote Partitioning: Reassignment Is Not Simple Item Retry

A `StepExecutionRequest` typically tells a worker to execute **one partition**, with its `ExecutionContext`/step name/ID tied to the shared `JobRepository`. If a worker loses connectivity:

1. The manager sees the partition has not finished.
2. The old worker may **still be writing to the DB**, having only lost its reply channel.
3. `JobRepository` may still show `STARTED` or checkpoints reflecting only the most recent chunk.
4. Reassigning the partition to another worker too early can cause **overlapping processing**.

This is not fixed by "adding `retryLimit=10`." You need:

- Liveness verification ensuring the old owner stopped or has been **fenced**.
- Inspection of child `StepExecution`, `ExecutionContext`, and `BatchStatus`.
- Stable partition names/ranges and an immutable input snapshot.
- Reconciliation of committed outcomes and business idempotency.
- Restarting the proper `JobInstance` when state is valid, rather than creating a new instance to "try again."

**Never update `BATCH_STEP_EXECUTION.STATUS` or `BATCH_JOB_EXECUTION.STATUS` via raw SQL to force `FAILED` and restart** without knowing whether the old worker is still alive with open transactions.

## 27. Multi-Threaded Steps and Parallel Steps: Retries Compound Per Pool

Inside a single Pod with `ThreadPoolTaskExecutor`:

```text
maxPoolSize = 16
queueCapacity = 200
retry backoff = 10s
16 active chunk threads all sleeping
=> queued tasks climb, committed throughput near 0
```

A bounded executor:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public ThreadPoolTaskExecutor batchExecutor() {
    ThreadPoolTaskExecutor e = new ThreadPoolTaskExecutor();
    e.setCorePoolSize(4);
    e.setMaxPoolSize(8);
    e.setQueueCapacity(32);
    e.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    e.setThreadNamePrefix("batch-bounded-");
    return e;
}
```

Bounding a queue does not by itself save business items. If submission throws `TaskRejectedException`, **let the step fail/restart cleanly per semantics** or keep work intent in a durable source—never catch and discard tasks.

**A Spring Batch `StepExecution` can be shared across multiple chunk threads** in a multi-threaded step; `@StepScope` does not create per-thread reader instances. Stateful readers/writers and mutable retry counters require thread-safety tests. With parallel steps, each step has its own retry policy yet **competes for the same DB/API quotas**—never inspect one step's retry count in isolation.

## 28. Convert Long Retries Into Delayed Work—Still Bounded

One solution for long retries is **releasing the worker slot** and persisting `nextAttemptAt` in a durable ledger:

```text
logical operation X created at T0
attempt 1 fails: wait until T0+5s
attempt 2 fails: wait until T0+15s
attempt 3 fails: wait until T0+35s
deadline expires: QUARANTINED/FAILED with evidence
```

Advantage: workers do not sleep for minutes, freeing queues and pools for healthy work. Still, you need a **bounded** state machine tracking:

- `attemptCount` across deliveries and restarts.
- `firstSeenAt` and an immutable business deadline.
- `nextAttemptAt`, retry reason, and error classification.
- Owner/lease/fencing to prevent two workers from claiming concurrently.
- Clear `SUCCEEDED`/`FAILED`/`QUARANTINED` outcomes.
- A replay tool requiring operator approval rather than silently resetting attempts to 0.

An **unbounded** delayed-retry queue only changes the shape of the anti-pattern: from "retrying forever in RAM" to "retrying forever in a broker or database."

## 29. An Illustrative PostgreSQL Work Ledger

This is a **custom application-level ledger** for independent logical operations. It **does not replace `JobRepository`** and must not be wired directly into Spring Batch partition recovery without full integration/chunk checkpoint design.

```sql
CREATE TABLE batch_operation_retry (
    operation_key    VARCHAR(180) PRIMARY KEY,
    snapshot_id      VARCHAR(100) NOT NULL,
    state            VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts         INTEGER NOT NULL DEFAULT 0,
    max_attempts     INTEGER NOT NULL DEFAULT 6,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deadline_at      TIMESTAMPTZ NOT NULL,
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    owner_id         VARCHAR(100),
    generation       BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    last_error_code  VARCHAR(100),
    completed_at     TIMESTAMPTZ,
    CONSTRAINT retry_attempts_nonnegative CHECK (attempts >= 0),
    CONSTRAINT retry_max_positive CHECK (max_attempts > 0),
    CONSTRAINT retry_state_allowed CHECK (
        state IN (
          'PENDING', 'CLAIMED', 'SUCCEEDED',
          'FAILED', 'QUARANTINED', 'UNKNOWN'
        )
    )
);

CREATE INDEX batch_retry_ready_idx
    ON batch_operation_retry(state, next_attempt_at);
```

The `operation_key` must remain stable across HTTP attempts, broker redeliveries, and job restarts. `attempts` counts **per the agreed business contract** (e.g., how many times processing a logical operation began), not automatically low-level network calls; if an SDK retries silently underneath, deeper metrics are required.

### 29.1. Claim Only While Budget Remains

PostgreSQL `FOR UPDATE SKIP LOCKED` claim pattern for a custom manager/worker:

```sql
WITH candidates AS (
    SELECT operation_key
    FROM batch_operation_retry
    WHERE state = 'PENDING'
      AND attempts < max_attempts
      AND next_attempt_at <= clock_timestamp()
      AND deadline_at > clock_timestamp()
    ORDER BY next_attempt_at, operation_key
    LIMIT :claimLimit
    FOR UPDATE SKIP LOCKED
)
UPDATE batch_operation_retry AS op
SET state = 'CLAIMED',
    owner_id = :workerId,
    generation = op.generation + 1,
    lease_until = clock_timestamp() + INTERVAL '2 minutes',
    attempts = op.attempts + 1
FROM candidates AS c
WHERE op.operation_key = c.operation_key
RETURNING op.operation_key, op.attempts, op.max_attempts,
          op.generation, op.deadline_at, op.lease_until;
```

Set `claimLimit` based on **real worker capacity**, e.g., no more than available permits. Keep the claim transaction short; never hold `FOR UPDATE` locks across multi-minute HTTP calls. This query **does not yet include** lease renewal/expiry recovery, failed/unknown reconciliation, deadline terminalization, transactional outbox, or fencing at the business write point. **Do not copy this fragment as-is and assume you have a complete exactly-once system.**

## 30. Leases and Fencing: Retry Limits Alone Do Not Prevent Duplicate Writes

Suppose worker A claims `operationKey=X, generation=7` and hits a network pause. Its lease expires, and worker B claims generation 8. A wakes up and sends the external side effect, and B sends it too:

```text
T0  A claims X, generation 7
T1  A loses broker/DB connectivity
T2  A's lease expires
T3  B claims X, generation 8
T4  Both A and B may try to commit X
```

When targeting a DB in the same system, you can enforce a **fencing token/generation check** inside the transaction plus a unique business operation key so only the valid owner commits. However, an external API without fencing/idempotency support is not protected by a local ledger alone. You must design a **downstream idempotency key** and outcome query/compensation.

Never auto-retry immediately on lease expiry without knowing whether the previous external call finished; transition to `UNKNOWN`, reconcile first, or use idempotent replay. **A timeout is a signal to inspect, not proof that no side effect happened.**

## 31. Terminalization: Exhausted Operations Must Be Explicitly Marked

If queries only check `WHERE attempts < max_attempts`, exhausted operations are **never claimed again** yet remain in `PENDING`. This is a form of **silent stuck work**: the job stops progressing even though the queue appears empty. You need an audited state transition:

```sql
-- Example for a custom work ledger, run periodically with proper ownership.
UPDATE batch_operation_retry
SET state = 'QUARANTINED',
    last_error_code = COALESCE(
      last_error_code, 'RETRY_BUDGET_EXHAUSTED')
WHERE state = 'PENDING'
  AND (attempts >= max_attempts
       OR deadline_at <= clock_timestamp())
RETURNING operation_key, attempts, max_attempts,
          deadline_at, last_error_code;
```

**Note:** This query excludes `CLAIMED`/`UNKNOWN` because they either have an owner or an ambiguous outcome, requiring dedicated lease/reconciliation handling. If a deadline expires after an external operation **committed while its reply was lost**, blindly marking `FAILED` and triggering compensation can be wrong. Inputs to terminalization must include **business outcome** and ownership state, not just age.

Persist:

- `lastErrorCategory` and error timestamp.
- Attempt count and terminalization reason.
- `operationKey` and input snapshot/schema version.
- Who/what authorized replay after quarantine.
- Timestamp of the last reconciliation with downstream/broker.

Never automatically reset `attempts=0` every night to "save stalled work" without an operational decision; resetting like that just creates **infinite retries on a daily cycle**.

## 32. Idempotent Output Is a Prerequisite for Retries and Restarts

For deterministic invoice normalization inside **a single database transaction**, a unique key constraint is the foundational safeguard:

```sql
CREATE TABLE normalized_invoice (
    snapshot_id       VARCHAR(100) NOT NULL,
    invoice_id        BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, invoice_id)
);

-- If the same input/snapshot produces identical output, retries can upsert.
INSERT INTO normalized_invoice (
    snapshot_id, invoice_id, normalized_amount)
VALUES (:snapshotId, :invoiceId, :amount)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE SET normalized_amount =
    EXCLUDED.normalized_amount;
```

Prerequisites:

1. `snapshotId`/`invoiceId` is a stable identity across attempts.
2. Transformation is deterministic for a given snapshot.
3. Re-writing identical data does not fire non-idempotent triggers, audits, or external effects.
4. The writer's transaction manager actually wraps this SQL.
5. The dual-write window between `JobRepository`/reader checkpoints and the business DB has been evaluated.

**Upsert does not fit every domain**: for `balance = balance + amount`, a second update adds the money again. For payment APIs or sending emails, use an operation ledger, conditional state transitions, or downstream idempotency keys with auditing and reconciliation.

### 32.1. Idempotency Does Not Make Infinite Retries Acceptable

Even when duplicate side effects are blocked, an endless retry loop still pins queues, threads, and DB connections and has no terminal SLA. **Idempotency protects correctness—it is not permission to retry forever.**

## 33. Fail, Skip, and Quarantine Are Not Equivalent in Spring Batch

A Spring Batch `Step` can end as:

| Outcome | When Is It Valid? | What Must Never Be Assumed |
| --- | --- | --- |
| `COMPLETED` | All valid work processed per contract; any skips are audited and approved | External effects are automatically exactly-once |
| `FAILED` | Error unrecoverable within budget; needs investigation/restart | Input is permanently lost |
| `STOPPED` | Operator halted job cleanly to preserve restartable state | In-flight external operations all stopped instantly |
| Skipped item | Business permits dropping specific invalid records, with reporting | Any payment/transaction can safely be skipped |
| DLQ/quarantine | Work cannot complete right now; has owner and replay plan | Job may report completed while business work is still missing |

**Never use `skip(Exception.class).skipLimit(Integer.MAX_VALUE)` to hide excessive retry failures.** If the business cannot afford to drop an invoice, fail the job or manage the item in quarantine under an SLA—do not raise skip limits just to keep dashboards green.

A valid Spring Batch skip rule **approved for data validation**, not external side effects:

```java
// Illustrative inside StepBuilder's faultTolerant() chain:
.skip(InvalidInvoiceException.class)
.skipLimit(20)
```

`InvalidInvoiceException` is application-defined. Other exceptions must still fail or follow separate retry policies. For financial transactions, **never put HTTP timeouts in the skip list** without reconciling whether downstream already applied the effect.

## 34. Job Restarts Must Target the Exact `JobInstance`

A failed launch creates a `JobExecution` with status `FAILED`. If an operator wants to **restart** the same logical input, verify:

- Original identifying `JobParameters` are preserved—never inject a fresh timestamp into identifying parameters just to force another run.
- `JobRepository`/`ExecutionContext` are intact and the job is restartable.
- Input snapshot, partition plan, and step names have not changed outside tested migrations.
- Old workers/managers can no longer write or have been fenced.
- Pre-crash outputs are protected by idempotency and reconciliation.

**Scheduler anti-pattern:**

```text
every 1 minute:
    if no COMPLETED job:
        launch job with runId=now()

=> continuously creates new JobInstances for the same business snapshot
=> not a restart; can reprocess the entire input from scratch
```

**Fix:** use `JobExplorer`/`JobOperator` to inspect the exact instance/execution via supported workflows; restart only after checking status, checkpoints, liveness, and side effects. Use a single scheduler controller with idempotent launch keys/snapshot guards so multiple scheduler replicas never launch the same input simultaneously.

## 35. Time Considerations in Distributed Systems

Limits based on `System.currentTimeMillis()` between producer and worker are vulnerable to **clock skew**. A `createdAt` timestamp from a producer running 30 seconds fast makes a worker compute a negative age:

```text
producerTime = 12:00:30
workerTime   = 12:00:01
calculated age = -29 seconds
```

Never silently clamp negative age to 0 and keep retrying. For durable deadlines:

- Synchronize clocks (NTP/chrony) and monitor offset/skew.
- Use the database's `clock_timestamp()` for state transitions when the ledger relies on DB time.
- Use `System.nanoTime()` for elapsed durations **within the same process**.
- Never compare monotonic nanosecond clocks across two separate JVMs.
- Test clock jumps and NTP adjustments in policy unit tests.

**A job spanning multiple restarts needs a stable source-of-truth timestamp**; a JVM-local retry budget resets on crash unless persisted durably. Even so, deadlines do not replace idempotency and outcome reconciliation.

## 36. Metrics to Detect Unbounded Retries

| Proposed Metric | Type | Meaning |
| --- | --- | --- |
| `batch.operation.started` | Counter | Logical operations started |
| `batch.operation.succeeded` | Counter | Logical operations confirmed successful |
| `batch.operation.quarantined` | Counter | Work moved to quarantine |
| `batch.retry.attempts` | Counter | Actual retry attempts at the defined layer |
| `batch.retry.exhausted` | Counter | Logical retries that exhausted budget |
| `batch.retry.wait` | Timer | Backoff wait duration |
| `batch.operation.elapsed` | Timer | Total elapsed time to final outcome |
| `batch.retry.inflight` | Gauge | Active retry operations |
| `batch.work.oldest.pending.age` | Gauge | Age of oldest waiting operation |
| `batch.worker.active/queued/rejected` | Gauges/counters | Thread pool saturation |
| RabbitMQ `ready/unacked/redelivered` | Gauges/counters | Broker backlog/redelivery |
| Hikari `pending/active` | Gauges | DB pool pressure |
| `StepExecution.commitCount/rollbackCount` | Metadata | Batch transaction behavior |
| `batch.business.duplicate.suppressed` | Counter | Duplicates prevented by idempotency |

**All `batch.*` names are custom application metrics**, not automatically emitted by Spring Batch. Spring Batch 5.2 includes `spring.batch.job/step/item.read/item.process/chunk.write` timers; RabbitMQ, Hikari, and Micrometer/Actuator export their own metric names depending on version.

Attach **low-cardinality labels**: `flow=invoice`, `role=manager/worker`, `retry_stage=http/chunk/broker`, `error_class=timeout/rate_limited/permanent`. **Never attach `operationKey`/`jobExecutionId`/`messageId`/`invoiceId` to Prometheus labels**; keep those in sampled, data-protected structured logs and traces.

## 37. Separating Initial Attempts From Retry Attempts

A dashboard showing only `http_requests_total` cannot separate new business demand from retry amplification. Standard definitions:

```text
original_operations = new logical operations (unique keys)
actual_attempts     = actual network/DB calls sent downstream
retry_attempts      = actual_attempts - first_attempts (same scope)

retry_ratio =
    retry_attempts / (first_attempts + retry_attempts)
```

If an HTTP SDK retries under the hood, `RetryListener.onError` **will not see** those hidden calls. Instrument at the HTTP client/server boundary and attach operation identity in logs/traces for reconciliation.

**Never subtract two counters with mismatched scopes.** `first_attempts` might count per delivery while `actual_attempts` counts per HTTP call; poorly scoped metrics report bogus retry rates.

### 37.1. Code Example Counting Spring Retry Callback Errors

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.retry.RetryCallback;
import org.springframework.retry.RetryContext;
import org.springframework.retry.RetryListener;

public final class PartnerRetryMeter implements RetryListener {
    private final Counter callbackErrors;

    public PartnerRetryMeter(MeterRegistry meterRegistry) {
        callbackErrors = Counter.builder("batch.retry.callback.error")
                .tag("flow", "invoice")
                .tag("stage", "partner-http")
                .description("Failed Spring Retry callback invocations")
                .register(meterRegistry);
    }

    @Override
    public <T, E extends Throwable> void onError(
            RetryContext context,
            RetryCallback<T, E> callback,
            Throwable throwable) {
        callbackErrors.increment();
    }
}
```

Register it on the exact `RetryTemplate`:

```java
RetryTemplate template = PartnerRetryPolicy.build();
template.registerListener(new PartnerRetryMeter(meterRegistry));
```

`onError` counts **callback failures**, including the final failure—**not scheduled retries**, not hidden SDK outbound HTTP attempts, and it does not prove a side effect failed to commit. Pair it with separate metrics for per-attempt network calls and final outcomes.

## 38. Sample PromQL for Retry Amplification and Backlog

Assuming the application exports Prometheus counters `batch_retry_attempts_total` and `batch_operation_started_total`:

```promql
sum(rate(batch_retry_attempts_total{flow="invoice"}[5m]))
```

```promql
sum(rate(batch_retry_attempts_total{flow="invoice"}[5m]))
/
clamp_min(
  sum(rate(batch_operation_started_total{flow="invoice"}[5m])),
  1e-9
)
```

The second query gives **retries per original operation in the window**, not automatically "% retries." During periods when new arrivals drop while older work is retrying, the ratio can exceed 1, which is valid by definition. For **retry share of all attempts**, the denominator must be `original attempts + retry attempts` over the same scope and window.

Coordinated alerts:

```text
WARNING:
  retry_attempt_rate > baseline × threshold
  AND business_committed_rate does not rise proportionally

CRITICAL:
  oldest_pending_work_age > business SLA
  OR retry_exhausted/quarantine rising rapidly
  OR broker ready/unacked rising alongside pool pending
  OR retry storm while upstream returns sustained 429/503
```

**Never alert solely on `retry rate=0`**: when workers crash, zero new attempts occur. Combine `up`/liveness, oldest age, and committed throughput. Add metadata alerts for `JobExecution=STARTED` with zero progress beyond a workload-appropriate threshold.

## 39. Backoff Waits Must Be Measured Separately From Processing Time

A timer wrapping `RetryTemplate.execute` includes **HTTP/SQL call durations + backoff waits + listeners**; never label it pure backoff. To measure actual sleep wait, instrument the `Sleeper` or scheduler:

```text
T_operation =
    Σ attempt_durations
    + Σ actual_backoff_waits
    + queue/admission_waits
    + reconciliation/commit_time
```

For blocking backoffs, measure actual wait with the monotonic clock `System.nanoTime()` inside the same JVM. If sleep is interrupted, metrics must record the partial wait while **propagating interrupt/cancellation per contract**, never silently continuing to retry.

A histogram recording samples only on completion **cannot see** an item stuck for 3 hours. Add an **oldest pending age gauge** derived from durable work state and a clear no-data policy; "no samples" does not mean "zero delay."

## 40. Define SLOs to Judge Retry Success or Failure

A sound retry configuration must satisfy **all of these simultaneously**:

| SLO / Guardrail | Measurable Example | Rationale |
| --- | --- | --- |
| Business correctness | Missing keys = 0, duplicate effects = 0 | No lost or duplicated results |
| Retry upper bound | Attempts ≤ approved budget per logical operation | No infinite loops |
| Deadline | Completed/deferred/quarantined ≤ deadline | No unbounded runtime |
| Backpressure | Queue/in-flight bounded, zero OOMs | No unbounded accumulation |
| Downstream load | Peak attempt rate ≤ quota/approved envelope | Do not DDoS APIs/DB |
| Restartability | Valid `JobInstance`/`ExecutionContext` | Clean recovery |
| Recovery visibility | Quarantined work has owner, audit, alert | Nothing left forgotten |
| Latency | p95/p99 logical completion within business SLA | Real end-to-end time, not just sleep |

**Numeric thresholds are locked in only after load tests and downstream agreements.** An API capped at 100 req/s needs a very different budget from an internal database sustaining 10,000 records/s. The ultimate yardstick is **unique committed business outcomes**, not "requests ACKed."

## 41. Unit Test: Finite Retries and Backoff Vector

Policy tests should never sleep for real: inject a fake `Sleeper` to capture wait intervals in JUnit 5. This is a **Spring Retry unit test**, not a replacement for Spring Batch transaction integration tests:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

class BoundedRetryUnitTest {
    static class TemporaryFailure extends RuntimeException {}

    @Test
    void transientFailureHasFiniteAttemptsAndWaits() {
        List<Long> waits = new ArrayList<>();

        ExponentialBackOffPolicy backoff =
                new ExponentialBackOffPolicy();
        backoff.setInitialInterval(100);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(250);
        backoff.setSleeper(waits::add);

        RetryTemplate template = new RetryTemplate();
        template.setBackOffPolicy(backoff);
        template.setRetryPolicy(new SimpleRetryPolicy(
                4,
                Map.<Class<? extends Throwable>, Boolean>of(
                        TemporaryFailure.class, true),
                false,
                false));

        AtomicInteger calls = new AtomicInteger();
        TemporaryFailure ex = assertThrows(
                TemporaryFailure.class,
                () -> template.execute(context -> {
                    calls.incrementAndGet();
                    throw new TemporaryFailure();
                }));

        assertNotNull(ex);
        assertEquals(4, calls.get());
        assertEquals(List.of(100L, 200L, 250L), waits);
    }

    @Test
    void permanentErrorIsNotRetried() {
        RetryTemplate template = PartnerRetryPolicy.build();
        AtomicInteger calls = new AtomicInteger();

        assertThrows(IllegalArgumentException.class, () ->
                template.execute(context -> {
                    calls.incrementAndGet();
                    throw new IllegalArgumentException("invalid invoice");
                }));

        assertEquals(1, calls.get());
    }
}
```

`PartnerRetryPolicy.build()` is defined in Section 14, and the test class must import/match your real package. The test uses **deterministic `ExponentialBackOffPolicy`**, not `ExponentialRandomBackOffPolicy`; randomized policies must assert bounds/distributions rather than a rigid delay vector.

If a test hangs past the harness timeout, treat it as **FAIL**: an infinite retry loop can hang CI forever without a watchdog. Use `assertTimeoutPreemptively` or `Future.get(timeout)` **carefully around interrupts and thread-local transactions**; avoid testing Spring Batch transactions inside a thread where preemptive timeout leaves background work running.

## 42. Integration Test: Do Timeouts and Rollbacks Trigger Extra Retries?

A Spring Batch integration test needs:

1. A test `JobRepository` instance and a real or containerized database transaction manager.
2. An immutable input snapshot with logical operation keys.
3. A writer simulating a transient DB failure on the first attempt before succeeding.
4. Verification of `StepExecution` status/`rollbackCount`/`commitCount` and re-read reader state.
5. Actual SQL/HTTP attempt counters **at the real execution layer**, not only listeners.
6. Business target tables with unique constraints/idempotency.
7. Verification that exhausting retry limits leads to `FAILED`/quarantine per approved policy.
8. `JobOperator.restart` on the exact `JobInstance` when the failure case allows recovery.

**Crucially:** Spring Batch stateful retries and transaction rollbacks can re-invoke processors/writers differently from a local `RetryTemplate` loop. Never hardcode an arbitrary writer invocation count assumption when the framework manages chunk retries/skips/rollbacks; measure and verify against your running version's behavior.

### 42.1. What to Mock vs. What to Run Real?

| Test Level | Can Be Mocked | Must Be Real to Prove |
| --- | --- | --- |
| Unit retry policy | Exceptions, `Sleeper`, clock, client | Classification, max attempts, delay vector |
| Step integration | HTTP upstream, selected data fixtures | `JobRepository`, transaction manager, reader/writer semantics |
| DB deadlock test | Do not mock if claiming deadlock correctness | PostgreSQL/Testcontainers and real transactions |
| Broker retry | Fake business API | RabbitMQ queue/DLX/ACK/consumer container |
| Full distributed replay | Controlled clock faults/failure proxy | Manager/worker JVMs, broker, DB, shared repository |

H2/in-memory DBs can work for DAO unit tests, but **do not prove PostgreSQL's lock/MVCC/deadlock/serialization semantics**. Likewise, a mocked `SocketTimeoutException` does not prove whether a server committed an external POST.

## 43. Concurrency Test: Hundreds of Operations Failing Simultaneously

When only one item fails, fixed backoff looks fine. When 100 workers hit 503 together:

```text
T0: 100 original operations start within 50ms
T1: all receive 503
T2: fixed retry after 250ms -> 100 simultaneous attempts
T3: upstream still 503 -> another 100 attempts
```

Test design:

- Use a `CountDownLatch` or barrier to start simultaneously.
- Have a fake upstream return 503/429 for a short window, then 200.
- Record **server-observed request timestamps** in 100ms buckets.
- Compare **fixed**, **deterministic exponential**, and **randomized exponential** under identical worker counts, inputs, and quotas.
- Verify `maxAttempts`/deadline per logical operation with zero worker/task leaks.
- Measure p95/p99 completion, peak concurrent calls, and total outbound attempts.
- Reconcile business effects if the fake upstream simulates commit-before-timeout.

**Do not claim jitter always reduces total attempts**; jitter mainly spreads schedules, occasionally letting operations hit different recovery moments. What matters is **peak load, deadline success, and correctness**. Increasing pool size from 8 to 128 in the same test changes concurrency too, not just jitter policy.

### 43.1. Sample Measurement Table to Fill With Real Numbers

| Variant | Workers | Max Attempts | Backoff | Peak Attempts/100ms | Total Retries | P95 Logical Latency | Valid Unique Outcomes |
| --- | ---: | ---: | --- | --- | --- | --- | --- |
| A | 8 | 1 | No retry | Measure | Measure | Measure | PASS/FAIL |
| B | 8 | 4 | Fixed 250ms | Measure | Measure | Measure | PASS/FAIL |
| C | 8 | 4 | Exponential | Measure | Measure | Measure | PASS/FAIL |
| D | 8 | 4 | Exponential + jitter | Measure | Measure | Measure | PASS/FAIL |
| E | 32 | 4 | Exponential + jitter | Measure | Measure | Measure | PASS/FAIL |
| F | 128 | 4 | Exponential + jitter + quota | Measure | Measure | Measure | PASS/FAIL |

This table is an **evaluation template**, without real run data. Never fill in fabricated numbers and call it a benchmark. Record git SHA, Spring Batch/Spring Retry/broker versions, Pod CPU/memory, input snapshot, DB schema, HTTP timeouts, and jitter seed (if custom) for reproducibility.

## 44. Failure Injection: 24 Scenarios to Expose Unbounded Retries

Run in an **isolated staging/lab environment** with non-production data in broker/DB/test APIs. Every test must have a predefined timeout harness, attempt counter, and business reconciliation.

| # | Fault Injected | What to Verify | Passing Criteria |
| --- | --- | --- | --- |
| 1 | Transient failure once then success | Actual attempts/waits | Succeeds within budget |
| 2 | Persistent transient failure | Final outcome/max attempts | Exhausts budget; does not hang |
| 3 | Permanent validation error | Classification | Zero retries |
| 4 | HTTP 401 from invalid credentials | Auth error path | Fails clearly, no retry storm |
| 5 | HTTP 429 `Retry-After: 3` | Server-observed next attempt | Never retries early |
| 6 | HTTP-date in `Retry-After` | Timezone/clock skew | Accurate scheduling/deferral |
| 7 | HTTP 503 for 10 seconds | Retry waves/peak calls | Jitter and quota enforced |
| 8 | TCP connect timeout | Per-attempt timeout | Finite total duration |
| 9 | Socket read timeout after POST commit | Business side effects | No double effect |
| 10 | SQL deadlock | Transaction rollback/retry | Accurate output |
| 11 | PostgreSQL failover | Reconnect/`JobRepository` | Zero loss or bad replay |
| 12 | JDBC pool exhausted | Active/pending workers | No infinite queue or sleep |
| 13 | 128 workers failing simultaneously | Peak rate/concurrency | Stays within quota |
| 14 | Client HTTP SDK auto-retries | Low-level call counter | Total attempts known |
| 15 | RabbitMQ immediate `NACK/requeue` | Redelivery rate | Terminal DLQ reached |
| 16 | Schema-poison message | Fatal classification | Quarantined, no loop |
| 17 | Retry queue TTL/DLX cycle | Header/ledger attempts | Bounded then terminal |
| 18 | Worker crash before commit | Transaction & redelivery | No lost work |
| 19 | Worker crash after commit before ACK | Duplicate suppression | Single business outcome |
| 20 | Manager loses reply consumer | Pending replies/age | No blind republish |
| 21 | Remote partition worker times out yet still writes | Ownership/lease/fencing | No duplicate concurrent writers |
| 22 | Job restart after failure | `JobInstance`/`ExecutionContext` | Resumes cleanly, no fresh relaunch |
| 23 | 30-second worker clock skew | Deadline/age logic | No budget reset or bogus negative age |
| 24 | 6-hour soak across multiple `JobInstance`s | Memory/pending/queues/metrics | No leaks or runaway retries |

### 44.1. Cases Where Tests Must Explicitly Fail

- A logical operation exceeds total approved attempts.
- Retries continue past the business deadline without an explicit deferral policy.
- Permanent failures are retried repeatedly.
- Exhausted broker messages fail to land in **DLQ/ledger/quarantine** per contract.
- Retrying after commit causes duplicate external side effects.
- After a worker crash, `JobRepository` and outputs cannot be reconciled.
- Queue depth, heap, or DB pool pending grows without an upper bound.
- Zero committed progress occurs while the job still reports `COMPLETED` without auditing.

Never treat "slept long enough without crashing" as a pass when operators cannot determine the final outcome. **Time-bounded execution + business correctness** are two distinct assertion groups.

## 45. Runbook: Detecting a Retry Storm in a Running Job

**Scenario:** committed items/s drops from 30,000 to 200, HTTP 503s climb, RabbitMQ ready/unacked both rise, and all 24 worker Pods show low CPU with many threads in `TIMED_WAITING`.

### Step 1 — Identify the Exact Workload and Failure

Record `JobInstance`/`JobExecutionId`, step names, partition IDs from logs, deployment version, worker replicas, broker queues/vhost, database/API endpoints, and first failure timestamp. Classify errors as **transient, permanent, or unknown outcome**; never lump every `IOException` into "network down."

### Step 2 — Measure Retry Amplification and Committed Throughput

Correlate timelines:

```text
new logical operations/s
actual outbound attempts/s (HTTP/JDBC)
retry callback errors/s
successful business commits/s
broker ready/unacked/redelivered/s
worker active/queued/pending pool
oldest pending business age
```

If retries climb while successes sit near zero, scaling up Pods can **amplify the outage**. Also check circuit breaker/rate-limiter health and server `Retry-After` headers.

### Step 3 — Diagnose the Real Bottleneck

| Signal | Primary Hypothesis | Check Next |
| --- | --- | --- |
| High HTTP 429s, high attempts | Exceeding API quota | Rate limit/`Retry-After`/SDK hidden retries |
| Repeated HTTP 503s, high upstream CPU | Downstream overloaded | Circuit breaker, quota, recovery window |
| Rising DB deadlocks and rollbacks | Transaction contention | Queries/indexes/lock ordering/chunk size |
| High JDBC pending, worker threads sleeping | Pool starvation | Connection hold/backoff scope |
| High RabbitMQ redelivery rate | Transport requeue loop | Listener exceptions/DLX/recoverer |
| DLQ growing, main queue shrinking | Work quarantined | Ledger/replay owner; do not mark completed |
| High manager pending replies | Reply lag/correlation | Worker commit state, broker reply queue |
| Worker stops emitting logs/metrics | Pod dead or scrape broken | Liveness, `up`, and broker state |

### Step 4 — Throttle Retry Sources at Safe Boundaries

- Pause/throttle **new dispatches** where work intent is durably stored.
- Reduce worker concurrency or broker prefetch if downstream is saturated.
- Enable/tune **finite retry budgets, jitter, backoff, circuit breakers/rate quotas** per runbook.
- Never dump the entire DLQ back onto the main queue the moment a server recovers.
- Never ACK messages before original work commits or a durable retry handoff is confirmed.
- Never set skip/retry limits to `Integer.MAX_VALUE` or add `catch(Exception) {}` to "stabilize the job."

### Step 5 — Restore Downstream Capacity and Observe

Verify DB/API recovery with **bounded canary attempts** and safe operations rather than blasting full traffic to "test quickly." As you ramp dispatch back up, watch p95/p99 logical completion, committed throughput, pool waits, broker lag, and retry ratio.

### Step 6 — Recover Using `JobRepository` and Business Outcomes

Inspect failed/started/stopped steps, `ExecutionContext` checkpoints, broker deliveries, reply correlation, and **committed business outputs**. If an old worker could still be writing, do not reassign or republish until ownership/fencing and idempotency are verified. A manager timeout does not prove a worker failed to commit.

### Step 7 — Close the Incident Only When No Orphaned Work Remains

Reconcile expected vs. actual unique business keys, counts in `PENDING/CLAIMED/UNKNOWN/QUARANTINED`, duplicate external effects, and final `JobExecution` statuses. Record operations needing manual intervention, their owners, and deadlines. **Never close an incident just because attempts/s dropped to 0** if workers died or work remains stuck.

## 46. Runbook: Recovering From a System That Retried Too Many Times

If thousands of attempts have already occurred for the same operations, do not immediately reset counters and rerun. Follow this sequence:

1. **Freeze new work** for the affected snapshot/range while preserving durable messages and ledger rows.
2. Snapshot **business outcomes** from DB/providers keyed by stable operation keys.
3. Verify whether **worker/manager owners** are still running or properly fenced.
4. Classify operations into `SUCCEEDED`, `KNOWN_FAILED`, `UNKNOWN`, `QUARANTINED`.
5. For `UNKNOWN`, query downstream receipts/idempotency status before republishing.
6. For unexecuted eligible work, build **a controlled replay plan** with newly approved attempts/deadlines/quotas while preserving original audit history.
7. Run a small canary replay; compare expected vs. actual outcomes and broker/DB/resource metrics.
8. Ramp speed gradually while tracking retry amplification and business completions.

For payment/financial operations, **never run automated compensation while the external outcome is still unknown**. Technical debt from "unbounded retries" often hides an underlying data issue; remediation must include reconciliation, not just config tweaks.

## 47. Quick Decision Table: Retry, Fail, Defer, or Quarantine?

| Scenario | Appropriate Action | Guardrail |
| --- | --- | --- |
| First DB deadlock, clean rollback | Bounded retry | Backoff + transaction scope |
| Brief PostgreSQL primary failover | Bounded reconnect retry | Per-attempt timeout and `JobRepository` state |
| API returns `429 Retry-After: 60`, job SLA has 5s left | Defer or fail deliberately | Never call earlier than server requested |
| API returns 422 invalid payload | Quarantine/fail item | Do not retry unchanged bad data |
| Idempotent GET timeout | Retry if deadline permits | Max attempts and rate budget |
| POST payment timeout, no receipt | Reconcile/`UNKNOWN` | Stable idempotency key |
| Poison RabbitMQ message | Reject → DLQ per policy | Verify DLX/route, never drop |
| Worker crash before transaction commit | Valid redelivery/restart | Checkpoints & source semantics |
| Worker commits then loses ACK/reply | Idempotent replay after reconciliation | Zero duplicate side effects |
| Partition stays `STARTED` after heartbeat lost | Check liveness/owner first | Fencing, shared `JobRepository` |
| Broker backlog from 24 workers all retrying | Throttle admission/concurrency | Durable source, backpressure |
| Attempts budget exhausted, outcome unclear | Terminalize/`QUARANTINED`/`UNKNOWN` | Audit + manual owner |

**Failing fast** does not mean discarding data. It means **stopping wasted resource burn on futile attempts** and reporting true state for clean recovery.

## 48. Common Misconceptions

| Misconception | Why It Is Wrong | Replace With |
| --- | --- | --- |
| "Infinite retries will eventually beat transient errors" | Deadlines/quotas expire first; permanent errors never heal | Finite attempts + deadline |
| "`while(true)` catch-all makes jobs resilient" | Hides errors and skips checkpoints | Exception classification & fail |
| "`Thread.sleep` 30s bounds retries" | Delay is bounded, attempt count is still infinite | Retry budget + overall timeout |
| "Exponential backoff stops automatically" | A finite cap still loops forever | Max attempts/deadline |
| "Jitter prevents retry storms" | Only spreads timing; does not cap aggregate load | Global rate/in-flight budget |
| "HTTP SDK retry count equals Spring Batch's" | Layers multiply when nested | Instrument actual outbound calls |
| "Step `retryLimit` stops broker redeliveries" | Transport lifecycle is independent | Broker delivery-limit/DLQ/ledger |
| "`x-death` counts `basic.nack(requeue=true)`" | Header tracks dead-lettering semantics | Real testing; durable logical counter |
| "`defaultRequeueRejected=false` guarantees DLQ delivery" | Requires proper DLX/route/broker config | Verify DLQ delivery |
| "DLQ means the message was handled" | Work still lacks a business outcome | Quarantine owner/replay |
| "Rotating retry queue TTLs are enough" | Can form an infinite TTL-DLX loop | Max attempts/deadline |
| "Response timeout means POST did not commit" | Server may have applied the effect | Idempotency & reconciliation |
| "Idempotency allows infinite retries" | Still wastes resources and blows SLAs | Bound retries even when idempotent |
| "Enable retry on all exceptions to be safe" | Permanent errors never self-heal | Retry transient errors only |
| "Skipping all exceptions means completion" | Causes silent data loss | Business-approved skips only |
| "Counting `RetryListener.onError` is enough" | Misses hidden HTTP SDK retries | Low-level attempt metrics |
| "More workers fix outages" | Adds contention to saturated downstream | Scale by committed throughput |
| "A per-Pod `Semaphore` is a global limit" | Multiplies by replica count | Shared quota/per-replica budget |
| "Sleeping threads use no CPU so they are harmless" | Still pin slots/memory/connections | Delayed retry + headroom |
| "Unbounded queues absorb any burst" | Storage/memory/SLAs are finite | Bounded admission |
| "Resetting attempts on restart is safe retrying" | Total lifetime attempts stay unbounded | Durable attempt ledger |
| "New `JobParameters` is a restart" | Creates a separate `JobInstance` | Restart exact identity |
| "Manager timeout = worker definitely died" | Reply may have been lost after commit | Ownership & business reconcile |
| "Fix orphaned `STARTED` by editing `BATCH_*` tables directly" | Risks concurrent owners and corrupted metadata | Recovery runbook + fencing |
| "Retry rate dropping to 0 means outage is over" | Workers may all be dead | Oldest pending age + committed output |
| "One DB transaction covers external API side effects" | External systems sit outside the DB transaction | Outbox/idempotency/compensation |
| "No exception means the operation succeeded" | Exceptions may be swallowed, silently dropping work | Reconciliation keys and statuses |
| "Raising timeouts infinitely helps jobs finish" | Can hang forever and slow recovery | Budgets aligned to business SLAs |

## 49. Self-Check Questions

**Q1.** Why is calling an API inside `while(true)` with `Thread.sleep(10_000)` in `catch` still an unbounded retry?

**Answer:** Each delay is finite, but total attempts and elapsed time **have no stopping point**; the worker can pin a slot forever and block Spring Batch from completing the chunk.

**Q2.** With `RetryTemplate` set to `maxAttempts=4`, at most how many retries happen after the initial attempt?

**Answer:** At most 3 retries within one `RetryTemplate.execute`, assuming a retryable exception and no nested retry layer.

**Q3.** An HTTP SDK retries 3 attempts, a Spring Retry wrapper retries 4 attempts, and the broker redelivers endlessly. Is there an upper bound on total outbound attempts?

**Answer:** No. The first two layers can produce up to 12 attempts per broker delivery under nesting, while unlimited broker deliveries leave total attempts unbounded.

**Q4.** Should an HTTP 422 due to a schema-invalid payload be retried with exponential backoff until the server accepts it?

**Answer:** Not by default. The payload will not fix itself by waiting; fail or quarantine it to repair or route through invalid-data handling.

**Q5.** Does an HTTP POST timeout prove the provider did not process the payment?

**Answer:** No. The server may have committed while the response was lost. Use a stable idempotency key and/or query business outcome before retrying.

**Q6.** Why can `NACK(requeue=true)` on a poison message trigger a retry storm?

**Answer:** The broker can immediately redeliver the deterministically invalid message over and over; every delivery occupies a consumer slot and generates traffic without fixing the payload.

**Q7.** If a listener sets `defaultRequeueRejected=false` but the queue has no DLX configured, is the message guaranteed to go to a DLQ?

**Answer:** No. The broker may drop the message. Configure DLX/routing explicitly and test actual DLQ contents.

**Q8.** Is the `x-death` header a reliable counter for every RabbitMQ `basic.nack(requeue=true)`?

**Answer:** No. It reflects dead-lettering events; bounding logical attempts across all deliveries and restarts requires a dedicated counter or a broker policy with explicit semantics.

**Q9.** An operation is replayed after a worker restart and `RetryTemplate` builds a fresh context. Can local `maxAttempts` alone bound lifetime total attempts?

**Answer:** No. Local context vanishes across crashes. Use a durable operation ledger/deadline or an appropriately scoped transport policy.

**Q10.** A remote chunking manager receives no reply after 30 seconds. Should it resend the chunk immediately?

**Answer:** Not unconditionally. The worker may have committed already. Inspect broker/worker/business outcomes, correlation, and idempotency before deciding.

**Q11.** A remote partition worker stops sending heartbeats while its process is still running DB transactions. What is the risk of reassigning immediately?

**Answer:** Two owners processing the same partition, causing lock contention or duplicate writes. You need liveness/ownership/fencing and idempotent effects.

**Q12.** HTTP 429 returns `Retry-After: 60`, yet the job SLA only has 5 seconds left. Should you retry after 5 seconds to "make the deadline"?

**Answer:** No. Defer or fail cleanly or follow the business contract instead of violating server hints by calling early.

**Q13.** 20 threads are sleeping in backoff, CPU is very low, and Hikari pending is climbing. Can you conclude the machine is idle and increase concurrency?

**Answer:** No. Threads/pool slots may still be pinned; inspect DB transaction scopes, queue age, memory, and committed throughput.

**Q14.** `RetryListener.onError` increments by 100 while the HTTP server receives 400 requests. Why might they differ?

**Answer:** An HTTP SDK or nested retry layers inside the callback may issue multiple real calls; measure at the network boundary rather than assuming listener counts equal total retries.

**Q15.** Should a processor return `null` whenever retries exhaust so the job finishes `COMPLETED`?

**Answer:** Only when **filtering/skipping under a real business contract**. If `null` silently drops an unprocessed invoice or payment without reporting, that is silent data loss.

**Q16.** Does resetting `attempts=0` on every job restart preserve a retry upper bound?

**Answer:** No. It can loop infinitely across executions; attempts and deadlines must persist durably by logical operation identity.

**Q17.** Queue ready=0 and retry attempts/s=0, yet 5,000 operations remain `UNKNOWN`. Can you close the incident?

**Answer:** No. Reconcile `UNKNOWN` against downstream and establish terminal outcomes/quarantine ownership; zero activity in metrics may simply mean workers crashed.

**Q18.** Why must you verify the exact `JobInstance` when recovering from a retry storm?

**Answer:** Launching with new identifying parameters reprocesses the entire input as a brand-new job instead of resuming from checkpoints, risking duplicate business effects.

**Q19.** Does jitter limit total attempts if an API stays down for a week?

**Answer:** No. It only shifts timing; you still need finite attempts, elapsed deadlines, rate budgets, quarantine, or bounded deferred-retry policies.

**Q20.** Which criteria prove the unbounded-retry anti-pattern has been eliminated?

**Answer:** Every retry layer has a bound and owner; broker redelivery and `JobInstance` recovery have terminal states; no unbounded queue/memory/pool growth occurs; business output is complete/accurate; and timeouts/crashes create zero duplicate committed effects.

## 50. Pre-Production Checklist to Eliminate Unbounded Retries

- [ ] Inventory every layer capable of retrying: HTTP SDK, SQL client, `RetryTemplate`, Spring Batch chunk, RabbitMQ, manager, scheduler.
- [ ] Assign a stable **logical operation key** across retries, deliveries, restarts, and manual replays.
- [ ] Classify only specific transient errors as retryable; never auto-retry permanent/config/validation errors.
- [ ] Set finite `maxAttempts` per retry context and verify actual low-level call counts.
- [ ] Enforce an **overall logical deadline**/elapsed budget, not just a delay interval cap.
- [ ] Set finite connect/read/request/DB statement timeouts compatible with shutdown grace periods.
- [ ] Use capped backoff with jitter to avoid synchronized retry waves.
- [ ] Honor `Retry-After` (delta-seconds and HTTP-date) and upstream quotas.
- [ ] Enforce aggregate concurrency/rate budgets across **all worker replicas**, not just per JVM.
- [ ] Bound executor queues, broker prefetch, and pending remote chunk requests.
- [ ] Never sleep indefinitely while holding threads, DB locks, or connections in processors or writers.
- [ ] Route retry exhaustion to `FAILED`/defer/quarantine per business contract, never silently drop.
- [ ] Test RabbitMQ `NACK/requeue`, DLX/TTL/retry queues, and delivery limits to confirm terminal states.
- [ ] Do not misuse `x-death` or redelivery flags as a global attempt counter.
- [ ] Design a durable attempt/deadline ledger if bounds must hold across process crashes.
- [ ] Reconcile `UNKNOWN` outcomes before replaying external side effects.
- [ ] Prevent duplicate side effects with idempotency keys, DB unique constraints, or conditional updates.
- [ ] Restart the exact `JobInstance`/`ExecutionContext` with clear manager/worker ownership and fencing.
- [ ] Verify reader/writer thread safety under multi-threaded or partitioned execution.
- [ ] Test transient, permanent, and ambiguous errors as well as retry exhaustion.
- [ ] Test 1/8/32/128 concurrent operations with fixed, exponential, and jittered backoff under retry waves.
- [ ] Test PostgreSQL deadlocks, RabbitMQ redeliveries, and commit-before-ACK/reply races.
- [ ] Test worker/manager crashes, broker outages, database failovers, and no-data metric conditions.
- [ ] Monitor original vs. actual attempts, retry errors, exhaustions, backlog, oldest age, and committed throughput.
- [ ] Keep metric tags low-cardinality; put operation IDs in structured logs and traces.
- [ ] Maintain runbooks for pausing admission, rollback policies, DLQ quarantine, controlled replay, and auditing.
- [ ] Accept releases based on **unique committed business outcomes**, not merely `COMPLETED` status or ACK counts.

## 51. References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): retryable exceptions in fault-tolerant chunk processing.
- [Spring Batch 5.2 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): `retry`, `noRetry`, `retryLimit`, `skipLimit`, `backOffPolicy`.
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html): stateful retry, rollback, transaction/chunk recovery.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, local/remote partitioning, and remote chunking.
- [Spring Batch 5.2 — Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `JobInstance`/`ExecutionContext` and reader restarts.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, and operational recovery.
- [Spring Retry 2.x — RetryTemplate](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/support/RetryTemplate.html): retry context, callbacks, listeners.
- [Spring Retry 2.x — SimpleRetryPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html): bounded attempts and exception classification.
- [Spring Retry 2.x — ExponentialBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): exponential backoff, cap, `Sleeper`.
- [Spring Retry 2.x — ExponentialRandomBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialRandomBackOffPolicy.html): randomized multiplier and concurrency behavior.
- [Spring Retry 2.x — TimeoutRetryPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/TimeoutRetryPolicy.html): time-based retry policy semantics.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): consumer/listener retry advice, recoverers, requeue, and error handling.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, at-least-once redelivery, publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX/DLQ routing and dead-letter behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits and poison-message handling.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL and delayed retry caveats.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounded unacked window.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for durable claims.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): `ON CONFLICT` and idempotent DB writes.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): attempt/error counters.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): elapsed time and distribution metrics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram aggregation and p95/p99.
- [HTTP Semantics RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after): delta-seconds, HTTP-date, and server retry hints.

**Key takeaway:** **Unbounded retries** turn a transient fault into a prolonged outage, wasted resources, and duplicate-write risk. In distributed Spring Batch, you must account for **retries across HTTP/DB clients, chunk steps, broker redeliveries, manager/worker recovery, and `JobInstance` restarts**. The safe alternative combines **error classification, finite attempts + deadlines, backoff/jitter/`Retry-After`, global rate/concurrency budgets, durable work intent, terminal failure/quarantine, idempotency, and reconciliation**. A compliant policy not only stops retrying on time, but ensures **every logical business operation has an inspectable state, loses no data, duplicates no side effects, and restarts cleanly from checkpoints on recovery**.
