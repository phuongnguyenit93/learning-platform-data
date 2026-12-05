# Retrying Remote Calls in Spring Batch: Safe, Bounded, and Measurable

When a Spring Batch job calls an **HTTP API, RPC, gRPC, or external service**, an error does not always mean a permanent failure. A connection may reset, or the service may return `503 Service Unavailable` or `429 Too Many Requests` and then recover after a few seconds. **Retrying remote calls** allows re-attempting a temporarily failed operation, but doing so without control can cause **duplicate writes**, retry storms, overly long transactions, downstream service overload, or missed batch windows.

This lesson belongs to the **Retry** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The focus is on retrying remote calls in a **Spring Batch 5.x chunk-oriented step**, while explaining how this behaves when steps are scaled via multi-threaded steps, parallel steps, partitioning, or remote chunking. The goal is not merely making a request succeed, but ensuring **business correctness, thread safety, restartability, and measurable resource limits**.

## 1. What Problem Does Remote Call Retry Solve?

Suppose a nightly job processes 500,000 orders and queries a fraud-scoring service:

```text
ItemReader -> ItemProcessor -> HTTP /risk/score -> ItemWriter
                                 |
                            timeout / 503 / 429
```

If the job stops due to a brief `503`, the batch window may be wasted. Retrying a few times with backoff handles transient glitches without re-running the entire job.

However, three questions must be answered **before enabling retry**:

1. **Is the error likely to resolve on its own?** A `503` or connection reset is usually worth retrying; invalid JSON or a `400` from bad data is usually not.
2. **If the service actually processed the request, is calling it again safe?** A timeout after the server committed is a classic case: the client sees an error, yet the side effect already happened.
3. **Are there enough time and resources to retry?** Dozens of workers retrying at high frequency can violate SLAs and further overload an already degraded service.

Retry is **one part of fault-tolerant design**, not a guarantee of success or a substitute for validation, circuit breakers, rate limiting, and idempotency.

## 2. Distinguishing Retry, Skip, Restart, and Replay

| Mechanism | Where It Happens | When to Use | Key Considerations |
| --- | --- | --- | --- |
| **Retry** | Re-attempts a failing read/process/write operation | Short-lived recoverable errors | Bound attempts and backoff; request may already have caused side effects |
| **Skip** | Bypasses an item per an allowed fault policy | Permanently bad item where business rules allow continuing | Must not silently drop financial or critical transactions |
| **Restart** | Re-launches a `JobInstance` from metadata/checkpoint | Job/step has stopped or failed | Not equivalent to replaying every request in the exact prior order |
| **Message redelivery** | Broker redelivers a message | Worker did not ACK or transport failed | Can occur **outside** the step's retry policy |
| **Business reprocess** | Re-runs previously processed data on demand | Rule fix, backfill, historical adjustment | Must version results and select `JobParameters` explicitly |

For remote calls in an `ItemProcessor` of a chunk step, `retryLimit` governs retries within the step scope. With **remote chunking**, a `ChunkRequest` may also be redelivered by the broker after the worker has already committed. **Do not treat these two mechanisms as the same retry counter.**

## 3. Error Classification: Only Retry Transient Failures

A sound strategy starts with an **error taxonomy** and the remote service contract. The rules below are initial guidelines, not an immutable mapping for every API.

| Signal | Typically Sensible Handling | Why |
| --- | --- | --- |
| Connection reset, connect timeout, read timeout | May retry with a limit | Temporary network failure; however, request outcome **may be indeterminate** |
| `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` | Typically retry with backoff | Temporary gateway/backend failure |
| `500 Internal Server Error` | Retry selectively | May be transient or a logic bug / side effect already occurred |
| `429 Too Many Requests` | Retry honoring `Retry-After` if permitted | Must respect shared quota; do not retry immediately |
| `408 Request Timeout` | May retry if safe | Server/gateway timeout; business outcome may still be ambiguous |
| `400`, `422` due to invalid payload | Typically **do not** retry | Bad data does not fix itself |
| `401`/`403` | Typically fail and investigate auth/config | May refresh token via a dedicated mechanism, not loop requests endlessly |
| `404` | Depends on business domain | Unsynced resource may be eventual consistency; invalid ID is a permanent error |
| `409 Conflict` | Depends on contract | Could be a busy state or an immutable conflict |
| `501 Not Implemented` | Typically do not retry | Calling an unsupported API |
| TLS trust/certificate error, JSON schema mismatch | Do not retry blindly | Requires fixing configuration/contract |
| API returns `200` with a business error | Classify by **business error code** | HTTP success does not guarantee business success |

**Do not retry on every `Exception`.** A `NullPointerException` or `IllegalArgumentException` from a programming bug or data mapping error will not heal itself by waiting another 500 ms.

A convenient pattern is mapping remote errors to two explicit exception groups:

- `RemoteTransientException`: eligible for retry under the designed policy.
- `RemotePermanentException`: permanent failure for the current item/request; must fail or skip according to business rules.

Exception messages should preserve the **HTTP status, business error code, request correlation, and root cause**, while avoiding exposing tokens/PII or full payloads.

## 4. Where to Place Retry: Spring Batch Step or HTTP Client?

Multiple layers can perform retries:

```mermaid
flowchart LR
    A["Spring Batch fault-tolerant step"] --> B["ItemProcessor / ItemWriter"]
    B --> C["HTTP client or RPC client"]
    C --> D["Gateway / load balancer"]
    D --> E["Remote service"]
    E --> F["DB / target system"]
    A -.-> R["Retry per item/chunk"]
    C -.-> H["Client may auto-retry"]
    D -.-> G["Gateway may auto-retry"]
```

If the step retries three times, the HTTP client retries three times inside each attempt, and the gateway also retries twice, the **actual number of requests can be much higher** than three. In an idealized scenario where all three independent layers hit their maximum retries, total requests can reach:

\[
A_{\mathrm{effective}}\le A_{\mathrm{step}}\times
A_{\mathrm{client}}\times A_{\mathrm{gateway}}
\]

For example, `3 × 3 × 2 = 18` times the server could see the same operation, before even counting broker redelivery or restarts.

**Practical rule:** Choose a single **primary retry-owning layer** for the business operation, understand hidden retries in other layers, and budget total time/attempts. For remote calls inside a Spring Batch processor, configuring retry at the fault-tolerant step is usually clearest for lifecycle, counters, and limits. The HTTP client should still enforce **connect/read timeouts** and status handling; do not leave extra retry loops enabled by default.

There are cases where client-level retry is needed (e.g., a one-time token refresh or connect retry before the request is sent), but its behavior and interaction with the step must be explicitly defined.

## 5. Spring Batch 5.x: Configuring Retry for ItemProcessor

Below is a **chunk-oriented step** template running on Java 17 with Spring Batch 5.x. `ItemProcessor` calls a remote API and can throw `RemoteTransientException` for retryable failures.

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
public class RemoteCallRetryBatchConfig {

    @Bean
    public ExponentialBackOffPolicy remoteBackOffPolicy() {
        ExponentialBackOffPolicy policy = new ExponentialBackOffPolicy();
        policy.setInitialInterval(250L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(2_000L);
        return policy;
    }

    @Bean
    public Step scoreOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Order> orderReader,
            ItemProcessor<Order, ScoredOrder> riskProcessor,
            ItemWriter<ScoredOrder> scoreWriter,
            ExponentialBackOffPolicy remoteBackOffPolicy) {

        return new StepBuilder("scoreOrdersStep", jobRepository)
                .<Order, ScoredOrder>chunk(100, transactionManager)
                .reader(orderReader)
                .processor(riskProcessor)
                .writer(scoreWriter)
                .faultTolerant()
                .retry(RemoteTransientException.class)
                .retryLimit(3)
                .backOffPolicy(remoteBackOffPolicy)
                .build();
    }
}
```

**Practical meaning:**

- `faultTolerant()` switches the step to a configuration supporting policy-driven retry/skip.
- `retry(RemoteTransientException.class)` specifies the **exception type** allowed to retry. Other exceptions are not retried by default.
- `retryLimit(3)` sets **at most three attempts** for the retried operation, **including the initial attempt**; this is not "three retries after the first failure."
- `backOffPolicy(...)` introduces a pause before retrying, avoiding hammering the remote service continuously.
- `chunk(100, transactionManager)` defines the step's commit interval. **Chunk size does not equal retry limit.**
- `ItemReader`, processor, and writer are application-defined business beans; the sample configuration will not run standalone without those beans and a `JobRepository`.

With an initial backoff of 250 ms, multiplier 2, and three attempts, the illustrative waits before the second and third attempts would be **250 ms + 500 ms**, assuming no other policy intervenes. Verify actual retry/backoff policy behavior when using a custom `RetryPolicy` or upgrading versions.

**Warning:** `retryLimit` applies according to Spring Batch's retry semantics for fault-tolerant operations; actual HTTP call counts also depend on rollbacks, retry state, client/gateway retries, and restarts. To know accurately, measure requests at the client and service, not just by reading configuration properties.

## 6. Writing a Processor That Maps HTTP Statuses to the Right Exception Types

Example calling a REST endpoint to risk-score orders. This is a **POST that can cause side effects**, so it uses a stable idempotency key; in production, the remote service must **actually implement idempotency semantics** for that key.

```java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

record Order(long id, long version, BigDecimal amount) {}
record ScoreRequest(long orderId, BigDecimal amount) {}
record ScoreResponse(int score) {}
record ScoredOrder(long orderId, int score) {}

class RemoteTransientException extends RuntimeException {
    RemoteTransientException(String message, Throwable cause) {
        super(message, cause);
    }
    RemoteTransientException(String message) {
        super(message);
    }
}

class RemotePermanentException extends RuntimeException {
    RemotePermanentException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class RiskScoringProcessor
        implements ItemProcessor<Order, ScoredOrder> {

    private final RestClient client;

    public RiskScoringProcessor(RestClient client) {
        this.client = client;
    }

    @Override
    public ScoredOrder process(Order order) {
        String operationId =
                "risk-score:" + order.id() + ":v" + order.version();

        try {
            ScoreResponse response = client.post()
                    .uri("/v1/risk-score")
                    .header("Idempotency-Key", operationId)
                    .body(new ScoreRequest(order.id(), order.amount()))
                    .retrieve()
                    .body(ScoreResponse.class);

            if (response == null || response.score() < 0
                    || response.score() > 100) {
                throw new RemotePermanentException(
                    "Invalid score response for order " + order.id(),
                    null);
            }
            return new ScoredOrder(order.id(), response.score());

        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 408 || status == 429
                    || status == 500 || status == 502
                    || status == 503 || status == 504) {
                throw new RemoteTransientException(
                    "Risk API temporary HTTP " + status, ex);
            }
            throw new RemotePermanentException(
                    "Risk API non-retryable HTTP " + status, ex);

        } catch (ResourceAccessException ex) {
            throw new RemoteTransientException(
                    "Risk API transport failure", ex);
        }
    }
}
```

Assumptions and caveats of the example:

1. Uses `RestClient` from Spring Framework 6.1+; the project must configure the `RestClient` bean with base URL, connect timeout, response/read timeout, TLS, and appropriate connection pooling.
2. `ScoreRequest`/`ScoreResponse` are illustrative DTOs, only valid when the API has a matching contract; use the service's real schema and rule version.
3. Retryable HTTP statuses are a **design decision specific to this service**. For a non-recoverable `500` or a recoverable `409`, adjust the mapping based on the contract.
4. Do not log access tokens, payloads containing customer data, or sensitive response bodies.
5. The idempotency key is based on **business operation + version**, remaining unchanged across retries or restarts of the same operation. The server must persist/query prior results or reject duplicate writes by key; merely adding an HTTP header on the client **does not guarantee** idempotency.

The pattern above catches client-observed timeouts via `ResourceAccessException`. A timeout **does not prove** the request never reached the server; you must use a key or reconciliation mechanism to call safely again.

### What If the Remote Endpoint Is a Read-Only GET?

For a genuinely read-only GET with no side effects and the same data version, retry is usually simpler. Even so, verify that the API has no hidden side effects, check caching/data snapshot semantics, and respect rate limits. You should not assume every GET method request is safe in an arbitrary system.

## 7. Timeouts Must Be Designed Before Retries

Without a finite timeout, a single request can hang too long; the retry policy **never even gets a chance** to execute.

Illustrative `RestClient` configuration using a Spring Framework request factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.client.RestClient;
import org.springframework.http.client.SimpleClientHttpRequestFactory;

@Bean
public RestClient riskRestClient() {
    SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();
    requestFactory.setConnectTimeout(1_000); // 1 second
    requestFactory.setReadTimeout(3_000);    // 3 seconds

    return RestClient.builder()
            .baseUrl("https://risk-service.internal")
            .requestFactory(requestFactory)
            .build();
}
```

This is an illustrative configuration for a simple client. Under heavy load, evaluate a request factory with proper connection pooling, DNS, proxy, TLS, idle timeout, and connection reuse. The `connectTimeout` and `readTimeout` parameters do not guarantee a **total deadline** for every phase of a request (e.g., waiting on a connection pool or DNS lookup, depending on the client).

Assuming each attempt takes roughly three seconds at most in the HTTP phase plus 250 + 500 ms backoff, the duration of a single item failing after three attempts can be close to **9.75 seconds**, before counting connection acquisition, queuing, broker, or other overhead:

\[
T_{\mathrm{item}}\approx
3\times3\text{ s}+0.25\text{ s}+0.5\text{ s}=9.75\text{ s}
\]

If a chunk of 100 items is processed **sequentially** and many items fail back-to-back, the chunk can hold a transaction open for an extremely long time. Consider job/SLA deadlines, chunk size, early-abort policies, and quotas on the target service.

**Never default to unbounded retries** for remote calls, because a 20-minute outage can exhaust the job's batch window and overload the downstream service.

## 8. Exponential Backoff, Jitter, and Retry-After

Backoff avoids sending requests immediately while the remote service is recovering.

With initial delay `d_0`, multiplier `m`, and max delay `d_max`, one form of exponential backoff is:

\[
d_n=\min(d_{\max}, d_0 m^{n-1})
\]

For example, `d_0=250` ms, `m=2`, `d_max=2,000` ms: wait intervals are roughly 250, 500, 1,000, 2,000, 2,000 ms before their respective retries if the budget permits.

**Jitter** prevents workers from retrying in lockstep at the exact same instant. When hundreds of items receive `503` together, exponential backoff **without jitter** can still produce a synchronized wave of requests. You can use a backoff policy with randomization supported by your Spring Retry version or apply a tested jitter strategy instead of having all workers follow the exact same cadence.

### Retry-After Is Not Honored Automatically

For `429`/`503`, the server may send:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

The `Retry-After` header can be a **number of seconds** or an **HTTP-date**. The code in section 6 only maps statuses to exceptions; `ExponentialBackOffPolicy` in section 5 **does not read this header automatically**. If the remote service contract requires honoring `Retry-After`, design an interceptor/policy that retains the header info and delays appropriately, or re-schedule the item instead of blocking a thread for too long.

If the server asks to wait 60 seconds and the SLA/chunk transaction cannot tolerate it, the right action may be to **fail in a controlled manner and retry the job later**, rather than keeping all workers sleeping for 60 seconds. In particular, you need a **shared rate limiter** across multiple workers when quotas apply application-wide or tenant-wide.

## 9. Retry Storms in Multi-Threaded Steps or Partitioning

A retry configuration that looks modest on one thread can amplify load as the number of partitions/workers grows.

Suppose:

- There are **20 worker threads** processing items concurrently.
- Each item calls the remote API, up to **3 attempts**.
- The service returns `503` for all requests over a period of time.
- Retries have no jitter and workers encounter errors at the same time.

In a single failure burst, 20 workers can generate up to **60 request attempts**, not counting HTTP client/gateway retries, broker redelivery, or restarts. If each request waits nearly 3 seconds, workers can hold threads, connections, and transaction slots for a very long time.

Mitigations:

| Mitigation | Effect | Condition |
| --- | --- | --- |
| Concurrency limit | Prevents too many in-flight requests | Semaphore/bulkhead per service or tenant |
| Rate limiter | Respects req/s quota | Must aggregate across multiple JVMs if quota is global |
| Exponential backoff + jitter | Desynchronizes retries | Cap max delay/attempts |
| Circuit breaker | Stops trying immediately when error rate is high | Must distinguish brief blips from prolonged outages |
| Finite timeouts | Frees threads/connections when service is unresponsive | Measure actual P95/P99 latency |
| Queue/backpressure | Absorbs bounded spikes | Do not allow unbounded backlogs; enforce queue age SLA |
| Fail-fast/batch abort | Stops hammering a downed service | Requires post-incident recovery mechanism |

**Do not increase both thread count and retryLimit at the same time** while debugging an incident. Measurements will obscure which variable increased load, and the error rate may worsen.

## 10. Capacity Modeling: How Much Capacity Do Retries Consume?

If each attempt fails independently with probability `p` and the total attempt cap is `A`, the expected number of attempts in a simple model is:

\[
E[\mathrm{attempts}]=
\sum_{i=0}^{A-1}p^i
=\frac{1-p^A}{1-p}\quad(p\ne1)
\]

For example, `A=3`, `p=0.1`:

\[
E[\mathrm{attempts}]=1+0.1+0.01=1.11
\]

That means an average of 1.11 HTTP requests per item, roughly an 11% increase in request volume. However, during a service outage, failures are **correlated** and `p` can approach 1; load becomes nearly **three attempts per item**, plus backoff and timeouts. The formula above does not model correlated outages or timeouts with indeterminate outcomes.

When healthy, if a worker calls an API with average latency `L` seconds and each thread has only one in-flight request, the ideal throughput at `C` concurrent requests is:

\[
R_{\mathrm{ideal}}\approx\frac{C}{L}
\]

With `C=20` and `L=0.4` seconds, ideal throughput is about 50 requests/second. If the quota is 40 req/s, you must cap rate/concurrency; retries also push actual requests higher than completed items.

### Capacity Within a Batch Window

A job has 1,200,000 items with a 15-minute SLA:

\[
R_{\mathrm{business}}=
\frac{1{,}200{,}000}{15\times60}
\approx1{,}333\text{ items/second}
\]

At an average of 1.11 attempts/item, the API must serve at least roughly:

\[
R_{\mathrm{API}}\approx1{,}333\times1.11
\approx1{,}480\text{ requests/second}
\]

This excludes startup, reprocessing, service latency tails, and other jobs. If the API quota is only 1,000 requests/second, raising concurrency will not meet the SLA; you need a batch endpoint, fewer calls per item, caching, or a negotiated quota increase.

## 11. Retrying in Processor vs. Retrying in Writer

Where the remote API is called directly affects chunk semantics and side-effect boundaries.

| Remote Call Location | Example | Primary Risk |
| --- | --- | --- |
| `ItemReader` | Reading a paginated API | Retries must preserve cursor/page without skipping or dropping items |
| `ItemProcessor` | Fraud scoring, enrichment | Re-calling the same item, cache/side effects, open transaction |
| `ItemWriter` | Sending results to an API, writing target DB | Batch/partial success, duplicate side effects, response timeout |
| Tasklet step | Syncing a remote resource | Retry policy is application-defined; does not inherently have fault-tolerant chunk semantics |
| Remote chunking worker | Processor/writer receives `ChunkRequest` | Besides business retries, there is broker redelivery/lost replies |
| Remote partition worker | Reader/processor/writer inside partition `StepExecution` | In-step retries plus per-partition restarts |

**For the processor:** Keep operations as **pure transformations** as possible. If the remote call is a POST with side effects, idempotency is mandatory because chunk rollbacks can re-invoke the processor. Spring Batch optimizes/caches processor outputs in certain fault-tolerant chunk scenarios, but **you must never treat this cache as a substitute for idempotency across restarts**.

**For the writer:** If you send 100 items to a batch API, the server might write 60 and then time out. Resending all 100 risks duplicating 60 items. You need:

- True **all-or-nothing** semantics on the remote service, or
- Idempotency **per item/business operation**, or
- A status query API by operation ID to distinguish what committed, or
- Controlled compensating transactions.

Do not assume HTTP status `500` means 0 records were written. The remote service could fail **after** committing.

## 12. Stateful Retry, Transactions, and Why Chunks Can Reprocess

Spring Batch fault-tolerant chunk processing uses a retry mechanism tied to the chunk/transaction lifecycle. When an error requires a rollback, the framework may have to re-read/re-evaluate items/chunks according to policy. Details of retry state depend on the reader, processor, writer, and transaction manager.

A general diagram:

```mermaid
flowchart TD
    A["Start chunk and transaction"] --> B["Reader -> Processor -> remote call"]
    B --> C{"Remote call succeeded?"}
    C -->|"Yes"| D["ItemWriter writes chunk"]
    D --> E{"Commit succeeded?"}
    E -->|"Yes"| F["Update checkpoint/counters"]
    E -->|"No"| G["Rollback / evaluate retry"]
    C -->|"No"| H{"Retryable error and attempts left?"}
    H -->|"Yes"| I["Backoff"]
    I --> B
    H -->|"No"| J["Fail or skip per policy"]
    G --> J
```

The diagram shows the **logical decision flow**, not an exact trace of every transaction Spring Batch opens. In practice, rollbacks, re-reads, or item reprocessing may occur according to fault-tolerant semantics; do not write logic that depends on the exact number of times `process()` will be called.

### Chunk Transactions and Remote Calls

A chunk step opens a transaction at configured boundaries; remote HTTP calls generally **do not participate in the same ACID transaction** as the business database or `JobRepository`. When remote calls are slow:

- Threads can be held for a long time.
- Database transactions or resources can stay open longer (depending on transaction manager/reader/writer).
- Locks, connections, and timeouts can increase.
- Local DB rollback **cannot undo** side effects that already occurred on the remote API.

If remote calls routinely take several seconds and the chunk item count is large, consider splitting into **ingest → enrich → write**, using staging/outbox, remote chunking with bounded worker concurrency, or async orchestration by business state. However, these approaches add complexity and must be verified end-to-end.

## 13. Idempotency: A Mandatory Safeguard for Remote Writes

**Idempotency** means executing the same **business operation** again does not duplicate the final result. For remote calls with side effects, this is the most important requirement for safe retry/restart.

### Properly Scoped Idempotency Keys

A good key must:

- Be stable for the **same operation** across retries, restarts, and broker redeliveries.
- Distinguish genuinely different operations (e.g., rule version change or distinct business transaction).
- Not contain secrets or unnecessary sensitive data.
- Be checked and durably persisted by the server, not merely logged.

Example:

```text
operation_id = "risk-score:order-123:rule-v5"
```

When the server receives the same operation ID again, it must return the prior result or reject executing the side effect a second time per contract. If the server does not support this, the client needs a ledger, unique constraint, or reconciliation at another business layer.

### Illustrative SQL for Deduplicating Operations at the Destination

```sql
CREATE TABLE remote_operations (
    operation_id VARCHAR(120) PRIMARY KEY,
    business_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL,
    result_hash  VARCHAR(128),
    updated_at   TIMESTAMP NOT NULL
);
```

You can use `operation_id` as a unique key within the same transaction as writing business data. For instance, if a request is already `COMPLETED`, the server returns the stored result instead of re-applying the operation. **Correctness** depends on transaction/isolation and atomic server logic: simply creating an operation record and then calling an external API does not make the external side effect atomic.

For money transfers, inventory, or emails, idempotency is required right where the side effect happens: a unique transfer ID at the payment API, a transactional outbox for emitting events, or a business lock to prevent double submission.

### A Timeout Is an Indeterminate Outcome, Not a Guaranteed Failure

```text
Client sends POST /transfer
  -> Server receives request
  -> Server COMMITS transfer
  -> Response is lost on the network
Client sees read timeout
  -> Retries POST
```

If `POST` is not idempotent, the transfer can happen twice. Safer options are sending the same operation key and/or querying status by operation ID before re-attempting. Never "try one more time to be sure" on an operation without duplicate protection.

## 14. Skip or Fail When Retries Are Exhausted?

A transient failure can outlast the retry budget. When attempts are exhausted, define **behavior based on item criticality**.

| Business Case | Action to Consider | Reason |
| --- | --- | --- |
| Financial transaction / critical state transition | **Fail step/job**, with a recovery procedure | Losing an item violates correctness |
| Optional enrichment, fallback value acceptable | May skip/fallback **if explicitly contracted** | Job continues, but requires auditing |
| Permanent payload error | Quarantine/skip per policy | Retries cannot fix invalid data |
| API 429 during an outage | Controlled fail/stop, rerun on schedule | Avoid spamming service and blowing batch window |
| Remote writer timeout with unclear commit | Reconcile by business key before replay | Prevent duplicate writes |

In Spring Batch, you can configure `skip(...)`/`skipLimit(...)` on a fault-tolerant step, but **do not automatically enable skip for every `RemoteTransientException`**. Skipping after exhausting retries can drop items from the output even though the failure was only temporary service unavailability.

Example used only when business rules allow skipping permanently invalid items:

```java
.faultTolerant()
.retry(RemoteTransientException.class)
.retryLimit(3)
.skip(RemotePermanentException.class)
.skipLimit(10)
```

This snippet only illustrates configuration on `StepBuilder`; it is not a standalone Java method chain. For data requiring complete processing, instead of skipping, let the step go `FAILED`, resolve the root cause, and restart.

**Important:** An exception should only be classified by business semantics. Broadly calling `.skip(Exception.class)` or `.retry(Exception.class)` often hides code bugs and bad data.

## 15. Restarting After Remote Calls Partially Succeeded

Spring Batch checkpoints and `JobRepository` enable restarting from recorded state. However, they **cannot provide atomicity** for side effects over HTTP.

A classic incident:

1. Manager/worker starts processing item A.
2. Remote API commits result A.
3. JVM crashes before the chunk transaction/metadata completes.
4. Restarting the same `JobInstance` may reprocess A depending on checkpoints.
5. If the API is not idempotent, result A can be duplicated.

Therefore:

- Attach a stable operation ID per item/business version.
- Reconcile state at the remote service before replaying operations with unclear outcomes.
- Keep reader sort keys/checkpoints consistent and do not arbitrarily alter identifying `JobParameters`.
- Do not treat a `COMPLETED` chunk/partition as a guarantee that external non-DB systems have no asynchronous errors.
- When the remote service lacks idempotency support, evaluate staging, outbox, or splitting the operation into a workflow with reconciliation/compensation.

### Retry in Remote Chunking Differs from Worker HTTP Retry

In remote chunking, a worker may make HTTP calls in `ItemProcessor` or `ItemWriter`. Alongside local retries, there is **broker redelivery**: the worker commits, yet `ChunkResponse` is lost, causing `ChunkRequest` to be re-executed. Idempotency must withstand **both levels**.

With remote partitioning, each worker has its own `StepExecution`/`ExecutionContext` and per-partition restart mechanism, yet the "API committed, metadata not recorded" failure still exists. No partitioning strategy replaces remote side-effect control.

## 16. Observability: Measure Attempts, Not Just Completed Items

Minimum metrics to track:

| Metric | Where to Place | Question Answered |
| --- | --- | --- |
| HTTP attempts/s by service, endpoint, outcome | HTTP client | How many requests are actually being sent? |
| Retry attempts/s by exception type | Retry policy/listener | Is there a retry storm or a status-mapping bug? |
| Success after retry / exhausted retries | Processor/step | Is retry helping or merely adding load? |
| Remote latency P50/P95/P99 | Client + service | Are timeouts/backoffs reasonable? |
| `429`, `503`, timeout rates | Client/gateway | Is the service throttling or failing? |
| Active in-flight calls, connection pool pending | Runtime/HTTP client | Are threads or pools getting saturated? |
| `readCount`, `writeCount`, `rollbackCount`, skip counts | `StepExecution` | Are items and chunks progressing? |
| Duplicate/idempotency cache hits | Remote service | Are replays occurring after timeouts or restarts? |
| Job duration vs. SLA | `JobRepository` | Are retries causing the batch window to slip? |
| Queue age, redelivery/DLQ | Broker (if any) | Are there retry layers outside the step? |

**Do not use `writeCount` as the number of HTTP attempts.** An item may call the API several times before being written once; a chunk rollback may repeat processing. You need dedicated metrics at the HTTP client (requests sent) and retry policy (reason/attempt level).

Example structured log:

```json
{
  "jobName": "nightlyRiskScoring",
  "stepName": "scoreOrdersStep",
  "businessOperationId": "risk-score:order-123:rule-v5",
  "remoteService": "risk-api",
  "httpStatus": 503,
  "attempt": 2,
  "retryable": true,
  "latencyMs": 1500
}
```

This is a **custom-designed** log schema, not default fields emitted automatically by Spring Batch. Do not put item-level business IDs into high-cardinality metric labels; keep details in secure traces/logs and use job/step/service/status group as metric labels.

### Querying Chunk Step Metadata for Macro Investigation

```sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Spring Batch's default schema may have customized table prefixes/column types. This SQL helps evaluate progress and skip/rollback counts, **not enough** to conclude how many HTTP requests an item emitted. Combine HTTP metrics and logs via correlation IDs.

## 17. Testing Retries Against a Mocked Service

A retry configuration cannot be considered correct if only the happy path is tested. Use an HTTP stub like WireMock/MockWebServer or a standalone test server alongside a test database to reconcile side effects.

| Test | Remote Response Schedule | Expectation |
| --- | --- | --- |
| Immediate success | `200` | One attempt, item written exactly once |
| Transient failure then recovery | `503 → 503 → 200` | Succeeds within three attempts, with backoff |
| Prolonged failure | `503 → 503 → 503` | Retries exhausted, step fails or handles per policy |
| Invalid payload | `400` | No retry; fails/skips per business rules |
| Rate limit | `429` + `Retry-After` | No immediate retry; verify header-handling policy |
| Timeout after server commit | Server writes then closes connection | Client may retry, destination must not duplicate writes |
| JSON mapping error | `200` with invalid schema | Does not trigger a pointless retry loop |
| Worker crash | Crash after side effect but before checkpoint/reply | Restart/replay does not duplicate output |
| Load test | Many workers hit `503` simultaneously | Rate limiter/backoff/circuit breaker protects the service |
| Mixed failure | DNS failure then server returns `400` | Retry stops properly once it becomes a permanent error |

With `retryLimit(3)`, tests must assert **actual attempts** at the client/server, not merely job completion time. When an HTTP client/gateway has hidden retries, request counts can exceed expectations.

### Conceptual Unit Test Example for Error Classification

To avoid coupling to HTTP client implementations in unit tests, you can extract a simple classifier:

```java
public final class RemoteStatusPolicy {
    public boolean shouldRetry(int httpStatus) {
        return httpStatus == 408
                || httpStatus == 429
                || httpStatus == 500
                || httpStatus == 502
                || httpStatus == 503
                || httpStatus == 504;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RemoteStatusPolicyTest {
    private final RemoteStatusPolicy policy = new RemoteStatusPolicy();

    @Test
    void retriesTemporaryFailures() {
        assertTrue(policy.shouldRetry(503));
        assertTrue(policy.shouldRetry(429));
        assertFalse(policy.shouldRetry(400));
        assertFalse(policy.shouldRetry(401));
    }
}
```

This tests the **HTTP status mapping rule**, not Spring Batch behavior, backoff, transactions, or idempotency. Integration tests via the job + HTTP stub are needed to validate the full execution and restart path.

## 18. Runbook for Mass Remote Call Failures

An operational procedure helps avoid the knee-jerk reaction of "increasing retries" while a service is down:

1. **Confirm scope:** Which API, which endpoint, since when, and which jobs/partitions are affected?
2. **Classify errors:** 429, 503, timeouts, DNS, TLS, auth, or data contract? Error rates and P95/P99 latency?
3. **Inspect load:** Active workers, in-flight calls, retry attempts/s, pending pool waits, broker backlog, downstream quota.
4. **Reduce amplification:** Cap concurrency/rate, enforce proper backoff/jitter policies, consider a circuit breaker or stopping the job per SLA.
5. **Check already-occurred side effects:** For ambiguous timeouts, query the target service by operation ID before replaying.
6. **Controlled recovery:** Once the service stabilizes, restart the right `JobInstance` or run the recovery workflow per policy.
7. **Reconcile:** Verify output by business key/version, missing/duplicate items, `JobRepository` status, and downstream data.
8. **Update capacity plan:** Determine whether a batch API, caching, split enrichment, off-peak retry schedule, or revised SLA is needed.

Do not manually edit `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` to "unlock" a job without verifying old workers have stopped and destination data is consistent. Do not replay from a DLQ just because messages exist in the queue when those same operations may already be committed.

## 19. Case Study: Multiple Partitions Calling an API and Hitting 429

A job processes **360,000 orders** in 30 minutes. Each order calls a scoring API:

- The API is capped at **200 requests/second** for the entire account.
- There are 16 partitions, each with one thread making synchronous API calls.
- Average latency per request is around **100 ms** when healthy.
- Retry policy allows at most three attempts; 429 is retried with backoff.
- Items have stable operation IDs; the API supports idempotency.

**Question 1.** Minimum throughput to meet the SLA?

\[
R_{\mathrm{required}}=
\frac{360{,}000}{30\times60}
=200\text{ items/second}
\]

The job already demands the entire 200 req/s quota **even with zero errors**. There is no headroom for retries, startup, late items, or other jobs. Therefore, any noticeable retry percentage will push API attempt demand past the quota.

**Question 2.** How many ideal requests/s do 16 concurrent requests with 100 ms average latency generate?

\[
R_{\mathrm{ideal}}\approx
\frac{16}{0.1}=160\text{ requests/second}
\]

If each thread has only one in-flight call and excluding processing overhead, this is still **below the required 200 items/s throughput**. Raising threads to 20 could bring the ideal rate to 200 req/s, yet there is still zero headroom and the quota becomes a hard wall. This calculation assumes steady latency; in reality, 429/backoff increases duration significantly.

**Question 3.** What if 10% of attempts fail independently under policy A=3?

\[
E[\mathrm{attempts}]=1+0.1+0.01=1.11
\]

Completing 200 items/s requires an expected **222 attempts/s**, exceeding the 200 req/s quota. You must reduce items/API calls, use a batch endpoint, cache, or negotiate quota/SLA; merely raising threads/retry limits will not suffice.

**Question 4.** Can orders receiving 429 be skipped?

When fraud scoring is mandatory before releasing orders, skipping creates **uncontrolled results**. You should rate-limit and retry by policy; if the SLA is exceeded, fail/stop cleanly and resume once upstream/downstream are ready.

**Question 5.** If a call times out after the API saved the score, how do you avoid writing twice?

Keep the same operation ID so the API returns the cached prior result when receiving the same key; or query business state to reconcile before replaying. Count processed items in the DB rather than only counting responses received by the client.

## 20. Pre-Production Remote Call Retry Review Checklist

- [ ] Distinguished transient vs. permanent errors by HTTP status **and** business error code.
- [ ] Retry enabled only for appropriate exceptions; not wrapping `Exception.class` or unclassified errors.
- [ ] `retryLimit` has an explicit max attempt cap; aware of whether HTTP client/gateway/broker layers have hidden retries.
- [ ] Finite connect/read timeouts and chunk/job/SLA deadlines are configured.
- [ ] Backoff is bounded; jitter/`Retry-After` handling designed where services rate-limit.
- [ ] Concurrency/rate limiter accounts for **total** partitions/worker JVMs, not just per-instance.
- [ ] Remote calls with side effects carry an idempotency key stable across retries/restarts.
- [ ] Remote service enforces genuine idempotency or an equivalent ledger/reconciliation exists.
- [ ] Fail/skip policy aligns with data criticality; items are not silently lost when retries exhaust.
- [ ] Reader and writer checkpoint/restart consistently without sharing thread-unsafe mutable state.
- [ ] Tested prolonged outages, timeout-after-commit, lost replies, worker crashes, and broker redelivery if applicable.
- [ ] Monitoring HTTP attempts, success-after-retry, exhausted retries, latency, API quota, `JobRepository`, and target data.
- [ ] Requests/s and retry budget sized against the batch window and realistic overhead.
- [ ] Runbook exists for stop/recovery/reconciliation; no manual metadata edits required to bypass errors.

## 21. References

- [Spring Batch Reference — Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): how to use retry in a fault-tolerant chunk step.
- [Spring Batch Reference — Configuring Retry](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-retry.html): retryable exceptions, retry limit, and skip.
- [Spring Batch Reference — Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip policy separate from retry.
- [Spring Batch Reference — Controlling Rollback](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/controlling-rollback.html): rollback and chunk error handling.
- [Spring Batch API — FaultTolerantStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): `retryLimit`, `retry`, `backOffPolicy`, `skip`.
- [Spring Retry — RetryTemplate and Policies](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/support/RetryTemplate.html): policies and retry loops when custom configuration is needed.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, exception mapping, and transport configuration.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): how retry behaves in multi-threaded steps, partitioning, and remote chunking.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): idempotent methods, status codes, and `Retry-After`.

> **Remember:** Retrying remote calls **is not** "catch an exception and call again." You must classify errors, bound attempts and time, apply proper backoff/rate limiting, ensure **idempotency for side effects**, verify correctness across chunk rollbacks, broker redeliveries, or restarts, and measure actual request load as worker counts scale. A batch only succeeds when **data is complete, results are accurate, and it finishes within SLA**—not merely because HTTP eventually returned 200.
