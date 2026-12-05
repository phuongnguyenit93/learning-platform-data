# Distinguishing No Results from Vector Store Connection Errors

## Why Must These Two States Be Distinguished?

In a Retrieval-Augmented Generation (RAG) application, the vector retrieval step can either return an empty document list or fail to complete because the vector store is experiencing an outage. These two situations have different operational meanings and require different handling.

- **No results** means the query executed successfully, yet no documents matched the search criteria.
- **Vector store connection error** means the application could not verify query results because it could not reach the data store or the service failed to complete the operation.

If a connection error is treated as an empty result, the application may tell the user “no documents found” when in reality the system never searched. That hides outages, skews retrieval quality metrics, and makes it hard for operators to detect that data is unserviced.

Conversely, if a valid empty result is treated as an infrastructure failure, the application may return unnecessary error codes, trigger retries, and amplify load. RAG must preserve this distinction from the retrieval layer through the API response, logging, metrics, and UI.

In the **SPRING_AI_RAG** module, Spring AI provides the `VectorStore` abstraction for searching documents, yet applications still need to define how results are interpreted and how errors are classified for the backend in use.

## Two States at the Retrieval Layer

A query passes through these steps:

1. Construct a `SearchRequest` with the question, maximum result count, similarity threshold, and metadata filters if needed.
2. Send the query to `VectorStore`.
3. The vector store runs the search and returns matching `Document` items.
4. The application decides whether sufficient evidence exists, then passes the results into the RAG pipeline.

~~~mermaid
flowchart TD
    A[Receive question] --> B[Create SearchRequest]
    B --> C[Call VectorStore]
    C --> D{Query completed?}
    D -->|Yes| E{Matching Documents found?}
    D -->|No| F[Classify infrastructure error]
    E -->|Yes| G[Return retrieval results]
    E -->|No| H[No results]
    F --> I[Unavailable or other error]
~~~

The critical branch point is whether the retrieval operation completed. An empty list after a successful query is business data. An exception or timeout indicates the operation did not finish and must be handled according to error type.

With Spring AI, the standard invocation is:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

If the call completes and returns an empty list, the application can conclude the current query found no matching documents. If the call throws an exception, the application needs to determine whether it is a connection error, timeout, authentication failure, misconfiguration, invalid query, or other fault. Exception names and throwing behavior depend on each vector store adapter; never assume every backend throws the same exception type.

## Why Can a Successful Query Still Return No Results?

An empty list does not necessarily mean the store has no documents ingested. Several legitimate causes exist:

- **Empty store:** documents have not been ingested yet, a new index was just created, or data was deleted.
- **No relevant content:** the question lies outside the scope of indexed documents.
- **Similarity threshold too high:** semantically close candidates existed, but all were dropped because their similarity fell below the threshold.
- **Metadata filter too narrow:** tenant, version, document type, or status constraints left zero matching documents.
- **Unclear question:** the query lacks key terms or context, preventing the system from matching relevant passages.
- **Suboptimal chunking or embeddings:** content exists in the store, yet chunk boundaries or vector representations fail to match the query.

Thus, “no results” merely describes the outcome of a query under the current configuration. It does not prove data is absent across the entire system.

For example, the knowledge base contains “API Key Lifecycle Management,” while a user asks “How do I revoke access for an offboarded employee?”. If the embeddings or phrasing fail to bridge those concepts, the query may return no results. That is a retrieval quality issue to measure and improve, not a connection failure.

## Identifying Connection and Infrastructure Errors

An incomplete query can stem from several categories of causes. Classify them in enough detail to choose the right response.

| Error Category | Examples | Handling Direction |
|---|---|---|
| Connection lost | Unresolved DNS, connection refused, socket reset | Check network, DNS, endpoint, and service health |
| Timeout | Connection or query exceeded allowed time | Check load, timeouts, query complexity, and backend capacity |
| Authentication | Expired credentials, wrong API key, or password | Check secrets, permissions, and credential rotation |
| Authorization | Account lacks read access to collection/schema | Fix least-privilege permissions for service account |
| Configuration | Wrong index name, dimension, or metric | Cross-check app config against vector store schema |
| Invalid query | Malformed filter expression or unsupported metadata type | Validate request and adapter capabilities |
| Resource exhaustion | Exhausted connection pool, overload, or quota limit | Tune pool, load, quotas, and backpressure controls |

Not every exception can be resolved by retrying. For instance, invalid credentials or dimension mismatches will keep failing if the same request is resent. Retry only errors known to be transient, such as certain timeouts or network glitches, and bound both attempt count and total wait time.

## Normalizing Errors at the Adapter Boundary

Vector stores use different protocols and client libraries. An adapter might throw exceptions from JDBC, an HTTP client, or a vendor SDK. Business logic should not have to know every provider's exception types.

You can normalize recognized connection errors into an application-specific exception, such as `VectorStoreUnavailableException`. The adapter translates only identified infrastructure faults; programming bugs, bad data, or invalid queries should still propagate as their own categories.

~~~java
public class VectorStoreUnavailableException extends RuntimeException {

    public VectorStoreUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Inside the adapter, the handling pattern is:

~~~java
try {
    return vectorStoreClient.search(query);
} catch (KnownConnectionException | KnownTimeoutException ex) {
    throw new VectorStoreUnavailableException(
            "Unable to reach vector store",
            ex
    );
}
~~~

`KnownConnectionException` and `KnownTimeoutException` are illustrative placeholders for specific client exceptions, not standard Spring AI classes. Replace them with your backend's actual exception types and translate only faults that genuinely indicate service unavailability.

Never catch every exception and wrap it into `VectorStoreUnavailableException`. For example, a filter expression syntax error or metadata mapping error may indicate a bad request or configuration; masking it as a connection error misleads root-cause diagnosis.

## Representing Retrieval Outcomes Explicitly

The application layer can represent three primary outcomes: documents found, query succeeded with no matches, and vector store unavailable.

The example below uses a Java 17+ sealed interface and records:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;

public sealed interface RetrievalOutcome
        permits Retrieved, NoMatches, StoreUnavailable {
}

public record Retrieved(List<Document> documents)
        implements RetrievalOutcome {
}

public record NoMatches()
        implements RetrievalOutcome {
}

public record StoreUnavailable(String incidentId)
        implements RetrievalOutcome {
}
~~~

These `public` declarations can live in separate Java files within the same package. The snippets below show a service using those outcome types.

Retrieval service:

~~~java
import java.util.List;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalService {

    private final VectorStore vectorStore;

    public RetrievalService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public RetrievalOutcome retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.72)
                .build();

        try {
            List<org.springframework.ai.document.Document> documents =
                    vectorStore.similaritySearch(request);

            if (documents.isEmpty()) {
                return new NoMatches();
            }

            return new Retrieved(List.copyOf(documents));
        } catch (VectorStoreUnavailableException ex) {
            String incidentId = createIncidentId();
            // Log incidentId and exception in a controlled location.
            return new StoreUnavailable(incidentId);
        }
    }

    private String createIncidentId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

This example assumes the adapter has already translated recognized connection and timeout errors into `VectorStoreUnavailableException`. Other exceptions propagate to global error handling so they are not mistaken for a vector store outage. In production code, use your application's standard logger and incident ID generator rather than merely generating an inline UUID.

If the adapter contract guarantees a non-null list, checking `isEmpty()` suffices. If a custom adapter violates that contract and returns null, that is an implementation bug to catch, not something to silently treat as “no results.”

## Returning API Responses Matching the State

The API must inform clients whether the query completed. A simple response contract might look like:

| Situation | Suggested HTTP Status | Meaning |
|---|---:|---|
| Documents found | 200 | Query succeeded with results |
| No matching documents | 200 | Query succeeded with an empty result list |
| Vector store temporarily unavailable | 503 | Server could not complete query due to unavailable dependency |
| Bad request or invalid filter | 400 | Client must fix input parameters |
| Unexpected error | 500 | Server bug requiring investigation |

A no-results response can have this structure:

~~~json
{
  "status": "NO_RESULTS",
  "results": [],
  "message": "No documents matching the query were found."
}
~~~

When the vector store is unavailable, the response can be:

~~~json
{
  "status": "RETRIEVAL_UNAVAILABLE",
  "message": "The retrieval service is currently unavailable.",
  "incidentId": "a8f7d2c1-..."
}
~~~

This is an illustrative application-defined API contract. For transient outages, HTTP 503 can include a `Retry-After` header if the system knows when to retry. Never return raw exception details, internal hostnames, credentials, or backend query statements to end users.

In a RAG chat API, a no-results state can be handled with a clear answer stating the knowledge base currently lacks suitable evidence. When the vector store disconnects, the application must inform the user that retrieval is degraded or apply a designed degraded mode. Never answer as though retrieval succeeded.

## Handling at the RAG Conversation Layer

When retrieval returns `NoMatches`, the application can:

- Ask the user to clarify the question or terminology.
- Inform the user that no matching documents were found within the knowledge base scope.
- Suggest supported document sources or scopes.
- Try another query strategy if justified, such as query rewriting or hybrid search.
- Let the model answer from general knowledge only if product policy allows and explicitly disclose the absence of repository evidence.

When retrieval returns `StoreUnavailable`, never call the model with empty context and let it guess as if RAG were active. You can return a transient error, fall back to an approved backup source, or allow a clearly labeled non-RAG answer mode. This decision depends on data criticality and answer risk.

For sensitive information like internal policies, security procedures, or operational data, an ungrounded fallback mode may be disallowed. The system must fail closed for answers that strictly require retrieved documents.

## Retries, Timeouts, and Circuit Breakers

Some connection errors are transient. Retries can ride out brief blips, yet poorly configured retries multiply load on an overloaded service.

A retry policy should define:

- Retry only identified transient error categories.
- Cap attempt count and total wait time.
- Use exponential backoff and jitter to avoid synchronized retry storms.
- Set timeouts on both connections and queries; total retry duration must fit inside the request latency budget.
- Never retry empty results, as they are valid business outcomes.
- Never retry authentication, authorization, or configuration errors until the root cause is fixed.

A circuit breaker can pause requests to a persistently failing dependency, letting the system recover and avoiding wasting resources on requests doomed to fail. When the circuit is open, the application must classify outcomes as dependency unavailable, not no results. In half-open state, use only a limited probe volume to test recovery.

## Health Checks and Readiness

Health checks provide visibility into service status, provided the right targets are chosen:

- **Liveness:** verifies the application process is running. Do not let a brief vector store connection blip cause the orchestrator to repeatedly restart an otherwise healthy process.
- **Readiness:** determines whether an instance can accept the traffic it promises to serve. If every request requires the vector store, an unavailable dependency may mark the instance unready. If the system has an approved degraded mode, readiness policy may differ.
- **Dependency health:** monitor vector store connectivity and health separately to detect incidents without conflating them with whole-app status.

Avoid running costly embedding or chat queries on every health check if a lighter probe exists. Connection checks need tight timeouts, sensible frequency, and negligible load on the vector store. A passing health check also does not prove business queries will find results; it only confirms a specific probe succeeded.

## Metrics and Logs for Diagnostics

Measure business outcomes and infrastructure faults separately. Useful metrics include:

| Metric | Meaning |
|---|---|
| `retrieval_requests_total` | Total retrieval requests |
| `retrieval_completed_total` | Queries that completed, including both matched and unmatched |
| `retrieval_no_results_total` | Queries that completed with zero results |
| `retrieval_errors_total` | Failed queries, categorized by error class |
| `vector_store_latency` | Latency of retrieval operations |
| `vector_store_timeouts_total` | Timeout count |
| `vector_store_connection_failures_total` | Connection failure count |
| `retrieval_result_count` | Distribution of returned Document counts |
| `retrieval_retry_total` | Retry count |

You can track the no-results rate:

`No-results rate = retrieval_no_results_total / retrieval_completed_total`

The denominator includes only completed queries, so connection errors and timeouts are never miscounted as empty-result queries. View this rate alongside the error rate. If the no-results rate rises while connection errors stay low, data, queries, filters, or similarity thresholds may be shifting. If error rates and timeouts climb together, investigate the dependency or network.

Logs should include request ID or trace ID, duration, outcome type, backend, logical index/collection, and normalized error code. Do not log API keys, tokens, full document contents, or sensitive questions without clear justification and data protection rules. Avoid putting high-cardinality questions or tenant IDs in metric labels, as that explodes cardinality and risks leaking data.

## Commonly Misdiagnosed Situations

**Empty list treated as a connection error.** The application retries endlessly and adds load even though the query succeeded. Model no-results as its own explicit state.

**Timeout treated as no data found.** Users receive misleading messages and dashboards show artificially poor retrieval quality. Preserve the unavailable or timeout state.

**Authentication error retried infinitely.** Bad credentials will not heal themselves on retry. Detect configuration or permission faults and alert immediately.

**Similarity threshold too high.** The system operates normally yet keeps returning empty lists. Inspect score distributions on labeled questions before adjusting thresholds.

**Metadata filter excludes all results.** Check the filter generated from the security context, data types, and tenant permissions. Never drop permission filters just to force results to appear.

**Circuit breaker open, yet UI says no documents found.** An open circuit means dependency unavailable. Return a message indicating the retrieval service is temporarily unavailable.

**Using the chat model to mask retrieval failures.** When the vector store is unreachable, the model can still generate fluent answers from parametric weights. Label the answer mode clearly or refuse when business rules require evidence.

## Key Takeaways

An empty Document list after a completed query is a valid result: the system found no documents matching the current question and constraints. Exceptions, timeouts, or connection errors indicate the retrieval operation did not finish and must be classified separately. Normalize per-adapter errors, model `NoMatches` and `StoreUnavailable` explicitly, return accurate API responses, retry only bounded transient faults, and track no-results rate separately from error rate. Doing so prevents RAG from confusing missing evidence with infrastructure outages and avoids answering as though data were successfully retrieved.
