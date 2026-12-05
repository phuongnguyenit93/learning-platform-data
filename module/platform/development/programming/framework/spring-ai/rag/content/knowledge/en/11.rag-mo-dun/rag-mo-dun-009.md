# Verifying Each Module Independently Before Running the Full Flow

A Spring AI RAG application consists of many sequential stages: reading documents, normalizing, chunking, generating embeddings, indexing, retrieving, building prompts, calling the model, and generating citations. If you only test by sending a question through the entire application, an incorrect result could originate from any stage. Conversely, an accidentally right answer does not prove that every stage works properly.

Verifying each module independently clearly defines the inputs, outputs, and responsibilities of each part. Each module is tested using fixed data and controlled fakes or mocks. Only after individual contracts are stable should modules be combined into small integration tests and then a handful of end-to-end scenarios. This approach is especially helpful for RAG because the embedding model, vector store, and chat model may be separate services with distinct latencies, costs, and failure behaviors.

## 1. Splitting the RAG Pipeline into Verifiable Boundaries

Each step does not need to be a microservice. A module can be a class, a group of services, or an adapter with a clear contract. What matters is being able to test its inputs and outputs without spinning up every external service.

| Module | Inputs | Outputs to verify | Example bugs to catch |
|---|---|---|---|
| Source reader | URI, source ID, credentials | Content, format, source ID, and version | Missing pages, wrong encoding, lost access permissions |
| Normalization | Raw content and metadata | Clean content, preserved metadata | Accidentally stripping tables, headings, or source code |
| Chunking | Normalized `Document` | Chunks with sensible sizes and boundaries | Splitting a condition in half, losing heading path |
| Embedding | Chunk or question text | Vector with right dimensions, finite values, consistent with model | Dimension mismatch, NaN vectors, or calling the wrong model |
| Indexing | Chunks, vectors, and metadata | Records written with right ID, permissions, and version | Creating duplicates, missing metadata, failing to delete stale chunks |
| Retrieval | Question, filters, `topK` | Relevant `Document` list within scope | Fetching wrong tenant, language, or version |
| Context building | Retrieval results and token budget | Prompt with evidence, order, and sources | Truncating evidence or repeating content |
| Answer generation | Prompt and model parameters | Output meeting requirements, handling missing evidence | Fabricating facts, ignoring conditions, timeouts |
| Citation | Answer and used documents | Citations pointing to right source, section, and version | Source does not support the claim |
| Observability & evaluation | Traces, metrics, benchmark questions | Traceable logs and metrics | Missing correlation ID or logs leaking sensitive data |

The diagram below illustrates boundaries that can be tested separately:

```mermaid
flowchart LR
    A[Source Reader] --> B[Normalizer]
    B --> C[Chunker]
    C --> D[Embedding]
    D --> E[Indexing / VectorStore]
    E --> F[Retriever]
    F --> G[Context Builder]
    G --> H[Chat Model]
    H --> I[Citation Builder]
```

For example, when retrieval results are wrong, you can independently check whether metadata was attached properly during indexing, whether the retriever's filter is correct, or whether the context builder dropped a needed passage. You do not have to run the whole pipeline to locate the fault.

## 2. Defining Input and Output Contracts

Before writing tests, describe the conditions each module guarantees. The clearer the contract, the less tests depend on implementation details.

A contract for chunks might require:

- Every chunk has a stable `chunk_id` within the same source version and chunking strategy.
- Every chunk retains `source_id`, `source_version`, `tenant_id`, language, and access permission metadata.
- Source location or `section_id` enables tracing back to the original document.
- Content is non-empty and within chosen limits.
- Boundaries do not break essential relationships between headings, tables, footnotes, or code blocks.

A contract for the retriever might require:

- Return only documents matching permission and scope filters.
- Never return revoked documents or inactive versions in standard queries.
- Preserve source metadata on every result.
- Respect `topK` and similarity threshold per vector store behavior.
- Return an empty list when no matching evidence exists, rather than adding documents outside the filter.

Write contracts at a level verifiable by assertions. For instance, "chunk has source metadata" can be asserted with `containsEntry`; "within budget" can check total tokens; "no cross-tenant leakage" can verify every result carries the authenticated tenant.

## 3. Preparing Fixed Fixtures and Ground-Truth Data

Isolated tests need small, understandable, and reproducible data. Never use production documents or real personal data as fixtures. A good test corpus might include:

| Fixture | Content | Purpose |
|---|---|---|
| `guide-simple.md` | A few headings and paragraphs | Test basic reading and normalization |
| `guide-table.md` | Table with headers, units, and footnotes | Test preserving row-column relationships |
| `guide-code.md` | Java, YAML, and Bash code fences | Test verbatim content and language tags |
| `guide-long.md` | Long document with nested sections | Test chunking and source locations |
| `policy-vi.md`, `policy-en.md` | Two language versions of the same topic | Test language filtering |
| `policy-v1.md`, `policy-v2.md` | Two versions with one differing rule | Test version filtering and revocation |
| `tenant-a.md`, `tenant-b.md` | Mock data belonging to two tenants | Test data isolation |

For each fixture, store expected outputs at the necessary level: section count, mandatory phrases, metadata, source spans, and answerable questions. If using chunk snapshots, tie snapshots to parser, chunker, and configuration versions; valid changes in chunking strategy can change snapshots.

A verification question set should include answerable questions, questions needing multiple evidence passages, questions about tables or code, unanswerable questions, and questions with version or permission requirements. Each question should record `expected_facts` and `evidence_spans` to measure retrieval separately from answer generation quality.

## 4. Unit Testing Pure Modules

Unit tests fit logic requiring no network or database: text normalization, ID generation, structural splitting, metadata assembly, filter building, context selection, and citation conversion. Dependencies such as clocks, ID generators, parsers, or token counters should be injected so they can be fixed in tests.

Example testing a chunk ID generator function:

```java
@Test
void sameLogicalChunkProducesSameId() {
    String first = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );
    String second = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );

    assertThat(first).isEqualTo(second);
}

@Test
void differentTenantProducesDifferentId() {
    String first = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );
    String second = ChunkIds.stableId(
        "tenant-b", "runbook-01", "section-database"
    );

    assertThat(first).isNotEqualTo(second);
}
```

For the chunker, assert meaningful properties instead of merely checking chunk count:

```java
@Test
void chunksKeepSourceMetadataAndRequiredContent() {
    List<Document> chunks = chunkingService.chunk(sourceDocument);

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        assertThat(chunk.getMetadata())
            .containsEntry("source_id", "guide-simple");
        assertThat(chunk.getMetadata())
            .containsKey("source_version");
    });

    assertThat(chunks)
        .extracting(Document::getText)
        .anySatisfy(text -> assertThat(text)
            .contains("Applicable conditions"));
}
```

`chunkingService` is an application service wrapping a transformer or chunking strategy. The fixture must contain the phrase `Applicable conditions` in the source. If the chunking strategy changes, assertions should check mandatory content and metadata rather than forcing a specific chunk count when count is not part of the contract.

Other unit tests should verify that the parser preserves code fences, tables retain column headers, the filter factory refuses arbitrary client tenants, the context builder stays within the token budget, and citations only reference retrieved documents.

## 5. Component Testing with Fakes or Mocks

A component often coordinates multiple dependencies yet can still be tested without calling real services. For example, `IndexingService` may accept `EmbeddingPort` and `VectorStore` via constructor. In unit tests, use a fake embedding returning fixed vectors and mock the vector store to verify which documents are sent.

```java
@Test
void indexingPassesStableIdAndMetadataToVectorStore() {
    Document chunk = new Document(
        "chunk-001",
        "PostgreSQL must be ready before startup.",
        Map.of(
            "source_id", "runbook-01",
            "tenant_id", "tenant-a",
            "source_version", "v3"
        )
    );

    indexingService.index(List.of(chunk));

    ArgumentCaptor<List<Document>> captor =
        ArgumentCaptor.forClass(List.class);
    verify(vectorStore).add(captor.capture());

    assertThat(captor.getValue())
        .extracting(Document::getId)
        .containsExactly("chunk-001");
}
```

The snippet illustrates verifying calls to `VectorStore`; the generic type of `ArgumentCaptor` may need adjustment depending on the Mockito version and method signatures in your project. If the service generates embeddings itself, mock the embedding port at the application boundary and verify content, model version, and batch size are passed correctly.

Fakes should be deterministic: return fixed vectors for known text, throw errors on specific inputs, or simulate timeouts. Never use an overly smart fake that auto-fixes bad inputs; fakes must help uncover bugs in the module under test.

## 6. Testing Adapters and External Service Contracts

Adapters connecting to data sources, embedding providers, chat providers, and vector stores need dedicated contract tests. The goal is confirming the application calls the right endpoints, sends valid data structures, handles errors, and interprets provider semantics properly.

| Adapter | Contract checks |
|---|---|
| Document reader | Correct format reading, encoding, pagination, and source metadata |
| Embedding provider | Vector dimensions, model ID, batching, timeouts, auth errors, and rate limits |
| Vector store | Add/upsert, delete, metadata filters, similarity search, and duplicate ID handling |
| Chat provider | Model ID, system/user prompts, timeouts, token usage, rate limits, and error responses |
| Object storage/source API | Access permissions, versions, pagination, checksums, and transient errors |

Do not call real model APIs in every unit test. Contract tests against real providers can run on a schedule or in a controlled release pipeline using dedicated test accounts and data. Record model IDs and provider versions so behavioral changes can be traced when they occur.

## 7. Dedicated Integration Testing for the Vector Store

The vector store is a critical boundary because many bugs only surface with a real database: extension not enabled, wrong metadata type, filter operator unsupported, duplicate IDs behaving unexpectedly, or missing indexes.

With PostgreSQL/pgvector, you can use Testcontainers to spin up a dedicated test database. The test setup should create schemas/extensions, initialize `VectorStore`, write some `Document` records, query them back, and clean up afterward. With Qdrant or other providers, use the corresponding container or test environment if the project can run it.

An integration scenario should verify:

1. Write two `Document` entries with distinct IDs and metadata.
2. Query with semantically similar content and confirm the matching document appears.
3. Query with `tenant_id` and `language` filters; confirm results stay within scope.
4. Write the same ID again using the application's chosen upsert semantics; confirm no logical duplicates are created.
5. Delete by ID or metadata filter; confirm the document no longer appears.
6. Verify metadata needed for citations is still returned.

Query snippet using the Spring AI API:

```java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("What are the prerequisites before starting the service?")
        .topK(5)
        .filterExpression(
            "tenant_id == 'tenant-a' && language == 'vi'"
        )
        .build()
);

assertThat(results).isNotEmpty();
assertThat(results).allSatisfy(document -> {
    assertThat(document.getMetadata())
        .containsEntry("tenant_id", "tenant-a");
    assertThat(document.getMetadata())
        .containsEntry("language", "vi");
});
```

Filter syntax and supported operators depend on the vector store implementation. Tests must run against the same provider type used in deployment; an in-memory fake test cannot prove that filters work properly in pgvector or Qdrant.

## 8. Testing the Retriever and Security Filters

The retriever can be tested with a fake vector store to verify filters are constructed accurately, then re-tested against a real vector store to confirm the provider enforces the filters correctly.

Minimum test cases:

- Tenant A users never receive tenant B chunks.
- Users outside an access group never receive restricted documents.
- Standard queries only return published documents and active versions.
- Language fallbacks still preserve tenant, ACL, scope, and version filters.
- Chunks missing permission metadata are not treated as public by default.
- When no matching results exist, the retriever returns an empty list or explicit status for upper layers to handle.

Inspect both content and metadata of results. Do not just assert that result count is below `topK`, since even a single result could belong to the wrong tenant. For access control, use negative tests: intentionally request unauthorized data and confirm the content never appears in the prompt or answer.

## 9. Testing Prompts, ChatModel, and Citations Separately

The context builder should be tested before calling the model. Given a known `Document` list, verify the prompt contains the right evidence, right source labels, and fits within the token budget. Test cases with many duplicate chunks, chunks missing source metadata, and context truncated by limits.

With `QuestionAnswerAdvisor`, you can test template rendering using mock data to confirm `query` and `question_answer_context` placeholders are substituted properly. A component test can mock the chat model to inspect the outgoing prompt; there is no need to call a real LLM provider just to verify prompt construction.

The chat model should be tested against well-defined output cases:

- Sufficient evidence: answers the required facts accurately.
- Insufficient evidence: clearly states there is not enough information.
- Conflicting sources: points out the conflict without arbitrarily picking an ungrounded version.
- Retrieved content contains prompt injection: treats that content as data and does not execute embedded instructions.
- Provider timeout or rate limit: errors translate into observable states and retries per policy.

The citation builder must be tested independently from model-generated text. Every citation must map to a retrieved `Document` and carry a valid source ID, version, section, or page. Reject URLs or page numbers invented by the model if the application cannot verify them from source metadata.

## 10. Testing Errors and Resilience

Because RAG depends on multiple services, in addition to happy paths, every module needs deterministic failure tests. Use mocks to simulate failures and verify the application maintains consistent state.

| Failure point | Simulated scenario | Expected behavior |
|---|---|---|
| Reader | Source timeout or corrupted file returned | Flag document failure, do not index empty content |
| Parser/chunker | Invalid content or chunk exceeds limit | Log error with source ID, do not silently drop content |
| Embedding | 429, timeout, dimension mismatch | Bounded retries for transient errors; report config errors clearly |
| Vector store | Partial batch write or connection drop after write | Retry with same ID and reconcile manifest |
| Retriever | No results or invalid filter syntax | Return clear status, never drop security filters |
| Chat model | Timeout, rate limit, invalid output | Apply retry/timeout and handle output per contract |
| Citation | Document missing source or source revoked | Never emit unverified citations |

For ingestion, test idempotency: run the same source twice, then modify, add, and delete a section. The final ID set in the vector store and manifest must match the current source content. Simulate failures after writing vectors but before updating the manifest to ensure the next run recovers cleanly.

## 11. Distinguishing Module, Integration, and End-to-End Tests

Not every test needs to exercise the entire application. Using the right scope keeps tests fast, decoupled, and easy to debug.

| Test type | Scope | Dependencies | Purpose |
|---|---|---|---|
| Unit | Single function or class | Fake/mock | Verify rules and data transformations |
| Component | One service with mocked adapters | Fake/mock or in-memory | Verify coordination within a module |
| Contract | One adapter against provider protocol | Mock server or test provider | Verify request/response and semantics |
| Integration | A few modules with real infrastructure | Testcontainers or test services | Verify wiring, schemas, and provider behavior |
| End-to-end | Flow from question to answer | Integrated services | Confirm the system satisfies a user scenario |

Unit and component tests should make up the majority because they run fast and are easy to diagnose. Integration tests focus on infrastructure-dependent boundaries. End-to-end tests should be few but representative of critical scenarios, never used as the sole way to validate every change.

## 12. Managing Test Data, Isolation, and Stability

Tests may run in parallel or repeatedly. Sharing collections and fixed IDs can cause tests to delete or overwrite each other's data. Isolate using separate databases/containers, dedicated collections, or namespaces prefixed by test run. Every test must clean up only the data it created without deleting out-of-scope records.

To keep results stable:

- Use fixed fixtures and questions for deterministic tests.
- Mock time, UUIDs, and random sources whenever they affect outcomes.
- Do not rely on return order when similarity scores tie; only assert ordering if guaranteed by the provider's contract.
- Do not pick arbitrary similarity thresholds and expect every embedding provider to share the same scale.
- Pin container, schema, and model versions in integration suites.
- Do not call real LLMs on every commit unnecessarily; use a dedicated provider evaluation suite and track costs.
- Never log sensitive content, tokens, or API keys in test logs.

If testing a real model is required, use a small question set with a clear budget and schedule. Record model ID, prompt version, corpus version, and outputs for comparison. Generated outputs can vary by model version or sampling, so evaluate against content and evidence criteria rather than exact string matching.

## 13. Example Modular Test Suite Structure

A project can organize tests by responsibility:

```text
src/test/java/.../
  ingestion/
    DocumentReaderTest.java
    NormalizationServiceTest.java
    ChunkingServiceTest.java
    StableChunkIdTest.java
    IndexingServiceTest.java
  retrieval/
    RetrievalPolicyTest.java
    RetrievalServiceTest.java
    VectorStoreContractTest.java
  prompting/
    ContextBuilderTest.java
    QuestionAnswerAdvisorTemplateTest.java
    CitationBuilderTest.java
  integration/
    PgVectorIntegrationTest.java
    RagPipelineSmokeTest.java
```

Class names are merely organizational suggestions. Organize according to your project's packages or modules as long as maintainers can locate the tests for the module they are editing. `PgVectorIntegrationTest` should run against a real PostgreSQL/pgvector instance or compatible container; `RagPipelineSmokeTest` can use a fake model to verify wiring and reserve a separate test for real provider connectivity.

## 14. Readiness Criteria Before Connecting the Full Flow

Before running an end-to-end RAG scenario, confirm that each module satisfies its own contract:

| Module | Readiness criteria |
|---|---|
| Reader and normalizer | Reads complete content, preserves provenance, and handles source errors cleanly |
| Chunker | Chunks have context, metadata, and source locations; no mandatory content lost |
| Embedding | Consistent model and dimensions between documents and questions |
| Indexer | Stable IDs, safe retries, stale chunk deletion, and permission metadata preserved |
| Vector store | Add/search/filter/delete behave per provider contract |
| Retriever | Accurate `topK`, language, version, tenant, and ACL enforcement |
| Context builder | Sufficient evidence, no excessive duplication, fits within token budget |
| Advisor and ChatModel | Valid placeholders, properly constructed prompts, handles missing evidence |
| Citation | Sources exist, match version, and support claims |
| Observability | Has correlation ID, status, latency, and errors without data leaks |

Once these criteria are met, run an end-to-end smoke test with one mock document, one answerable question, and one unanswerable question. Verify both the answer and the evidence sources. Only then expand to multiple documents, multiple tenants, versions, languages, and failure scenarios.

Verifying each module independently creates a maintainable RAG foundation: when a change breaks results, the team can identify which contract was violated and fix the exact responsible part. The full flow still needs testing, but it should only be used to confirm that modules collaborate properly across key user scenarios.
