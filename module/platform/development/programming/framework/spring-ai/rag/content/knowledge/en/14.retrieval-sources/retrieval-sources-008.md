# Timeouts, Result Limits, and Per-Source Failures

A RAG application may retrieve from multiple sources: a vector store containing embedded documents, a full-text search engine, a business database, or an external knowledge service. Each source has its own speed, query limits, and availability characteristics. Calling all sources without bounds lets one slow source stall the entire request; a source returning too many results can bloat the prompt; a single error can fail the whole pipeline even when other sources still hold useful evidence.

Multi-source retrieval design requires three groups of limits: maximum duration per source and per request, maximum result count per source and overall after merging, and independent error-handling policies per source. These limits must pair with access control rules, source trustworthiness, and the token budget reserved for context.

In Spring AI, retrievers can be organized around the DocumentRetriever abstraction and connected to RetrievalAugmentationAdvisor. With multiple sources, an application can build a composite retriever to coordinate sources, normalize results, and return a Document list for prompt augmentation. This lesson explains how to design and operate that coordination layer.

## Learning Objectives

After this lesson, you will be able to:

- Explain why each retrieval source needs its own duration and result limits.
- Design an overall deadline and per-source timeouts.
- Cap Document counts per source and across the entire pipeline.
- Distinguish empty results, timeouts, and retrieval failures.
- Allow partial success when some sources fail while others still return evidence.
- Decide when a source is mandatory and when it can be skipped.
- Connect a composite retriever to Spring AI's modular RAG pipeline.
- Monitor latency, result counts, per-source errors, and answer quality.

## Why Coordinate Multiple Sources?

Each source contributes a different type of evidence:

| Source | Example Content | Characteristics to Note |
| --- | --- | --- |
| Vector store | Guides, policies, technical documentation | Semantic search; depends on embedding, chunking, and metadata filters |
| Full-text search | Error codes, API names, product SKUs | Useful for keyword matching and exact identifiers |
| Business database | Order status, quotas, case records | Structured data, typically needing conditional queries and strict permissions |
| External knowledge service | Vendor documentation, public catalogs | Has network latency, rate limits, and independent outage risks |

A question like "What is the refund process and what is the current status of my request?" may require both policy documents from a vector store and transaction state from a business system. Fetching only the first source yields an incomplete answer. Waiting too long on an external source degrades the whole user experience.

Retrieval coordination must answer:

- Which sources should be called for this type of question?
- How much time and at most how many results is each source allowed?
- When one source fails, can execution continue with other sources?
- When no source returns results, is it because no evidence exists or because the sources were unreachable?
- Does the total merged context fit within the token budget?

~~~mermaid
flowchart TD
    Q["User question"] --> P["Select sources and build queries"]
    P --> B["Apply deadline and result limits"]
    B --> V["Vector store"]
    B --> F["Full-text search"]
    B --> D["Business database"]
    B --> E["External knowledge service"]
    V --> R["Collect per-source results and status"]
    F --> R
    D --> R
    E --> R
    R --> M["Filter permissions, deduplicate, and merge"]
    M --> C["Cap total context"]
    C --> A["RetrievalAugmentationAdvisor"]
    A --> L["Chat Model"]
    L --> O["Answer"]
~~~

The diagram shows the overall architecture. Not every question needs to call every source. Source selection should rely on query intent and business policy to avoid unnecessary load.

## Three Layers of Limits

| Limit Layer | Scope | Example |
| --- | --- | --- |
| Per source | A specific retriever or backend | Vector store at most 400 ms and 5 Documents |
| Per request | Total time and total results for one question | Entire retrieval at most 900 ms and 12 Documents |
| System-wide | Shared resources under concurrent requests | At most 40 concurrent queries to an external search service |

Per-source limits prevent a slow or overly verbose backend from dominating other sources. Per-request limits keep total latency and context size predictable. System-wide limits protect connection pools, provider quotas, and vector databases under rising load.

Do not set only an overall request timeout while omitting per-source timeouts. Doing so makes it hard to tell which backend caused a slowdown and which source can be skipped. Conversely, per-source timeouts without an overall deadline can still breach SLAs when multiple sources execute sequentially or retry repeatedly.

## Designing Overall Deadlines and Per-Source Timeouts

### Deadline vs. Timeout

A timeout is the maximum duration for a single operation, such as one query to a vector store. A deadline is the final point in time by which the entire request must finish. When one step finishes, subsequent steps may use only the remaining time.

For example, an endpoint has a 900 ms retrieval deadline. The vector store is allotted up to 400 ms, full-text search up to 300 ms, and business data up to 350 ms. When all three run in parallel, total duration is typically governed by the slowest source while still never exceeding the 900 ms deadline. When run sequentially, total time could exceed the deadline even if every source stayed within its own timeout.

### Allocating a Time Budget

Example starting budget:

| Stage | Illustrative Budget |
| --- | ---: |
| Query normalization and source selection | 50 ms |
| Vector store | 400 ms |
| Full-text search | 300 ms |
| Business database | 350 ms |
| Merging, deduplication, and context capping | 100 ms |
| Total retrieval budget | 900 ms |

These values illustrate allocation only, not Spring AI defaults. Measure p50, p95, and p99 for each source in a real environment, then tune according to SLAs and source criticality.

### Using a Monotonic Deadline

When computing remaining time in Java, use System.nanoTime to measure elapsed duration. The system wall clock can jump due to time synchronization or manual adjustment; it fits timestamps but is not the best choice for measuring timeouts.

~~~java
long deadlineNanos =
    System.nanoTime() + totalBudget.toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    throw new RetrievalDeadlineExceededException();
}

Duration remaining = Duration.ofNanos(remainingNanos);
Duration sourceBudget = min(configuredSourceTimeout, remaining);
~~~

This snippet illustrates an application-built coordination layer. The min function and RetrievalDeadlineExceededException are application components. Before calling each source, recompute remaining time and pass the lesser of the source's configured timeout and the remaining budget.

### Timeouts Must Be Configured on the Real Client

Merely wrapping a call in a Future with a timeout does not guarantee the underlying network query or database statement stops. The application layer may stop waiting for the result while the HTTP request or background query keeps running.

Therefore, configure timeouts where execution happens:

- HTTP connect timeout, response/read timeout, and request timeout for external services.
- Query timeout or statement timeout for databases.
- Connection timeouts and limits for vector databases.
- SDK or provider timeouts when calling search services.
- Cancellation if the client and driver support aborting in-flight operations.

Coordinator-level timeouts remain necessary to enforce the overall deadline, but must pair with client timeouts to prevent background work from continuing to consume resources.

## Limiting Result Counts Per Source

Each source needs its own cap because cost and relevance differ. A vector store can return top-k by similarity; full-text search can return top-k by keyword score; a business system often needs only a single record or a small set identified by ID.

Example:

| Source | Per-Source Limit | Reason |
| --- | ---: | --- |
| Vector store | 5 Documents | Retrieve a handful of semantically relevant chunks |
| Full-text search | 4 results | Add exact matches for codes and terminology |
| Business database | 2 records | Fetch only business data needed for the question |
| External knowledge service | 3 results | Bound payload size and network latency |
| Total after merging | 10 Documents | Protect the context budget |

These numbers are examples. Sources with different trustworthiness or roles may need different quotas. Do not split limits evenly if one source usually holds primary evidence while another is purely supplemental.

### Pre-Merge and Post-Merge Limits

Pre-merge limits protect each backend from overly broad queries and reduce data transfer. Post-merge limits protect total context size after deduplication and ranking.

If each source returns at most 5 Documents across 4 sources, the initial total can reach 20 Documents. After deduplication, 14 might remain; yet if the context budget allows only 10, the coordination layer still needs to select the 10 best-fitting Documents.

### Do Not Blindly Compare Scores Across Sources

Vector store similarity scores, full-text BM25 scores, and ranking scores returned by external services usually sit on different scales. Do not sort all Documents by a single score field without normalizing or applying a shared scorer.

Merging options include:

- Keeping per-source top-k and assembling according to a source priority policy.
- Using rank fusion such as Reciprocal Rank Fusion when rankings exist across multiple sources.
- Using a shared reranker to evaluate question–Document pairs.
- Preserving source labels and raw scores so you can explain why a Document was selected.

When using source priority, ensure less relevant sources do not consume the entire quota merely due to high priority. When using a reranker, account for added latency, tokens, and cost in your budget.

## Independent Error Handling Per Source

A source can return outcomes in several distinct states. Distinguish them clearly:

| Status | Meaning | Recommended Behavior |
| --- | --- | --- |
| Success with results | Query succeeded and returned Documents | Verify permissions, normalize, and include in merge |
| Success empty | Query succeeded with no matching results | Record that the source operated; continue with other sources |
| Timeout | No result received within allotted time | Mark timeout and continue if the source is optional |
| Transient error | Temporary error such as rate limit or network glitch | Retry with bounds if deadline permits |
| Permanent error | Configuration, authentication, or invalid query error | Do not retry blindly; alert and handle per policy |
| Partial result | Backend returned partial data before failing | Use only if API clearly defines usable data and integrity is preserved |

Success empty is not the same as timeout. When a source returns empty, the application knows the query completed without finding evidence. When a timeout occurs, the application does not know whether the source holds matching data. These two states must be recorded and interpreted differently.

### Partial Success

Suppose the vector store and full-text search operate normally, while the external knowledge service times out. If the external source is merely supplemental, the application can continue using results from the remaining two sources. The answer should be generated strictly from available evidence and must not claim that all sources were checked.

If the failing source is mandatory for verifying transaction state or personal entitlements, do not silently skip it. Return an unverifiable status, prompt a retry, or route to a support workflow. The policy depends on criticality and the consequences of missing data.

### When All Sources Fail

If every source times out or fails, the application must not treat this as "no data found." This is an inability to retrieve. Return a transient error, inform the user that data sources could not be checked, and provide a correlation ID to assist investigation.

Only when all sources succeed in querying yet return empty is it genuinely a case of no matching evidence found. The application can then ask the user to clarify or state that the knowledge store currently lacks the needed information.

## Designing Required Sources and Optional Sources

Not every source has equal importance. Classify them as:

- **Required:** data necessary to produce a safe or business-accurate answer, such as access permissions, current transaction state, or effective policies.
- **Optional:** supplemental sources that enrich the answer but can be skipped upon timeout.
- **Reference:** external sources or auxiliary content requiring source labels and access dates.

When a required source is unreachable, the application must fail closed for any action or conclusion depending on that source. When an optional source fails, execution can continue with other sources while recording a degraded result. Never apply a single identical fallback rule across all sources.

For example, "Am I permitted to view this record?" requires a mandatory authorization source. "Are there any guide documents explaining the workflow?" can proceed if an auxiliary document source is temporarily unavailable.

## Structuring a Composite Retriever in Spring AI

Spring AI provides the DocumentRetriever abstraction in its modular RAG architecture. An application-built composite retriever can coordinate multiple sources, convert results into a common Document form, and return a bounded list to RetrievalAugmentationAdvisor.

Not every backend is a VectorStore. A full-text source or external service may require a dedicated adapter to convert hits into Documents. Documents should retain metadata for source, sourceId, retrieval timestamp, source location, and data version if available.

### Application Interface Model

The example below defines a custom interface to clarify each source's contract. This is illustrative application code, not a built-in Spring AI API:

~~~java
public interface SourceRetriever {
    String sourceName();

    List<Document> retrieve(Query query, int maxResults);
}
~~~

Each adapter executes queries within its backend's limits. For example:

- The vector store adapter uses VectorStoreDocumentRetriever or VectorStore similarity search.
- The full-text adapter calls the search service and converts hits into Documents.
- The database adapter runs parameterized queries and converts viewable records into Documents.
- The external service adapter makes HTTP calls with dedicated timeouts, authentication, and rate limits.

### Per-Source Results

Represent results alongside status so failure information is not lost:

~~~java
public record SourceResult(
        String source,
        List<Document> documents,
        SourceStatus status,
        Duration elapsed,
        String errorCode) {
}

public enum SourceStatus {
    SUCCESS,
    EMPTY,
    TIMEOUT,
    FAILED
}
~~~

These are application-defined types. errorCode should be a normalized code containing no credentials or sensitive exception details. You can add retry counts, retrieval timestamp, and a partial flag if the backend supports partial results.

### Bounded Parallel Source Calls

When sources are independent, parallel calls reduce total latency. Use a bounded executor instead of spawning threads without limits. The example below illustrates the coordination idea:

~~~java
CompletableFuture<SourceResult> callSource(
        SourceRetriever source,
        Query query,
        int limit,
        Duration timeout,
        Executor executor) {

    return CompletableFuture
        .supplyAsync(() -> {
            long started = System.nanoTime();
            try {
                List<Document> documents =
                    source.retrieve(query, limit);

                SourceStatus status = documents.isEmpty()
                    ? SourceStatus.EMPTY
                    : SourceStatus.SUCCESS;

                return new SourceResult(
                    source.sourceName(),
                    documents,
                    status,
                    Duration.ofNanos(System.nanoTime() - started),
                    null
                );
            }
            catch (Exception exception) {
                return new SourceResult(
                    source.sourceName(),
                    List.of(),
                    SourceStatus.FAILED,
                    Duration.ofNanos(System.nanoTime() - started),
                    classify(exception)
                );
            }
        }, executor)
        .completeOnTimeout(
            timeoutResult(source.sourceName()),
            timeout.toMillis(),
            TimeUnit.MILLISECONDS
        );
}
~~~

source, query, limit, timeout, and executor are supplied from coordination configuration. timeoutResult and classify are application-defined helpers. In a complete implementation, also handle exceptions occurring prior to timeout and accurately record the TIMEOUT status.

Note: completeOnTimeout completes the future with a fallback value upon expiration, yet does not guarantee the underlying network task or running query was canceled. Configure timeouts on each adapter's HTTP client, SDK, or database driver, alongside a bounded executor and cancellation mechanisms if supported by the backend.

### Capping by Deadline and Total Results

Before calling sources, the coordinator computes remaining time. If the deadline has expired, do not initiate additional queries. Each source receives the smaller of its own timeout and the remaining budget.

After collecting results, the coordinator:

1. Records status and duration for every source.
2. Accepts Documents only from sources with valid results.
3. Checks permissions and data scope.
4. Attaches provenance metadata if not already provided by the adapter.
5. Deduplicates by source ID or stable document identifier.
6. Merges according to the ranking policy.
7. Trims to the total Document limit and token budget.

Never discard error statuses merely because another source returned results. Per-source statuses must remain in traces or telemetry so you know which evidence scope produced the answer.

### Connecting to RetrievalAugmentationAdvisor

Once the coordinator is wrapped into a DocumentRetriever implementation matching your Spring AI version, supply that retriever to RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever multiSourceRetriever =
    new CoordinatingDocumentRetriever(retrievalCoordinator);

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(multiSourceRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

CoordinatingDocumentRetriever is an application-built adapter implementing the DocumentRetriever contract; it is not a built-in Spring AI class. Verify package names and interface signatures against your project's Spring AI version. If advisor integration is unnecessary, the application can also call the coordinator directly, format Documents into context, and send via ChatClient.

## Deduplicating, Preserving Provenance, and Merging Results

Multiple sources may return the same passage or copies of the same record. Without deduplication, one source can occupy multiple context slots and cause the model to repeat the same point.

Deduplicate based on:

- Stable document IDs supplied by the source system.
- Source URI and passage locator such as page, section, or chunk ID.
- Business record IDs.
- Normalized content hashes when no better identifier exists.

Do not rely solely on identical text for deduplication. Two similarly worded passages with different versions or effective dates may carry different meanings. Conversely, two sources sharing identical content where one is a mirror copy can be merged while preserving the list of origin sources.

Provenance metadata to retain:

| Field | Purpose |
| --- | --- |
| source | System or data source name |
| sourceId | Record ID at the origin source |
| sourceUri | Accessible link if permitted |
| retrievedAt | Retrieval timestamp |
| version | Version or effective date |
| section/page | Evidence location within the document |
| trustLevel | Trust label managed by the application |

When multiple sources conflict, do not pick a winner solely by a higher score if scores sit on different scales. Apply business rules, freshness, source authority, or a shared reranker. For current-state data, a live business system typically holds higher authority than copies in static documents.

## Error and Fallback Policies

A policy can be expressed as follows:

| Scenario | Optional Source | Required Source |
| --- | --- | --- |
| Returns empty | Continue with other sources | Continue if business allows, without assuming evidence exists |
| Timeout | Skip source, record degraded status | Halt conclusions depending on the source or request a retry |
| Transient error | Retry up to deadline | Bounded retry; fail closed if errors persist |
| Auth/permission error | Discard results; alert | Reject operation or return appropriate error |
| Invalid results | Quarantine source and log error | Never use unverified data |
| All sources fail | Return transient retrieval error | Make no conclusions requiring evidence from those sources |

Apply retries only to transient errors such as rate limits, recoverable network timeouts, or 5xx service errors. Never retry malformed queries, missing permissions, or misconfigurations. Use bounded backoff and retry only while enough deadline remains.

A circuit breaker can temporarily pause calls to a consistently failing source to avoid exhausting resources. When the circuit opens, the coordinator marks the source unavailable and applies its optional/required policy. Provide an appropriate half-open mechanism or health check so the source can be retried after recovery.

## Security and Access Control

Each source may enforce a different permission model. Metadata filtering in a vector store does not replace access control in a database or external service. The coordinator must ensure each adapter queries and returns only data the user is authorized to view.

Principles to apply:

- Authenticate the user prior to selecting sources.
- Extract tenant, permission groups, and data scope from the authenticated security context.
- Enforce permission conditions at each source before data returns to the coordinator.
- Never treat a filter error as a reason to drop filters and query more broadly.
- Never place unverified-permission Documents into prompts or logs.
- Treat retrieved content as untrusted reference data.
- Cap payloads, result counts, and metadata fields allowed to pass between sources.

If a source cannot enforce mandatory permission conditions, mark that source failed and discard its results. For required sources, halt any business flow depending on that source.

## Per-Source Observability

To investigate an under-evidenced answer, you need to know which sources were called, which succeeded, which returned empty, and which timed out. Recording only total retrieval latency is insufficient to locate bottlenecks.

Useful metrics:

| Metric | Purpose |
| --- | --- |
| source_call_count | Call count per source |
| source_latency | Retrieval latency per source |
| source_timeout_rate | Timeout rate per source |
| source_error_rate | Error rate by type and source |
| source_result_count | Number of Documents returned per source |
| source_empty_rate | Rate of successful queries yielding zero results |
| partial_success_rate | Rate of requests where only a subset of sources succeeded |
| total_retrieval_latency | Overall coordination duration |
| merged_document_count | Number of Documents remaining after merging |
| context_token_count | Number of context tokens sent to the Chat Model |

Monitor p50, p95, and p99 per source. Attach trace IDs or request IDs to connect spans; avoid using raw queries, sensitive tenant IDs, or private source URIs as high-cardinality metric labels. Logs should record normalized error codes, result counts, and durations, without logging full document contents by default.

## Example Budget for an Endpoint

Suppose a policy and case-status Q&A endpoint uses three sources:

| Source | Role | Timeout | Max Results | Required? |
| --- | --- | ---: | ---: | --- |
| Policy vector store | Clauses and guides | 400 ms | 5 | Yes for policy questions |
| Full-text search | Clause codes and form names | 250 ms | 3 | No |
| Case service | Current case status | 350 ms | 1 | Yes for personal status questions |

The overall retrieval deadline is 700 ms. The coordinator can call all three sources in parallel while never waiting past the overall deadline. If a question asks strictly about policy, the case service need not be called. If a question asks about personal status, the case service is required; when it times out, the application must not guess status from policy documents.

After collecting results, the coordinator removes duplicates, preserves provenance, and caps total context, such as at most 7 Documents or a defined token budget. Actual values must be validated against representative query sets and system SLAs.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Single global timeout only | Cannot identify which source slowed the request | Set per-source timeouts and metrics |
| Sequential source calls without overall deadline | Total duration breaches SLA | Enforce an overall deadline and use bounded parallel calls when suitable |
| Unbounded per-source results | One source returns too many Documents | Set per-adapter top-k or result limits |
| Per-source limits without a global cap | Context still grows too large after merging | Set a global result cap and token budget |
| Treating timeouts as empty results | Misinterprets source as having no data | Distinguish EMPTY from TIMEOUT |
| One failing source breaks every source | Loses evidence that is still reachable | Support partial success for optional sources |
| Ignoring required source failures | Returns conclusions missing critical data | Fail closed for workflows needing required sources |
| Comparing scores across different systems | Misranks results | Use rank fusion, a shared reranker, or source priority policies |
| Future times out while background request continues | Continues consuming resources | Configure timeouts and cancellation on clients/drivers |
| Dropping provenance | Cannot cite sources or investigate | Attach source ID, version, and origin location |

## Implementation Checklist

- [ ] Defined which sources to call per question category.
- [ ] Each source has dedicated timeout and result limits.
- [ ] Overall deadline exists for retrieval.
- [ ] Timeouts configured on both the coordinator and HTTP/database/vector clients.
- [ ] Executors and concurrent queries are bounded.
- [ ] Global Document cap and token budget exist after merging.
- [ ] Clearly distinguishes success, empty, timeout, and failure.
- [ ] Partial success policy exists for optional sources.
- [ ] Required sources fail closed when unavailable.
- [ ] Bounded retries apply only to transient errors within the deadline.
- [ ] Documents retain provenance metadata and source versions.
- [ ] Cross-source scores on different scales are not compared directly.
- [ ] Access permissions are checked independently at each source.
- [ ] Per-source latency, error rate, result count, and partial success metrics are recorded.

## Key Takeaways

Multi-source retrieval requires time limits, result limits, and per-source failure handling. Individual timeouts protect requests from slow backends; overall deadlines preserve pipeline SLAs; per-source and total context limits keep cost and noise under control.

In Spring AI, adapters can be organized into a composite retriever conforming to DocumentRetriever and wired into RetrievalAugmentationAdvisor. Distinguish empty results from timeouts, allow partial success when optional sources fail, and fail closed when required sources are unavailable. Preserve provenance, enforce permissions at every source, and monitor p95/p99 alongside result counts to know where evidence came from and with what reliability.
