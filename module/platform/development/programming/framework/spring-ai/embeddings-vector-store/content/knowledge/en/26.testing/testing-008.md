# Testing Network Errors, Rate Limits, Partial Batch Failures, and Resumability

An ingestion pipeline using `EmbeddingModel` and `VectorStore` typically calls multiple external services: an embedding provider, a vector database, a document store, and a checkpoint repository. Each service can time out, enforce rate limits, or go unavailable for a period of time. A request may also be processed by the backend before its response is lost; a batch may successfully write some `Document` records and fail on the rest.

Therefore, testing only the happy path is insufficient. The system must prove that it classifies errors properly, retries within bounded limits, avoids creating duplicates when write outcomes are ambiguous, never marks an incomplete batch as finished, and can resume after a process restart.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, Spring AI provides the `EmbeddingModel` and `VectorStore` abstractions. These abstractions let applications call providers and backends through a common contract, but they do not turn independent services into a single distributed transaction. A test strategy must combine unit tests, integration tests against a real backend or equivalent environment, fault injection, and checkpoint-based recovery checks.

## 1. Identifying Failure Boundaries in the Pipeline

A typical ingestion flow:

~~~mermaid
flowchart TD
    A["Source / manifest"] --> B["Claim batch"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore.add"]
    D --> E["Vector database"]
    D --> F["Checkpoint: WRITTEN"]
    F --> G["Verify"]
    G --> H["Checkpoint: VERIFIED"]
~~~

Boundaries to test:

| Boundary | Potential Failures | Risk |
|---|---|---|
| Source reading | Timeout, file temporarily inaccessible | Incomplete manifest creation |
| Embedding provider | 429, 5xx, timeout, connection reset | Wasted retry cost or missing vectors |
| Vector database | Unavailable, timeout, quota/resource exhausted | Batch unwritten or state unknown |
| Client-to-backend network | Request dropped before/after server processing | Client does not know whether the write committed |
| Batch | Some records accepted, remainder fails | Aggregate checkpoint state may be wrong |
| Checkpoint repository | DB timeout after vector write succeeded | Vectors exist while state remains `PROCESSING` |
| Process | Pod/container restart, `kill -9`, node loss | Worker stops between two operations |
| Search/readback | Indexing or consistency not yet complete | Write succeeded yet not immediately searchable |

Distinguish **failures before sending the request** from **ambiguous outcomes after sending the request**. The latter is more critical: a client timeout does not prove the backend failed to write data. Retrying is safe only when the operation is idempotent or preceded by reconciliation before rewriting.

## 2. Classifying Errors and Handling Policies

Never retry every exception in the same way. Classify errors by root cause and recoverability:

| Error Category | Examples | Recommended Behavior |
|---|---|---|
| Network transient | Connection reset, transient DNS failure, connect timeout | Retry with bounded backoff |
| Ambiguous write | Read timeout after sending insert/upsert | Reconcile or replay with the same stable ID |
| Rate limit | HTTP 429, `RESOURCE_EXHAUSTED` | Honor `Retry-After`/quota reset, reduce concurrency |
| Service unavailable | HTTP 503, gRPC `UNAVAILABLE` | Retry with backoff, open circuit breaker on sustained errors |
| Deadline exceeded | RPC deadline/timeout | Treat outcome as uncertain if request was sent |
| Authentication | 401/403, expired token | Fail fast without retrying, fix credentials/permissions |
| Validation/schema | Wrong dimension, invalid metadata, missing collection | Do not auto-retry; fix data/configuration |
| Payload limit | Batch too large or request exceeds limit | Split batch smaller or isolate failing records |
| Quota exhausted | Daily/monthly or resource quota depleted | Pause or wait for quota replenishment |
| Checkpoint failure | DB status write fails after vector write succeeded | Leave state unconfirmed, let lease expire and idempotently replay |

An HTTP 429 error may indicate a short-term rate limit or an exhausted quota. When the provider returns a reset timestamp or `Retry-After`, the application should honor it. Never continuously retry a request guaranteed to keep being rejected.

## 3. Designing Bounded Retries

### 3.1. Exponential backoff and jitter

Immediate retries can trigger a thundering herd of requests while the backend is already overloaded. Backoff progressively lengthens wait intervals between attempts:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n)
\]

Add jitter so multiple workers do not retry in lockstep:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Illustrative example:

| Attempt | Max Backoff Before Jitter |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 | 8 s |

Select values based on SLAs, service timeouts, and provider policies. Total retry duration must be bounded; never allow a single batch to hold a worker indefinitely.

### 3.2. Honoring Retry-After and quota resets

When a response includes `Retry-After`, wait until the server-specified time rather than computing a shorter interval yourself. When absent, use backoff with jitter. Record:

- Which provider/backend returned the rate limit.
- Which quota was hit: requests per minute, tokens per minute, concurrent requests, or storage/write quota.
- Earliest time retry is permitted.
- Retry count and total wait time.
- Number of rejected requests prior to success.

Never log API keys, access tokens, or full request payloads containing sensitive document content.

### 3.3. Retry budgets and circuit breakers

Cap retry counts per batch and across the entire job. When error rates spike, a circuit breaker can temporarily halt service calls to avoid adding further load. When the circuit transitions to half-open, allow only a limited number of probe requests.

When using Spring Retry or Resilience4j, configure retries intentionally at a single layer. Never let the HTTP client, SDK, service wrapper, and job scheduler each retry independently without an overall budget; stacked retry layers multiply request volume dramatically.

### 3.4. Separating embedding retries from vector write retries

Embedding generation and vector writing carry distinct costs and semantics:

- If the embedding provider times out before returning vectors, calling the model again may be necessary.
- If vectors were already generated and durably staged, do not regenerate embeddings when only the vector store fails.
- If the vector store times out after receiving a write, use stable IDs and reconcile/replay per the backend contract.
- If the checkpoint database fails after the vector store succeeds, do not mark the vector write failed; let the lease expire and recover state via idempotent replay.

Separating these steps avoids unnecessary embedding calls and lowers costs when only the storage backend experiences issues.

## 4. Testing Network Failures

### 4.1. Scenarios to simulate

| Scenario | How to Inject Fault | What to Verify |
|---|---|---|
| Unreachable host | Block port or point to wrong endpoint | Bounded timeout, error properly classified |
| Connect timeout | Slow down handshake/connection | Workers and connections are not held indefinitely |
| Request timeout before server receipt | Drop network early | Retries per policy |
| Response lost after server write | Proxy cuts connection after forwarding request | Replay creates no duplicates |
| Connection reset mid-batch | Drop connection during write | Full batch is not marked complete |
| Backend restart | Restart vector database mid-test | Client recovers connections and resumes |
| High network latency | Inject latency/jitter | Deadlines and retries do not overlap endlessly |
| Transient DNS failure | Make resolver return no records | Bounded retries and alerting trigger |

The critical point is injecting failures **after the backend processes the request but before the client receives the response**. This proves idempotency far better than a test that simply refuses connections upfront.

### 4.2. Fault injection with a proxy

In a test environment, place a proxy like Toxiproxy between the application and backend to:

- Inject latency.
- Throttle bandwidth.
- Sever connections in one or both directions.
- Reset connections.
- Disable the proxy temporarily and re-enable it.

For HTTP-based embedding providers, a mock HTTP server can return 429, 500, 503, slow responses, or truncated responses. For gRPC-based vector stores, a TCP proxy can simulate connection-level network faults.

Never run fault injection against production environments or shared data. Each test needs an overall timeout and cleanup step restoring the proxy/backend afterward.

### 4.3. Testing successful request with lost response

Scenario:

1. Worker sends a batch of chunks with stable IDs.
2. Backend writes the batch or part of it.
3. Proxy drops the response before the client receives it.
4. Client logs a timeout and the checkpoint does not transition to `WRITTEN`.
5. Lease expires or the worker reclaims the chunks.
6. Worker replays the exact same `Document` IDs.
7. Inspect final record count and content.

Expectation: each logical chunk has only one record per ID within the collection/namespace, or the backend provides equivalent dedup/upsert behavior. If the adapter does not guarantee this, use native upsert or a separate reconciliation step.

## 5. Testing Rate Limits and Quotas

### 5.1. Separating embedding provider and vector database quotas

A pipeline can be throttled at multiple places:

| Component | Common Quota Types | Signals to Monitor |
|---|---|---|
| Embedding provider | Requests/minute, tokens/minute, concurrency, daily quota | 429, `Retry-After`, token usage |
| Vector database | Write units, insert rate, RPC concurrency, storage quota | Resource exhausted, quota errors, write latency |
| Checkpoint database | Connection pool, transaction rate, lock contention | Pool timeouts, deadlocks, query latency |

Do not share a single retry counter across all services if root-cause analysis matters. A batch may generate embeddings successfully yet fail to write vectors; retrying the vector write should not count as another embedding request.

### 5.2. Testing 429 from the embedding provider

Mock the provider to return a controlled sequence of responses, for example:

~~~text
Attempt 1: HTTP 429, Retry-After: 2
Attempt 2: HTTP 429, Retry-After: 4
Attempt 3: HTTP 200, returns embedding
~~~

Checks:

- Call count equals three, with no infinite loop.
- Wait intervals obey `Retry-After` or configured policy.
- No further requests are sent once a job is canceled.
- The batch is marked embedding-ready only after all vectors are received.
- Token/request usage is recorded accurately for cost tracking.

Tests should avoid long real sleeps. Inject a fake `Clock`/`Sleeper` or scheduler to control time and assert retry timestamps deterministically.

### 5.3. Testing vector database quotas

Mock or configure a test backend to reject inserts beyond limits:

- Transient quota errors: worker waits for reset and retries.
- Exhausted quota: job moves to an operator-wait state instead of retrying endlessly.
- Batch exceeds payload limits: reduce batch size or split smaller.
- Concurrent overload: reduce concurrency and monitor queue lag.

Ensure the rate limiter runs prior to calling the backend. When multiple replicas run concurrently, local limiters may not reflect account-wide quotas; use a distributed limiter or job-layer coordinator when quotas are shared across the account.

## 6. Testing Partial Batch Failures

### 6.1. Why can a batch be non-atomic?

`VectorStore` exposes a common API such as `add(List<Document>)`, yet no portable contract guarantees every backend writes the entire batch in one atomic transaction. An adapter may issue multiple requests, split batches, or the backend may accept a subset of records before failing.

Therefore, never assume that:

- `add(...)` throwing an exception means zero `Document` records were written.
- `add(...)` returning normally means data is immediately searchable.
- Retrying an entire batch is always safe when IDs are randomly generated.

The application must know its adapter/backend's semantics for inserts, upserts, duplicate IDs, and partial errors. If the API returns only an aggregate error, individual record states remain uncertain and require reconciliation.

### 6.2. Application-layer batch splitting

Splitting a manifest into bounded batches helps isolate failures. When the backend returns per-record statuses, update checkpoints per record. When the backend returns only an aggregate outcome, treat the entire failed batch as `UNKNOWN` until reconciled.

One strategy:

1. Build a manifest assigning stable IDs to each chunk.
2. Claim a batch via a lease.
3. Write the batch to `VectorStore`.
4. If successful, mark chunks in the batch as `WRITTEN`.
5. On ambiguous failure, leave state unconfirmed and reconcile/replay.
6. If the backend reports per-record errors, retry only failed records.

Never mark chunks complete solely because part of a batch succeeded.

### 6.3. Testing partial success

Create a fake vector store that behaves as follows:

- First call writes the first two `Document` records, then throws a timeout.
- Next call receives the `Document` records again with identical IDs.
- The fake backend simulates upsert-by-ID.

Expected results:

- The checkpoint does not mark the entire batch `WRITTEN` after the first call.
- The retry reuses exact IDs and content hashes.
- Final logical record count equals the chunk count in the manifest.
- No chunks are lost or duplicated.
- The batch advances state only after writes are confirmed.

### 6.4. Testing permanently invalid payloads

Never infinitely retry a `Document` with wrong-typed metadata or content exceeding backend limits. Test that:

- The error is classified as a permanent or validation failure.
- The failing chunk moves to an intervention/dead-letter state.
- Other valid chunks can still proceed if job policy permits.
- The job never reports `COMPLETED` while required chunks remain failed.
- Logs include chunk IDs and error codes without exposing secrets or sensitive content.

## 7. Checkpoints and Resumability After Restarts

### 7.1. State to persist

A per-chunk checkpoint should include at least:

| Field | Purpose |
|---|---|
| `job_id` | Ingestion run |
| `chunk_id` | Stable ID of the logical chunk |
| `content_hash` | Confirms payload has not changed |
| `status` | `PENDING`, `PROCESSING`, `RETRYABLE_FAILED`, `WRITTEN`, `VERIFIED`, or `PERMANENT_FAILED` |
| `attempt_count` | Number of attempts |
| `lease_owner` / `lease_until` | Worker currently holding the chunk and expiration time |
| `lease_token` | Prevents stale workers from overwriting newer state |
| `next_attempt_at` | Earliest time a retry is allowed |
| `last_error` | Most recent error code |
| `written_at` / `verified_at` | Write and verification timestamps |

Manifests and payloads must be reconstructible after restarts. Never hold chunks exclusively in worker RAM.

### 7.2. Correct write ordering

Sequence:

1. Claim chunk and commit `PROCESSING` state.
2. Generate or retrieve embedding.
3. Write `Document` to `VectorStore`.
4. After backend confirms the write, update state to `WRITTEN`.
5. Read back or check consistency per the backend contract.
6. Update state to `VERIFIED`.

If the vector write succeeds but the checkpoint update fails, the chunk will be reclaimed after the lease expires. The new worker must replay the same ID relying on the backend's idempotent semantics. No local transaction can automatically roll back a vector write already committed in an external service.

### 7.3. Testing restarts

Restart tests should establish a real process boundary or simulate one by spawning a new worker reading the same checkpoint repository:

- Worker A claims a batch.
- Worker A writes partially or finishes writing, then stops before updating the checkpoint.
- Wait for lease expiry or simulate an expired lease.
- Worker B reclaims the chunks.
- Worker B replays and finalizes the checkpoint.
- Inspect final states and logical record counts.

To test real process restarts, run the worker in its own container, stop the container at a deterministic point, and restart it against the same checkpoint and vector databases. Never use an in-memory repository for this test because checkpoint state vanishes when the process stops.

## 8. Unit Testing Retries and Batch Failures

Unit tests should use mocks/fakes to control faults without depending on real network timing. The example below shows how to test that a batch is marked `WRITTEN` only after `VectorStore.add` succeeds:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class BatchWriteFailureTest {

    @Test
    void doesNotMarkBatchWrittenWhenVectorStoreThrows() {
        VectorStore vectorStore = mock(VectorStore.class);
        CheckpointRepository checkpoints = mock(CheckpointRepository.class);

        List<Document> documents = List.of(
                new Document("chunk-1", "Content one", java.util.Map.of()),
                new Document("chunk-2", "Content two", java.util.Map.of())
        );
        UUID jobId = UUID.randomUUID();
        UUID leaseToken = UUID.randomUUID();

        doThrow(new RuntimeException("simulated timeout"))
                .when(vectorStore).add(anyList());

        BatchWriter writer = new BatchWriter(vectorStore, checkpoints);

        assertThrows(RuntimeException.class,
                () -> writer.write(jobId, documents, leaseToken));

        verify(checkpoints, never())
                .markWritten(jobId, List.of("chunk-1", "chunk-2"), leaseToken);
        verify(checkpoints)
                .markRetryableFailure(jobId, List.of("chunk-1", "chunk-2"), leaseToken);
    }
}
~~~

This example assumes the application defines `BatchWriter` and `CheckpointRepository`. These are application classes, not built-in Spring AI classes. In real tests, align ID types and method signatures with your project's implementation.

### 8.1. Testing bounded retries

For retry policies, verify:

- Succeeds on first try: called only once.
- Transient errors then success: retries the exact expected number of times.
- Exceeds max attempts: propagates error and stops calling.
- Validation/authentication errors: zero retries.
- `Retry-After` exceeds deadline: job stops or transitions to waiting state.
- Job canceled: no further attempts are initiated.
- Circuit breaker open: backend is not called.

Inject fake `Clock` and `Sleeper` implementations so backoff tests do not perform real waits. Verify total projected wait time does not exceed the job deadline.

### 8.2. Testing no retries on permanent errors

Mock the embedding provider or `VectorStore` to return dimension mismatch, invalid metadata, or permission denied errors. Verify:

- Call count equals one.
- Checkpoint transitions to permanent failure or operator intervention state.
- No extra requests are wasted in a retry loop.
- Error metrics are tagged with the proper category.

## 9. Integration Testing with a Real or Equivalent Backend

Unit tests cannot prove that an adapter and backend share semantics around partial writes, duplicate IDs, or consistency. Maintain integration tests for each backend the application supports.

### 9.1. Verifying VectorStore contracts

Using a temporary collection/database, verify:

- Adding a `Document` and finding it again by matching content.
- Re-adding the same ID per the backend contract.
- Deleting by ID and confirming zero remaining matches.
- Filtering by metadata and tenant.
- Rejecting mismatched dimensions.
- Splitting oversized batches per policy.
- Backend unavailability followed by recovery.
- Searching after writes per the consistency contract.

Never share collections with developer or production data. Each test should use an isolated collection/namespace, clean up after running, and enforce an overall timeout.

### 9.2. Testcontainers and integration environments

Use Testcontainers for backends with suitable images/modules, or a dedicated CI-managed service container. Examples:

- PostgreSQL with the `pgvector` extension for the PGvector adapter.
- Milvus/Qdrant/Redis vector service for the corresponding adapter if supported in the test environment.
- Mock HTTP server for the embedding provider.
- Toxiproxy to inject network failures between the application and backend.

Never assume all vector databases share identical images, startup times, or consistency behaviors. Check backend-specific documentation and readiness checks before running tests. If CI cannot run backend containers, split integration tests into a dedicated profile run on pipelines with appropriate infrastructure.

### 9.3. Do not check only the health endpoint

A backend may answer health checks before collections are loaded or indexes are ready. Integration tests must execute real operations: write a `Document`, wait for required consistency conditions, and read that `Document` back via search.

## 10. Testing Partial Failures and Idempotency with Stable IDs

### 10.1. IDs must remain stable across runs

IDs should be derived from source ID, source version, chunker version, chunk index, and content hash. The same logical chunk within the same generation must yield the exact same ID.

Example:

~~~java
String chunkId = sourceId + ":" + sourceVersion
        + ":" + chunkerVersion + ":" + chunkIndex
        + ":" + contentHash;

Document document = new Document(
        chunkId,
        chunkText,
        java.util.Map.of(
                "source_id", sourceId,
                "source_version", sourceVersion,
                "chunk_index", chunkIndex,
                "content_hash", contentHash
        )
);
~~~

In production, hash the components to keep IDs compact and avoid exposing internal details. Never generate new random IDs on retries.

### 10.2. Verifying backend semantics

Backends behave differently when encountering duplicate IDs:

- Upsert replaces the record sharing the ID.
- Insert raises a duplicate key error.
- Adapter generates a new ID if none is supplied.
- Some operations update only the vector without updating metadata as expected.

Write contract tests to verify actual behavior. If a backend does not support upsert by ID, implement a native upsert operation or check existence and reconcile prior to retrying. Check both metadata and content hashes, not merely record counts.

### 10.3. Testing succeeded write with un-updated checkpoint

Simulate:

1. Fake or real backend accepts the batch.
2. Checkpoint repository throws an error on `markWritten`.
3. Worker terminates with unconfirmed state.
4. New worker reclaims after lease expiry.
5. New worker resends the exact same IDs.
6. Verify zero duplicates and final checkpoint state `VERIFIED`.

This is a mandatory test for pipelines spanning two independent data stores.

## 11. Testing Resumability After Process Termination

A complete resume test must verify both data and state:

| Stop Point | State Before Restart | Expected Outcome |
|---|---|---|
| Before claim | `PENDING` | New worker claims normally |
| After claim, before embedding | `PROCESSING` | Lease expires then reclaims |
| After embedding, before vector write | `PROCESSING` or staged embedding | Reuses staged vectors if available, then writes |
| Mid-batch write | Uncertain outcome | Replays same IDs or reconciles per record |
| After vector write, before checkpoint | Vector may exist, checkpoint not `WRITTEN` | Idempotent replay then updates state |
| After `WRITTEN`, before verification | `WRITTEN` | Runs verification only |
| After `VERIFIED`, before job completion | Chunk finished | Recomputes aggregate state and completes job |

Never rely on a single `lastProcessedIndex` variable when processing in parallel. Chunks 1 and 3 may finish while chunk 2 fails; storing only the highest index loses track of gaps. Persist state per chunk, or use a watermark only when sequential processing is guaranteed and the watermark advances strictly across contiguous completed prefixes.

## 12. Testing Concurrency and Leases

When multiple workers process the same job, tests must verify:

- Only one worker holds a valid lease for a chunk at a time.
- When Worker A's lease expires, Worker B can reclaim it.
- A delayed Worker A returning late cannot overwrite Worker B's checkpoint.
- Lease tokens are checked on completion/failure updates.
- Workers cannot update chunks using stale tokens.
- In-flight batches are never double-claimed due to race conditions.

Use two threads and a real checkpoint database to create contention. With PostgreSQL, claiming can rely on row locks and `SKIP LOCKED`. Never test only with mocks, because mocks do not verify database transaction isolation and locking.

## 13. Testing Overall Job Correctness

A job is marked `COMPLETED` only when:

- All required chunks in the manifest have been written.
- No chunks remain `PENDING`, expired `PROCESSING`, or `RETRYABLE_FAILED`.
- No unaccepted `PERMANENT_FAILED` chunks remain under policy.
- All chunks have reached the verification state required by the job.
- The target generation/corpus is ready to serve queries.

Test these scenarios:

- One permanently failed chunk: job must not report complete.
- One chunk still leased by another worker: job is not yet complete.
- All chunks `WRITTEN` but not yet `VERIFIED`: job remains `VERIFYING`.
- Chunks absent from a newer source version: manifest/generation handles tombstones properly.
- Canceled job: accepts no new batches and deletes no committed data outside policy.

## 14. Recommended Test Case Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| NET-01 | Connect timeout to embedding provider | Bounded retries, metric emitted |
| NET-02 | Lost connection to vector database | Batch not marked `WRITTEN` |
| NET-03 | Response lost after backend write | Replaying same ID creates no duplicate |
| NET-04 | Backend restart mid-ingestion | Worker recovers and resumes |
| RATE-01 | Embedding provider returns 429 | Honors `Retry-After` |
| RATE-02 | Vector backend resource exhausted | Reduces concurrency or waits for quota |
| RATE-03 | Long-term quota exhausted | Stops retrying and alerts operations |
| BATCH-01 | Partial batch written then timeout | Reconciles/replays without losing chunks |
| BATCH-02 | One record has invalid metadata | Isolates failing record per policy |
| BATCH-03 | Batch exceeds payload limit | Splits smaller or marks permanent failure |
| RESUME-01 | Process dies after claim | Lease expires then reclaims |
| RESUME-02 | Process dies after vector write | Idempotent replay and checkpoint update |
| RESUME-03 | Process dies after `WRITTEN` | Runs verification only |
| RESUME-04 | Process dies after `VERIFIED` | Completes job from checkpoint |
| IDEM-01 | Rewrite same chunk ID | Creates no logical duplicate |
| IDEM-02 | Same ID with different content hash | Detects version/payload conflict |
| CONC-01 | Two workers claim concurrently | Never co-own the same lease |
| CONC-02 | Stale worker completes with old lease token | Update rejected |
| JOB-01 | Permanent failure chunk remains | Job not `COMPLETED` if policy requires all chunks |

## 15. Testing Observability and Alerting

Fault tests must verify both behavior and diagnosability:

- Retry counts by provider and backend.
- Classified HTTP/gRPC status or error codes.
- Pending batch count and queue lag.
- Chunk counts in each checkpoint state.
- Expired lease and reclaim counts.
- Rate of partial/unknown batch outcomes.
- Latencies for embedding, vector writes, and checkpoint updates.
- Job resume success rate.
- Logical duplicates detected.

Logs should include `job_id`, `source_id`, `chunk_id`, `batch_id`, `worker_id`, and `attempt_count`. Never log API keys, access tokens, or sensitive document payloads.

Useful alerts identify which service is throttled, how many jobs are affected, and when progress was last made. Do not page on every normal retry within policy; alert instead when retry budgets exhaust, queue lag climbs, or jobs stall without progress.

## 16. Running Tests in CI

Split tests into groups:

1. **Unit:** error classification, retry policies, batch state transitions, deterministic IDs.
2. **Component:** mock `EmbeddingModel`/`VectorStore` to test orchestration and checkpoints.
3. **Integration:** connect to real backends to test `add`/`search`/`delete`/`filter` and duplicate IDs.
4. **Fault injection:** network resets, latency, dropped responses, backend restarts.
5. **Recovery:** stop workers, restart, and verify resumption.
6. **Concurrency:** multiple workers claiming and completing the same job.

Unit and component tests can run on every pull request. Integration tests run against backend containers or dedicated test services. Fault injection and restart tests can run on a schedule or before releases if environment costs are high.

Every test must:

- Isolate its own data by test ID.
- Enforce timeouts on both tests and cleanup.
- Avoid execution-order dependencies.
- Record backend/version/index configuration.
- Use fake clocks for retry timing.
- Never call paid live providers in unit tests.
- Include adapter-specific tests verifying semantics per vector backend.

## 17. Acceptance Criteria

A pipeline is considered sufficiently resilient only when:

- Transient errors retry with bounded limits and backoff/jitter.
- Auth/schema/validation errors never retry infinitely.
- Rate limits are honored without further exceeding quotas.
- Ambiguous writes resolve via reconciliation or idempotent replay.
- Partial batches never corrupt checkpoint completion state.
- Process restarts never lose manifests or skip chunks.
- Two workers can never both finalize a chunk with a stale lease token.
- Jobs never reach `COMPLETED` while required chunks remain unwritten/unverified.
- Metrics and logs pinpoint the failing provider/backend.
- Repeated test runs produce identical outcomes and leave no leftover test data.

## 18. Conclusion

Testing network errors, quotas, partial batch failures, and resumability must focus on the failure windows between independent services. A timeout does not mean a request went unprocessed; a batch throwing an exception does not mean zero records were written; and a successful vector write does not mean the checkpoint was updated.

With Spring AI, test orchestration around `EmbeddingModel` and `VectorStore` using unit tests with simulated faults, integration tests verifying backend semantics, fault injection simulating network drops, and restart tests backed by durable checkpoints. Retries need bounds, backoff, jitter, and error classification. Batches need stable IDs, reconciliation, and per-chunk checkpoints to handle partial success cleanly.

Only when tests prove the pipeline drops no data, creates no logical duplicates, never marks jobs complete prematurely, and resumes after restarts can teams confidently run ingestion under real-world network faults and quotas.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring Framework – Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
- [Toxiproxy](https://github.com/Shopify/toxiproxy)
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j – CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
