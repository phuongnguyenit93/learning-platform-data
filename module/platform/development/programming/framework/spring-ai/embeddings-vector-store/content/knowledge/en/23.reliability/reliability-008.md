# Establishing a Recovery Workflow When Embedding Services or Vector Stores Stop Responding

A Spring AI application depends on two services that can fail independently: the embedding generation service and the vector store. If the embedding provider stops responding, the application cannot generate vectors for new documents or new queries. If the vector store stops responding, the application cannot persist documents or retrieve context for RAG. A sound recovery workflow must pinpoint the failing component, contain blast radius, preserve pending data, and restore each flow in a verifiable order.

This article builds a runbook for applications using Spring AI `EmbeddingModel` and `VectorStore`: detecting faults, setting bounded timeouts and retries, applying circuit breakers and bulkheads, transitioning to safe degraded modes, recovering ingestion, verifying data integrity, and restoring traffic. Thresholds in examples serve as starting points for testing; every system must define its own RTO, RPO, and SLOs based on business needs.

## 1. Identifying Dependent Flows

An embeddings/vector store application typically has three flows:

1. **Ingestion:** receives documents, normalizes/chunks them, calls `EmbeddingModel`, and writes `Document` and vectors into `VectorStore`.
2. **Retrieval:** receives queries, calls `EmbeddingModel` to generate query vectors, searches via `VectorStore`, and passes relevant `Document` items to answer generation.
3. **Reconciliation/rebuild:** reconciles original data sources against the vector store, re-ingesting missing documents or regenerating embeddings when necessary.

The two services can fail independently or simultaneously:

~~~mermaid
flowchart TD
    A["Document source"] --> B["Chunking / metadata"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore"]
    D --> E["Index and retrieval"]
    Q["Query"] --> M["EmbeddingModel"]
    M --> V["VectorStore search"]
    E --> V
    V --> R["RAG context"]
    R --> G["LLM / answer"]
~~~

If the embedding provider fails while the vector store remains healthy, already-indexed data stays in the store; however, text queries may still fail because query embeddings are needed. If the vector store fails while the embedding provider remains healthy, the application can generate vectors but has nowhere to store or search them. Both situations demand different degradation behaviors.

Never lump both together under a generic status like `AI_DOWN`. Track `embedding_provider` and `vector_store` separately, and record errors per operation: embed document, embed query, upsert, search, and delete.

## 2. Defining Incident Severity and Recovery Objectives

Before writing a runbook, operations teams must align on targets:

- **RTO (Recovery Time Objective):** maximum acceptable time to restore functionality.
- **RPO (Recovery Point Objective):** maximum acceptable data or update window loss after an incident.
- **SLO:** availability, latency, and retrieval quality targets.
- **Degraded mode:** minimum functionality still served while a primary dependency is failing.

Example classification table:

| Severity | Symptom | Impact | First Action |
|---|---|---|---|
| SEV-1 | Both embedding and vector store unreachable | RAG cannot retrieve; ingestion halted | Declare incident, enable non-retrieval mode, and preserve queues |
| SEV-2 | Widespread vector store failure | Search and vector writes fail | Open circuit breaker, halt aggressive retries, hold ingestion in outbox |
| SEV-2 | Embedding provider failure or quota exhausted | Query embeddings and new ingestion fail | Throttle requests, use valid cache/fallback, queue documents awaiting embedding |
| SEV-3 | Elevated latency, region/tenant-scoped errors | Partial traffic impacted | Reduce concurrency, shift endpoint/region if pre-tested |
| SEV-3 | Single ingestion batch fails | New documents delayed | Bounded retry and route failed items to dead-letter queue |

Do not use this table as a substitute for your organization's incident triage process. Assign clear owners for the embedding provider, vector database, application, and source data so every recovery step has an accountable owner.

## 3. Detecting Faults and Distinguishing Root Causes

Common symptoms:

| Component | Symptom | Possible Cause |
|---|---|---|
| Embedding provider | Timeout, HTTP 429, 5xx | Overload, quota, rate limit, provider or network outage |
| Embedding provider | HTTP 401/403 | Expired API key, wrong permissions, or misconfiguration |
| Embedding provider | HTTP 400 / validation error | Input too long, invalid model, malformed request |
| Vector store | Connection refused / timeout | Service down, DNS, firewall, TLS, or network |
| Vector store | Authentication/authorization error | Credentials, IAM, or database role |
| Vector store | Dimension mismatch | Model or dimension config does not match index |
| Vector store | Slow search, timeouts | Overloaded index, insufficient resources, inefficient filter/index |
| Ingestion | Partial batch write success | Batching or retries lacking idempotency |
| Retrieval | Unexpected empty results | Missing indexed data, wrong filter, model/version drift, or overly high threshold |

Classify errors before retrying:

- Transient errors: timeouts, connection resets, HTTP 429 or 5xx per provider policy.
- Configuration/permission errors: 401, 403, wrong endpoint, invalid TLS certificate. Fix configuration first; repeated retries will not resolve them.
- Data errors: input exceeds limits, wrong metadata type, mismatched dimensions. Route faulty items to separate handling rather than retrying endlessly.
- Load errors: rising latency, exhausted connection pools, growing queues. Reduce concurrency and apply backpressure.

Never treat an empty search result as proof that the vector store is down. Distinguish healthy-but-no-match from connection failures, query failures, or an unpopulated index.

## 4. Setting Bounded Timeouts, Retries, and Backoff

Every outbound request needs explicit timeouts at both the HTTP/client layer and the business processing layer. Without timeouts, threads or connections can hang indefinitely, allowing one failing dependency to take down the entire application.

Principles:

- Configure connect timeout and response/read timeout on embedding provider and vector store clients.
- Bound overall request duration by the caller's deadline.
- Retry only transient failures; never retry authentication, validation, or dimension mismatch errors.
- Apply exponential backoff with jitter so multiple instances do not retry at the exact same instant.
- Respect `Retry-After` when a provider returns a rate-limit response.
- Cap total attempts and total retry duration; afterward, return a controlled error or enqueue the task.

Spring AI provides retry configuration on certain providers. For example, OpenAI Embeddings documentation describes `spring.ai.retry.*` properties covering max attempts, backoff, and HTTP error classification. These settings are provider-specific; never assume every `EmbeddingModel` or `VectorStore` shares an identical retry policy. Check actual adapter documentation and avoid stacking multiple retry layers that multiply total requests exponentially.

Illustrative configuration for providers supporting Spring AI's retry prefix:

~~~yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 5s
      on-client-errors: false
~~~

These values are starting examples only, not universal defaults across providers. For HTTP 429, verify whether the adapter respects `Retry-After` automatically or requires custom policy implementation.

An embedding call or vector write may have been processed by the server even though the client timed out before receiving the response. Therefore, write retries require an idempotency strategy at the application or backend layer. Use deterministic IDs derived from document source/chunk/version and verify adapter upsert semantics; do not assume `VectorStore.add()` behaves identically on duplicate writes across all backends.

## 5. Using Circuit Breakers and Bulkheads to Contain Blast Radius

Retries suit brief glitches. When a dependency is failing continuously, continuing to send requests adds load and prolongs recovery.

A **circuit breaker** has three typical states:

- `CLOSED`: allows requests through and records outcomes.
- `OPEN`: fails fast on new requests once error rates exceed threshold.
- `HALF_OPEN`: admits a few trial requests to test whether the service has recovered.

A **bulkhead** caps concurrent requests to a dependency. When a provider slows down, bulkheads keep all application threads/connections from being exhausted.

Resilience4j provides `CircuitBreaker`, `Retry`, `Bulkhead`, `RateLimiter`, and `TimeLimiter`; combine decorators deliberately as needed. Do not enable everything merely because the library offers it. Start with timeouts, bounded retries, circuit breakers, and concurrency limits; add rate limiters if provider quotas require them.

Example Resilience4j configuration:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      embeddingProvider:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
      vectorStore:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 3
  bulkhead:
    instances:
      embeddingProvider:
        maxConcurrentCalls: 8
        maxWaitDuration: 100ms
      vectorStore:
        maxConcurrentCalls: 20
        maxWaitDuration: 100ms
~~~

Thresholds must be tuned to latency, throughput, quotas, pool sizes, and instance counts. With multiple replicas, aggregate concurrency equals per-replica limit multiplied by replica count. Separate circuit breakers per dependency or endpoint; one failing provider must not trip the circuit for an independent vector store.

For blocking operations, `TimeLimiter` does not replace HTTP client connect/read timeouts. Canceling a future does not guarantee underlying I/O stopped. Always set timeouts directly on the client performing network calls.

## 6. Keeping Ingestion Safe with an Outbox and Queue

When the embedding provider or vector store is unavailable, never mark documents as successfully indexed. Decouple document processing state from synchronous requests:

~~~mermaid
flowchart TD
    A["Receive document"] --> B["Save source + outbox record"]
    B --> C["Worker claims job"]
    C --> D["Chunk and generate embeddings"]
    D --> E["Write VectorStore"]
    E --> F["Verify / mark INDEXED"]
    D -->|Transient error| G["Retry queue with backoff"]
    E -->|Transient error| G
    G --> C
    D -->|Permanent data error| H["Dead-letter queue"]
    E -->|Non-retryable error| H
~~~

An outbox record should store at minimum:

- Source document ID and version.
- Status: `PENDING`, `EMBEDDING`, `UPSERTING`, `INDEXED`, or `FAILED`.
- Attempt count, next attempt timestamp, and most recent error code.
- Model/provider/version used to generate embeddings.
- Checksum or content version to detect document changes.

Original source documents must reside in durable storage. The vector store is a retrieval index; it should not serve as the sole copy of business content if the organization needs rebuild capability.

Once services recover, replay the queue in small batches with bounded concurrency and rate limits. Use stable IDs to avoid duplicates after ambiguous timeouts. Jobs failing repeatedly must route to a dead-letter queue with tooling to replay them after fixing the root cause.

## 7. Degraded Mode When the Embedding Provider Stops Responding

When the embedding provider fails, determine which paths remain viable:

- New ingestion: keep documents in `PENDING` state without discarding content.
- Retrieval for new queries: without query embeddings, text-based vector search cannot follow the normal path.
- Retrieval with cached vectors: cached query embeddings can be reused if still valid for the exact model, revision, dimensions, and task type.
- Keyword/full-text fallback: use only if that search path has already been implemented and evaluated.

Spring AI provides search overloads accepting application-supplied query embeddings, though only certain adapters support them; the default implementation may throw `UnsupportedOperationException`. Use cached or application-supplied vectors only when the specific adapter supports them and vectors belong to the exact embedding space. Vectors of the same dimension from another model still produce wrong results silently without raising errors.

Fallbacks must be transparent to the business layer:

- If lexical search returns results, return lexically ranked results and flag degraded mode.
- If no reliable fallback exists, inform users that knowledge retrieval is temporarily unavailable rather than generating an answer as if context had been found.
- For queries requiring fresh data or strict access checks, never use stale caches unless validity can be proven.
- Never drop metadata filters, tenant scopes, or authorization checks just to return results.

## 8. Degraded Mode When the Vector Store Stops Responding

If the vector store is down while the embedding provider remains healthy:

- Halt or throttle ingestion, keeping jobs in the outbox.
- Open the circuit breaker so searches do not wait repeatedly for timeouts.
- Switch retrieval to a lexical index or controlled cache if available.
- Never return cached results belonging to another tenant or outside authorized scope.
- Never report ingestion complete until vectors are written and verified.
- Keep write requests replayable; never buffer unbounded synchronous requests in memory.

If only a single shard, region, or tenant is impacted, isolate the fault scope rather than marking the entire system down. This requires per-endpoint/cluster/shard health checks and metrics where supported by the backend.

Never automatically fail over to another vector store merely because it responds. A backup backend must hold compatible data, the exact same model/vector space, matching metadata, and matching permissions. If out of sync, failover can return incomplete or wrong results.

## 9. Health Checks, Readiness, and Liveness in Spring Boot

Spring Boot Actuator provides health endpoints along with liveness/readiness probes. The two probes serve different purposes:

- **Liveness:** whether the application process is alive and able to keep running.
- **Readiness:** whether the instance can accept traffic for the capabilities it commits to serve.

Never put every external dependency into liveness. If the vector database or embedding provider fails and liveness flips to `DOWN`, Kubernetes can restart all instances simultaneously, amplifying load on the struggling services.

Readiness should reflect degraded-mode policy. If the application has a lexical fallback and still serves partial functionality, instances can remain `READY`. If retrieval is mandatory with no fallback, a custom readiness indicator can reject search traffic for that instance.

Basic probe configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Spring Boot automatically exposes `/actuator/health/liveness` and `/actuator/health/readiness` health groups when probes are enabled. Add custom health indicators to the readiness group, but avoid external checks in liveness.

Example custom readiness policy:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,retrievalCapability
        liveness:
          include: livenessState
~~~

`retrievalCapability` is an application-implemented custom `HealthIndicator`; it can inspect circuit breaker states, fallback availability, and a lightweight probe against the vector store. `VectorStore` does not expose a portable health/ping method across all adapters, so probes must be backend-specific with short timeouts. Never run costly embedding calls or data-mutating writes on every Kubernetes probe.

If Actuator runs on a separate management port, probes may succeed while the main HTTP server is not accepting requests. Spring Boot supports exposing probe paths on the main port via `management.endpoint.health.probes.add-additional-paths=true`; consider this setting in Kubernetes deployments.

## 10. Phased Recovery Runbook

### Phase A — Declare and Contain the Incident

1. Record start time, affected regions, tenants, endpoints, and request IDs.
2. Identify whether the failure lies in the embedding provider, vector store, network, credentials, quota, or data.
3. Freeze migrations/schema changes, index deletions, and destructive operations.
4. Route ingestion to queues/outboxes; never mark `INDEXED` without confirmed writes.
5. Communicate degraded status and designate the incident coordinator.

### Phase B — Stabilize the System

1. Check timeouts, connection pools, DNS, TLS, and network routes.
2. Check quotas/rate limits, API keys, IAM, and regional limits.
3. Keep circuit breakers open while dependencies are failing continuously.
4. Lower concurrency and replay rates to prevent load spikes.
5. Enable pre-tested lexical/cache fallbacks if available.
6. Monitor queue depth, retry counts, dead-letter counts, and p95 latency.

### Phase C — Restore Dependencies

For the embedding provider:

- Verify endpoint/model/region and credentials.
- Check quotas, rate limits, and response codes.
- Send a small canary request with known input.
- Compare returned dimensions and model identifier against the current index.
- Re-enable circuits only after probes succeed steadily.

For the vector store:

- Confirm the cluster/database is ready and endpoints are accurate.
- Verify credentials, connection pools, indexes/collections, and shard health.
- Run a lightweight read query against a canary tenant/collection.
- Check dimensions, metrics, metadata filters, and permissions.
- Verify snapshots/backups before running recovery actions that could mutate data.

### Phase D — Replay and Reconcile Data

1. Replay a small batch from the outbox.
2. Verify vector IDs, versions, metadata, and dimensions.
3. Compare `PENDING` job counts against indexed object counts.
4. Check source document checksums/versions to detect missing or stale records.
5. Increase batch size and concurrency gradually once latency and error rates stabilize.
6. Route permanently failing items to the dead-letter queue for dedicated handling.

If the vector store lost data, prioritize restoring snapshots per backend procedures, then replay changes occurring after the snapshot timestamp. If no vector backups exist while original source documents remain intact, rebuild by re-chunking and re-embedding. Before starting a rebuild, check model versions, token costs, quotas, and processing duration.

### Phase E — Reopen Traffic

1. Run ingestion and retrieval smoke tests using production credentials.
2. Verify tenant isolation, filters, and access permissions.
3. Move circuits to `HALF_OPEN` or route a small canary percentage of traffic.
4. Monitor error rates, p95 latency, queue depth, and `Recall@k` quality.
5. Ramp traffic in stages; halt ramp-up if error rates or latency breach SLOs.
6. Disable degraded mode only after both search and ingestion meet recovery criteria.

## 11. Backup, Restore, and Rebuilding Embeddings

Recovery plans must define which store is the source of truth:

| Data | Durable Storage | Recovery Method |
|---|---|---|
| Source documents | Object storage, business database, or document repository | Restore via source system backup/PITR |
| Business metadata | Source database | Restore and reconcile versions |
| Chunking configuration | Versioned config/code | Reuse the exact released version |
| Embedding model/version | Model registry or deployment config | Use the exact model profile or plan a re-embed |
| Vectors/indexes | Backend snapshots or rebuild | Restore snapshot then replay; if absent, re-embed from sources |
| Ingestion state/outbox | Durable database | Replay unfinished jobs and reconcile |

Vector store snapshots do not replace source document backups. Conversely, having source documents alone does not guarantee fast rebuilds: embedding incurs cost, faces quota limits, and depends on the model provider.

When changing embedding models, never mix old and new vectors in the same space merely because dimensions match. Build a new index/collection version, ingest all vectors anew, validate retrieval, and then shift traffic. Keep the old index until cutover and rollback windows finish.

Schedule restore drills. An untested backup does not prove the system can recover within its RTO.

## 12. Observability and Alerting

Track metrics separately for both dependencies and each operation:

| Metric | Used to Detect |
|---|---|
| `embedding_requests_total` by outcome/provider/model | Error rates or provider/model-specific issues |
| `embedding_latency_seconds` p50/p95/p99 | Slow provider or timeouts |
| `embedding_tokens_total` and quota/rate-limit counts | Exhausted quotas or rising costs |
| `vectorstore_requests_total` by operation/outcome | `add`/`search`/`delete` failures |
| `vectorstore_latency_seconds` by operation | Slow searches or writes |
| Circuit breaker state | Dependencies currently `OPEN`/`HALF_OPEN` |
| Bulkhead rejected calls | Concurrency saturation |
| Outbox queue depth and oldest age | Growing ingestion backlog |
| Retry count and dead-letter count | Unrecoverable tasks |
| Index/document count and last successful ingest | Missing data or stalled ingestion |
| Canary retrieval `Recall@k` | Infrastructure recovered while search quality degraded |

Alerts should trigger on sustained rates and durations rather than single isolated errors. For example, alert when embedding error rates exceed thresholds for several minutes, oldest queue age exceeds ingestion RTO, or p95 vector search latency breaches SLO continuously.

Never log API keys, sensitive content, or full prompts for troubleshooting. Use request IDs, provider request IDs, model/version, operation, status codes, and sanitized metadata.

## 13. Testing Incident Scenarios

Create controlled tests in staging or fault-injection environments:

| Scenario | Expected Result |
|---|---|
| Embedding provider returns 429 | Backoff, concurrency cap, no infinite retries |
| Embedding provider times out | Circuit breaker opens per threshold, ingestion queued |
| Embedding provider returns 401 | Configuration error raised, no repeated retries |
| Vector store loses connectivity | Search enters degraded mode, writes preserved in outbox |
| Vector store returns dimension mismatch | Item routed to dead-letter; no continuous retries |
| Batch succeeds partially | Safe replay without unintended duplicates |
| Both dependencies down simultaneously | Application avoids crash-loops; serves controlled degraded status |
| Services recover | Canary checks, bounded replay, data reconciliation, gradual traffic ramp |
| Snapshot restore | Recovers within RTO/RPO and canary queries pass quality checks |
| Embedding model change | New index built and verified before cutover |

After every drill, record time to detect, time to recover, replayed job counts, missing/duplicate record counts, and any `Recall@k` regression. Update the runbook whenever actual steps diverge from documented instructions.

## 14. Common Recovery Mistakes

**Unbounded retries.** Multiple instances retrying together trigger retry storms. Enforce max attempts, backoff, jitter, and circuit breakers.

**Retrying authentication or validation errors.** 401/403, invalid inputs, and dimension mismatches require fixing root causes; retrying only adds load and log noise.

**Missing outbox.** During outages, ingestion requests lose data or buffer jobs in memory. Persist jobs to a durable queue/database before acknowledging receipt.

**Ignoring ambiguous write outcomes.** Timeouts can happen after the backend already committed. Use stable IDs, verified upsert semantics, and reconciliation.

**Putting external services into liveness.** Kubernetes can restart every instance during a database outage, causing cascading failures. Liveness reflects process health only; readiness reflects serving capability.

**Fallbacks breaking security boundaries.** Never drop tenant filters or authorization when falling back to lexical search/cache.

**Using vectors from another model.** Matching dimensions do not mean matching embedding spaces. Verify model/version/task type before reusing query embeddings.

**Restoring without replaying post-snapshot data.** Snapshots can lag behind the system of record. Reconcile outboxes and versions to recover delta changes.

**Opening full traffic after one successful probe.** One succeeding request does not prove throughput or index stability. Run canaries and ramp traffic incrementally.

## 15. Operations and Recovery Checklist

- [ ] Defined owners, escalation paths, RTO, RPO, and SLOs for embedding provider and vector store.
- [ ] Configured connect and response timeouts for all network clients.
- [ ] Retries apply only to transient errors, with backoff/jitter and total duration limits.
- [ ] Circuit breakers and bulkheads configured separately per dependency.
- [ ] Ingestion uses a durable outbox/queue, retry state, and dead-letter queue.
- [ ] Vector writes use deterministic IDs/versions and rules for ambiguous timeout outcomes.
- [ ] Source documents backed up independently of the vector store.
- [ ] Snapshot/restore or rebuild and replay procedures have been rehearsed.
- [ ] Degraded mode preserves tenant scopes and authorization.
- [ ] Liveness does not depend on external services; readiness reflects real serving capability.
- [ ] Canary and smoke tests cover embeddings, upserts, search, filters, and tenant isolation.
- [ ] Monitoring tracks error rates, latency, circuit state, queue age, retries, and `Recall@k`.
- [ ] Re-embedding workflow defined for model/version changes.
- [ ] Rehearsed incidents, restores, replays, and staged traffic resumption.

Embeddings system resilience is not merely restarting a provider or database. Applications must persist source documents and ingestion state durably, bound retries to avoid amplifying incidents, separate liveness from readiness, and verify data after restores. With Spring AI, `EmbeddingModel` and `VectorStore` provide convenient abstractions for normal flows; runbooks still must rest on timeouts, health checks, write/delete semantics, and the native capabilities of each adapter. Restore full traffic only after both availability and retrieval quality are verified.

## References

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — OpenAI Embeddings retry properties](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring Boot — Actuator Health, Liveness and Readiness](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Resilience4j — Getting Started](https://resilience4j.readme.io/docs/getting-started)
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
