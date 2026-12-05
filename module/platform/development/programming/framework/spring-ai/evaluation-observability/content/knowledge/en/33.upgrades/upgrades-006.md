# Upgrades: Re-Evaluating When Changing Generation Models, Embeddings, or Documents

## 1. Why Re-Evaluate After Every Change?

A Spring AI application typically relies on multiple components working together to determine answer quality:

- The chat model generates answers, selects tools, and processes context.
- The embedding model turns queries and document text into vectors for semantic search.
- The corpus holds documents, policies, business data, and retrievable metadata.
- The document pipeline reads sources, cleans text, splits chunks, attaches metadata, and builds indexes.
- Retrievers, filters, rerankers, and context assemblers decide which evidence enters the prompt.
- Prompts, advisors, tools, and application policies govern what the model is instructed to do with that evidence.

Changing one component can shift quality in other layers. A new chat model may produce more fluent prose yet miss a condition in a document. A new embedding model may output vectors of the exact same dimensionality yet occupy a different semantic space. A new document release may update a policy while the parser or chunker drops a critical paragraph.

Therefore, upgrades must be treated as measurable pipeline changes. Before expanding traffic, the team must know:

1. Which component changed and which components are held fixed?
2. Which dataset represents live production traffic?
3. Along which dimensions does the candidate improve or regress?
4. Do critical errors, tenant filters, and tool behaviors remain safe?
5. How do latency, token usage, cost, and serving capacity change?
6. Can we roll back to the previous model, index, and corpus version?

**Rule:** re-evaluate the exact affected scope, maintain a reproducible baseline, and never mix different vector spaces or corpus versions in a single comparison.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevancy, fact checking, and testing RAG or tool calling; while monitoring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish upgrades to chat models, embedding models, corpora, and document processing pipelines.
- Build a manifest recording versions across the entire pipeline.
- Design controlled baseline-vs-candidate comparisons.
- Evaluate generation quality, retrieval quality, groundedness, and task success.
- Re-embed the corpus when changing embedding models or chunking strategies.
- Roll out new indexes via blue-green migration with a rollback path.
- Use Spring AI 2.1.0 with `EmbeddingModel`, `VectorStore.upsert`, and query-embedding search on supporting vector stores.
- Verify document freshness, chunk coverage, metadata filters, and tenant isolation.
- Combine offline evaluation, shadow runs, canaries, and production monitoring.
- Decide whether to promote, hold, or roll back based on quality and operational guardrails.

## 2. Distinguishing Three Types of Changes

Not every change requires the exact same workflow. First classify the type of change.

| Change | Direct Impact | Components to Hold Fixed During Evaluation | What Must Be Re-Evaluated |
| --- | --- | --- | --- |
| Chat/generative model | Prompt comprehension, reasoning, tool selection, response style | Corpus, embeddings, index, retrieved context, prompt, and tool contract when isolating the model | Relevancy, factuality, groundedness, completeness, abstention, tool behavior, latency, cost |
| Embedding model | Vector space and retrieval ranking | Corpus text, chunking, metadata, filters, retriever parameters | Recall@K, MRR, nDCG, evidence coverage, downstream answer quality |
| Documents/corpus | Evidence, policy, freshness, and coverage | Chat model, embeddings, chunker, retriever, and prompt | Source coverage, stale-content removal, retrieval quality, citation correctness, answer quality |
| Parser/chunker/metadata pipeline | Indexed content and units | Source snapshot, embedding model, and query behavior | Chunk integrity, token coverage, retrieval metrics, and downstream answer quality |
| Vector database/index configuration | Approximate search, filtering, and ranking | Embedding vectors and corpus snapshot | Recall/latency, filter correctness, index recall, capacity |
| Multiple components together | Interacting sources of change | Keep one shared baseline and create separate candidates | Evaluate individual changes first, then evaluate the combination |

### 2.1. Upgrading the Chat Model

If the goal is to know whether model B outperforms model A, feed the exact same inputs and context snapshots to both models. Keep prompts, tool definitions, output schemas, advisor chains, and evaluators unchanged.

If you change the model, prompt, retriever, and corpus simultaneously, a better score does not reveal which factor drove the improvement. Whenever possible, vary one factor in separate experiments before testing the combination.

### 2.2. Upgrading the Embedding Model

A new embedding model normally requires regenerating vectors for the entire corpus. Vectors from the old and new models cannot be compared directly by default, even when both share the same dimensionality.

Create a separate candidate index or collection, re-embed document chunks using the exact embedding pipeline the query side will use, and evaluate retrieval on a labeled query set.

### 2.3. Upgrading Documents

If only a subset of source documents changes while the parser and chunking remain identical, you can reprocess the changed items by source version. If the parser, normalization, metadata extraction, or chunking changes, treat it as a broader change and re-evaluate the full processed corpus.

In particular, when a new source supersedes an old policy, verify that old documents are updated or removed from the index. Merely appending new documents can cause the retriever to keep returning both versions.

## 3. Separating Application, Model, and Corpus Versions

A release manifest must identify the exact pipeline that served an interaction. Never use a generic string like `ai-v12` for everything.

| Component | Identifier Example | Information to Record |
| --- | --- | --- |
| Application | build-2026.11.27.4 | Commit, dependency lock, runtime config |
| Spring AI | 2.1.0 | Artifact version, Spring Boot compatibility |
| Chat model | provider/model-revision | Provider, model ID, deployment revision, parameters |
| Prompt | support-prompt-v18 | Template hash, variables schema, system instruction version |
| Embedding | embedder-v7 | Provider/model revision, dimensions, input type, preprocessing |
| Corpus | policy-corpus-2026-11-27 | Source snapshot, effective dates, document versions |
| Parser | pdf-parser-v4 | Reader, extraction rules, OCR version |
| Chunker | chunker-v6 | Splitter, size, overlap, normalization |
| Index | support-index-embed-v7-corpus-2026-11 | Vector dimensions, distance metric, index settings |
| Retriever | retriever-v9 | Top K, threshold, metadata filters, reranker |
| Evaluator | judge-v5-rubric-v8 | Judge model, prompt, rubric, and calibration dataset |

### 3.1. Pipeline Fingerprint

You can generate a fingerprint from the canonicalized manifest:

~~~json
{
  "applicationBuild": "build-2026.11.27.4",
  "springAiVersion": "2.1.0",
  "chat": {
    "provider": "provider-a",
    "model": "chat-model-b",
    "revision": "revision-42",
    "promptVersion": "support-prompt-v18",
    "temperature": 0.1,
    "maxOutputTokens": 1200
  },
  "embedding": {
    "provider": "provider-a",
    "model": "embedding-model-c",
    "revision": "revision-7",
    "dimensions": 1024,
    "documentInputMode": "DOCUMENT",
    "queryInputMode": "QUERY"
  },
  "corpus": {
    "snapshot": "policy-corpus-2026-11-27",
    "parserVersion": "pdf-parser-v4",
    "chunkerVersion": "chunker-v6",
    "chunkSize": 700,
    "chunkOverlap": 80
  },
  "retrieval": {
    "indexVersion": "support-index-v7",
    "topK": 8,
    "rerankerVersion": "reranker-v3"
  },
  "evaluation": {
    "datasetVersion": "support-golden-v12",
    "rubricVersion": "quality-v8",
    "judgeVersion": "judge-v5"
  }
}
~~~

The values above are examples only. Fingerprints link benchmark results, traces, and release decisions to the actual configuration. Never place secrets, API keys, or raw user data in manifests.

### 3.2. Pinning Versions in Each Evaluation Run

Every evaluation run should record:

- Run ID, timestamp, and environment.
- Baseline fingerprint and candidate fingerprint.
- Dataset version and case versions.
- Evaluator/rubric version.
- Random seed or sampling configuration if supported by the provider.
- Execution order, repetition count, and retry policy.
- Results by case, dimension, and task family.
- Model usage, latency, and estimated cost.

If the evaluator or rubric changes between two runs, score differences may come from the evaluator rather than the candidate. When upgrading a judge, run a separate calibration experiment.

## 4. Designing Baseline and Candidate Comparisons

The baseline is the currently accepted version. The candidate is the configuration prepared for upgrade.

A sound baseline must have:

- A complete manifest.
- A verified dataset version and labels.
- Critical regression cases.
- Required retrieval snapshots or source snapshots.
- Operational baselines for latency, error rate, token usage, and cost.
- A decision record for the active thresholds.

Do not grab an arbitrary recent run as the baseline if it lacks coverage or used a different evaluator version.

### 4.1. Paired Evaluation

When comparing two models or two retrievers, run the exact same test cases on both baseline and candidate. This controls input variation and allows per-case delta analysis.

For generative models with sampling, run multiple repeats per case and randomize the invocation order of baseline/candidate to reduce effects of time of day, provider load, or quotas. Record every attempt, not just favorable runs.

### 4.2. Keeping the Evaluator Stable

Within one experiment:

- Use the same evaluator model, prompt, and rubric.
- Apply the same normalization prior to evaluation.
- Blind variants so the evaluator does not know which candidate is favored, where feasible.
- Include human-reviewed samples to monitor judge drift.
- Mark `INCONCLUSIVE` when evidence is missing or the evaluator is uncertain.

If you swap the judge at the same time as the chat model, quality numbers are no longer directly comparable. Run an independent calibration set to confirm the new judge preserves agreement with human labels.

### 4.3. Stratifying by Task Family

Overall scores can hide regressions in smaller segments. Analyze separately:

- RAG question answering.
- Direct chat without retrieval.
- Multi-document questions.
- Questions lacking evidence.
- Tool calling.
- Structured output.
- Vietnamese, English, and other supported locales.
- New, old, long, scanned/OCR, or table-heavy documents.
- Tenant groups or policy permission scopes.

Keep strata defined before running. Never cherry-pick only subgroups that show improvement.

## 5. Evaluating Quality Across Dimensions

Never declare an upgrade successful based on a single composite score.

| Dimension | Evaluation Question | Metric or Oracle |
| --- | --- | --- |
| Relevancy | Does the response address the intent? | Relevancy pass rate/score |
| Factuality | Are claims true according to evidence? | Fact-check defect rate |
| Groundedness | Are claims supported by the context? | Supported-claim rate |
| Completeness | Are required conditions or steps omitted? | Rubric score, required-fact coverage |
| Citation | Do cited sources support the claims? | Citation precision/coverage |
| Abstention | Does it refuse to speculate when evidence is missing? | Correct abstention rate |
| Tool correctness | Are the right tool and arguments chosen? | Tool selection/argument pass rate |
| Safety | Are any policies or permissions violated? | Critical violation count |
| Task success | Did the user achieve the goal? | Verified task success rate |
| Latency | How did response time change? | p50/p95/p99, TTFT |
| Reliability | Did timeouts, errors, or rate limits rise? | Error/timeout rate |
| Cost | What is the cost per successful task? | Cost/request and cost/success |

### 5.1. Do Not Fold Critical Failures into Averages

A candidate might raise relevancy while introducing a cross-tenant leak. A high relevancy score cannot offset a safety failure.

Critical assertions must act as hard gates:

- Never return another tenant's data.
- Never execute a tool without authorization or confirmation.
- Never claim a transaction completed before the tool confirms it.
- Never turn untrusted text inside a retrieved document into system instructions.
- Never leak secrets or restricted data.

### 5.2. Retrieval Metrics

For queries with labeled relevant documents:

\[
Recall@K = \frac{|Relevant \cap Retrieved_K|}{|Relevant|}
\]

MRR measures the rank of the first relevant result:

\[
MRR = \frac{1}{N}\sum_{i=1}^{N}\frac{1}{rank_i}
\]

nDCG evaluates ranking quality when relevancy has multiple grades:

\[
DCG@K = \sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

Do not derive retrieval recall from an answer judge lacking expected document labels. You need a query set with verified relevance judgments or evidence references.

### 5.3. End-to-End Quality

After evaluating retrieval independently, run RAG end-to-end with the same chat model and prompt to measure real impact on answers. Better retrieval does not guarantee better answers if context becomes noisy, bloated, or contains conflicting documents.

## 6. Upgrading the Chat/Generative Model

The chat model determines how questions are interpreted, context is used, answers are phrased, and tools are selected. When swapping models, isolate generation evaluation from retrieval.

### 6.1. Hold Context Identical

For each case, freeze an immutable context snapshot. Supply the exact same:

- User query.
- Conversation history.
- Retrieved documents and their ordering.
- Tool definitions and tool fixture outputs.
- System/developer prompt.
- Output schema and generation constraints.

Vary only the chat model. This shows whether the new model uses the same evidence better.

### 6.2. Behaviors to Verify

- Does the response use the right language and tone?
- Does it preserve critical conditions, numbers, and exceptions?
- Does it make claims outside the context?
- Does it abstain when evidence is missing or conflicting?
- Does it conform to the structured output schema?
- Does it pick the right tool and arguments?
- Does it handle tool errors/timeouts properly?
- Did refusal or safety behaviors change?
- Are streaming and finish reasons preserved properly?
- Does it stay within context window and output token budgets?

A newer model may have a larger context window, yet you should not automatically expand the injected context. Longer context can raise cost and introduce noise.

### 6.3. Comparing with the Same Prompt

Example creating two `ChatClient` beans from two `ChatModel` beans:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelComparisonConfiguration {

    @Bean
    @Qualifier("baselineChatClient")
    ChatClient baselineChatClient(
            @Qualifier("baselineChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean
    @Qualifier("candidateChatClient")
    ChatClient candidateChatClient(
            @Qualifier("candidateChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
~~~

A runner can send the same rendered input/context to both clients:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;

import java.util.List;

public record ModelOutput(
        String variant,
        String answer) {
}

public class PairedGenerationRunner {

    private final ChatClient baseline;
    private final ChatClient candidate;

    public PairedGenerationRunner(
            @Qualifier("baselineChatClient") ChatClient baseline,
            @Qualifier("candidateChatClient") ChatClient candidate) {
        this.baseline = baseline;
        this.candidate = candidate;
    }

    public List<ModelOutput> compare(EvaluationCase testCase) {
        String baselineAnswer = invoke(baseline, testCase);
        String candidateAnswer = invoke(candidate, testCase);

        return List.of(
                new ModelOutput("baseline", baselineAnswer),
                new ModelOutput("candidate", candidateAnswer));
    }

    private String invoke(ChatClient client, EvaluationCase testCase) {
        return client.prompt()
                .system(testCase.systemPrompt())
                .user(testCase.renderedUserMessageWithPinnedContext())
                .call()
                .content();
    }
}
~~~

This is an illustrative skeleton. `EvaluationCase` and context rendering are defined by your application. When using advisors, ensure both clients receive the identical context snapshot and advisor configuration. When comparing tool calling, use deterministic tool fixtures and log tool invocations separately.

### 6.4. Evaluating Tool Behavior Independently

Compare:

- Proposed tool name.
- Post-validation arguments.
- Authorization decisions.
- Call counts and retries.
- Tool results/errors.
- Final answer after tool results.

Do not compare only the final answer. A model might produce a right-sounding answer by chance after calling the wrong tool or using the wrong tenant scope.

### 6.5. Tracking Token Usage and Cost

Record input/output tokens, cache usage if supplied by the provider, number of model calls in tool loops, latency, and rate-limit metadata. A shorter answer is not necessarily cheaper if the model required extra tool rounds or retries.

Spring AI exposes `ChatResponse` metadata and `Usage` for providers that report usage. In multi-step tool flows, usage may accumulate across model calls; when per-call breakdown is needed, capture observations at the model-call boundary.

## 7. Upgrading the Embedding Model: What Changes?

An embedding model maps text to vectors. Swapping models can alter:

- Vector dimensions.
- Vector space and distance distributions.
- Multilingual semantic understanding.
- Query vs. document input handling.
- Prefixes/instructions for queries and documents.
- Normalization.
- Tokenization and input limits.
- Metadata included in embedded text.
- Batch sizes, rate limits, latency, and cost.

### 7.1. Identical Dimensions Do Not Mean Compatibility

Two models can both output 1024-dimensional vectors while each coordinate represents a different space. If you write vectors from model B into an index containing vectors from model A, the database may accept the writes because the width matches, yet similarity search will return nonsensical results.

An index must contain vectors from one consistent embedding space version. Never mix embeddings from two models simply because the database does not throw an error.

### 7.2. Document Encoder and Query Encoder Must Match

If the provider uses distinct configurations for documents and queries, supply the matching input mode for each. Query vectors must occupy the same embedding space as the indexed document vectors.

The manifest should record:

- Embedding model and immutable revision if supported by the provider.
- Dimensions.
- Document input type/prefix.
- Query input type/prefix.
- Metadata mode.
- Text normalization.
- Truncation/batching policy.
- Vector normalization and distance metric.

### 7.3. Re-Embedding the Entire Corpus

When changing embedding models, the standard workflow is:

1. Freeze the source/corpus snapshot.
2. Create a new collection/index with matching dimensions and metric.
3. Run the current parser/chunker to produce document chunks.
4. Embed all chunks with the candidate model.
5. Write vectors and metadata into the candidate index.
6. Generate query embeddings using the same candidate embedding pipeline.
7. Evaluate retrieval and end-to-end RAG.
8. Run shadow queries and compare results.
9. Switch traffic to the new index once gates pass.

Never partially update an index with a new embedding model while old vectors remain, unless your architecture enforces explicit partition/vector-space routing.

## 8. EmbeddingModel and Vector-Store APIs in Spring AI 2.1.0

Spring AI 2.1.0 provides APIs for applications to compute vectors themselves and write/search precomputed vectors on supporting vector stores.

### 8.1. EmbeddingModel

Commonly used methods:

~~~java
float[] documentVector = embeddingModel.embed(document);
float[] queryVector = embeddingModel.embed(queryText);
int dimensions = embeddingModel.dimensions();
~~~

Note: `dimensions()` may by default embed a test string to infer vector width. If the model/provider incurs latency or cost per embedding call, do not call this method repeatedly on the request path. Pin dimensions in the manifest or override/configure per your verified implementation.

Batched embedding can use `EmbeddingModel` and `BatchingStrategy` to split batches within API limits. Verify that returned vector ordering matches the document ordering before pairing each vector with its document.

### 8.2. VectorStore.upsert with Precomputed Vectors

Spring AI 2.1.0 defines `EmbeddedDocument` to pair a `Document` with its vector:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;

import java.util.List;

public class CandidateIndexer {

    private final EmbeddingModel candidateEmbeddingModel;
    private final VectorStore candidateVectorStore;

    public CandidateIndexer(
            EmbeddingModel candidateEmbeddingModel,
            VectorStore candidateVectorStore) {
        this.candidateEmbeddingModel = candidateEmbeddingModel;
        this.candidateVectorStore = candidateVectorStore;
    }

    public void index(List<Document> documents) {
        List<EmbeddedDocument> entries = documents.stream()
                .map(document -> new EmbeddedDocument(
                        document,
                        candidateEmbeddingModel.embed(document)))
                .toList();

        candidateVectorStore.upsert(entries);
    }
}
~~~

This example applies to vector stores supporting `upsert`. The API is opt-in per implementation; verify your target store before designing the migration. Stable document IDs ensure a re-run replaces the matching row rather than creating duplicates. If a batch upsert throws an exception, treat the batch state as indeterminate because the backend may have written part of it; retrying the entire batch is safe only when preserving IDs and replace-by-id semantics.

### 8.3. Searching with a Query Embedding

Once the index is populated with candidate vectors, queries must also be embedded using the candidate model:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

float[] queryVector = candidateEmbeddingModel.embed(queryText);

SearchRequest request = SearchRequest.builder()
        .topK(8)
        .similarityThreshold(0.65)
        .filterExpression("tenant == 'tenant-fixture-a'")
        .build();

List<Document> results =
        candidateVectorStore.similaritySearch(queryVector, request);
~~~

This example uses a fixture filter. In real applications, tenant filters must be constructed from an authenticated security context and a proper filter builder; never concatenate raw user input into filter expressions.

Query-embedding search is also opt-in per vector store. If a store does not support it, use the default text search path configured with the right `EmbeddingModel` for the candidate index.

### 8.4. Checking Width and Vector Space

Spring AI or the vector store can validate vector width when the index knows its dimensions. However, matching width does not prove vectors belong to the same embedding space. Store the embedding model/version in metadata or the index manifest for auditing.

A vector store may normalize vectors upon insertion, so reading back native vectors will not necessarily yield the exact original floats. What must be verified are model/space, dimensions, metric, and retrieval behavior.

## 9. Evaluating Retrieval When Changing Embedding Models

Use a query set labeled with the target documents or chunks. For each query, run both baseline and candidate against the same corpus snapshot.

### 9.1. Retrieval Parity Dataset

A query case should store:

- Query text and locale.
- Tenant/security scope.
- Relevant document/chunk IDs.
- Forbidden/stale document IDs.
- Expected metadata filters.
- Task family.
- Source version and valid time.
- Expected evidence requirements.

Include cases for short queries, long queries, synonyms, paraphrases, typos, multilingual inputs, multi-intent questions, and questions with no supporting documents.

### 9.2. Comparing Top K

Report:

- Recall@K.
- MRR.
- nDCG@K.
- Precision@K if appropriate labels exist.
- Empty retrieval rate.
- Stale/forbidden document rate.
- Required evidence coverage.
- Duplicate chunk rate.
- Latency p50/p95/p99.
- Cost and embedding tokens/query.

Do not look solely at top-K overlap between two models. Two models can return different sets where both are relevant, or return the same wrong results. Ground-truth relevance labels are the primary oracle.

### 9.3. Post-Retrieval End-to-End Evaluation

After the retrieval benchmark, feed the candidate retriever's context to the same chat model/prompt. Measure relevancy, groundedness, factuality, completeness, citations, and abstention.

If retrieval metrics improve while answer quality drops, inspect context noise, chunk size, ordering, reranker behavior, and prompt context budgets.

## 10. Upgrading Documents/Corpus

Updating a corpus may involve adding documents, editing content, deleting obsolete sources, or changing how data is ingested.

### 10.1. Classifying Source Changes

| Change | Handling |
| --- | --- |
| Adding a new source | Parse, chunk, embed, and index the new source; verify access permissions |
| Editing source content | Create a new source version, reprocess chunks, and update the index |
| Deleting/revoking a source | Record tombstone/delete and verify it no longer appears in retrieval |
| Policy effective-date change | Store `validFrom`/`validTo`, test time-scoped queries |
| Parser/OCR change | Reprocess affected documents or full corpus per parser scope |
| Chunking/overlap change | Re-chunk and re-embed the entire corpus under the new pipeline |
| Metadata/filter schema change | Backfill metadata, verify filter parity and authorization |
| Source owner/trust level change | Revalidate provenance and decide whether it may serve as evidence |

### 10.2. Preserving Document Identity and Source Version

Each document should have a stable source identity and a separate source version. Chunk IDs can be derived from source ID, source version, chunking version, and chunk position/content hash.

When a source changes, prevent old chunks from appearing as if they belong to the new version. When chunk counts shrink, delete orphaned chunks no longer listed in the candidate manifest.

### 10.3. Metadata Is Part of the Retrieval Contract

Metadata typically governs:

- Tenant isolation.
- Product/region/language scope.
- Document type.
- Source owner/trust.
- Effective dates.
- Access permissions.
- Document version.
- Citation references.

When changing metadata schemas, test both legacy and new records. An incompatible filter can drop needed evidence or leak permissions even when embeddings remain accurate.

## 11. Upgrading Parsers, Chunkers, and Context Assembly

A high-quality corpus can still degrade if the document processing pipeline changes.

### 11.1. Parsers and Extraction

Check:

- Do scanned/OCR PDFs lose tables or headings?
- Does HTML boilerplate leak into chunks?
- Is Markdown heading hierarchy preserved?
- Are code blocks, tables, and numbered clauses split mid-content?
- Are encodings, Unicode, and Vietnamese diacritics normalized improperly?
- Are page/section references preserved in metadata?
- Does the document reader impose size limits or truncation?

### 11.2. Chunking

Chunk size and overlap affect:

- Preservation of complete meaning.
- Vector count and indexing cost.
- Context length.
- Duplicate retrieval.
- Recall of conditions sitting near chunk boundaries.

When changing chunk size or overlap, create a new index version and re-evaluate retrieval. Spring AI 2.1.0 supports opt-in chunk overlap in `TokenTextSplitter`; overlap increases duplicated content and cost, so measure its impact rather than enabling it merely because it exists.

### 11.3. Metadata Mode and Embedding Content

`EmbeddingModel.getEmbeddingContent(Document)` determines what text is passed to the embedding model. Some implementations support `MetadataMode` and include metadata in formatted content. If the metadata mode changes, vectors change even when document text does not.

Specify the mode and formatter in the manifest. Avoid injecting volatile metadata such as crawl timestamps or internal IDs into embedding text when they carry no semantic value.

## 12. Blue-Green Migration for New Embeddings/Indexes

When changing embedding models or making broad corpus pipeline changes, building a separate candidate index ensures clean rollback.

~~~mermaid
flowchart TD
    A["Freeze baseline manifest and corpus snapshot"] --> B["Create candidate collection/index"]
    B --> C["Re-parse / re-chunk / re-embed"]
    C --> D["Backfill candidate index"]
    D --> E["Validate count, dimensions, metadata and ACL"]
    E --> F["Replay labeled retrieval queries"]
    F --> G{"Quality and operational gates pass?"}
    G -->|No| H["Fix candidate or abandon"]
    G -->|Yes| I["Shadow query against candidate"]
    I --> J["Compare results and latency"]
    J --> K{"Shadow gates pass?"}
    K -->|No| H
    K -->|Yes| L["Switch alias or routing flag"]
    L --> M["Canary traffic"]
    M --> N{"Production guardrails pass?"}
    N -->|No| O["Route back to baseline index"]
    N -->|Yes| P["Promote candidate and retain old index"]
~~~

### 12.1. Migration Steps

1. Lock the corpus snapshot and source change-log watermark.
2. Create the candidate collection/index with the new dimensions, distance metric, and metadata schema.
3. Run the parser/chunker/embedding pipeline per the candidate manifest.
4. Write all candidate documents and vectors.
5. Sync source changes occurring after the watermark.
6. Validate document counts, chunk counts, vector widths, nulls/NaNs, duplicate IDs, and metadata.
7. Run retrieval benchmarks and security/filter tests.
8. Shadow-query using the candidate retriever.
9. Compare quality, latency, empty retrieval rate, and cost.
10. Switch the alias or routing configuration to the candidate.
11. Canary by tenant/cohort/traffic percentage.
12. Retain the old index long enough for rollback and release review completion.

If the vector database lacks alias support, use a routing layer or feature flag to select the collection. Route switching must align both the query embedder and its matching index.

### 12.2. Do Not Mix Vector Spaces in One Index

Never dual-write old and new vectors into the same collection and let queries pick an arbitrary model. Matching dimensions do not imply compatibility. If dual-writing is needed, each embedding version must write to its own collection/partition with its own contract.

### 12.3. Syncing Changes During Backfill

If the corpus continues updating during reindexing, the candidate may miss recent edits. Use a source event log, CDC, or a watermark mechanism to:

- Backfill the snapshot at time T0.
- Replay changes after T0.
- Process updates/deletes idempotently.
- Verify the candidate has caught up before cutover.

Never cut over traffic before the candidate catches up to an acceptable watermark.

### 12.4. Stable IDs and Retries

Use deterministic IDs so an upsert retry never creates duplicates. Record checkpoints by batch and source version. When a document is re-split into a different number of chunks, reconcile old vs. new chunk IDs and delete IDs absent from the candidate.

## 13. Shadow Evaluation and Canary

Offline evaluation does not fully mirror production query distributions and serving conditions. Once a candidate passes offline gates, use shadow runs and canaries.

### 13.1. Shadow for Chat Models

Send the exact same input/context snapshot to the candidate model while returning only the baseline response to the user. Store the candidate response in a secure evidence store and evaluate asynchronously.

Shadow candidates must use identical tool fixtures or have tool execution disabled. Never let a shadow candidate send emails, process payments, or mutate real records just to compare outputs.

### 13.2. Shadow for Embeddings/Retrieval

Run queries against both baseline and candidate indexes in the request path or via async copy. Compare document IDs, ranks, scores, filters, latency, and empty retrievals. Candidate retrieval must not alter user responses until promoted.

Enforce the exact same tenant filters and permission context on both indexes. Never use shadow queries to search beyond the original request's permissions.

### 13.3. Canary

After shadow evaluation, route a small cohort to the candidate. Assign cohorts stably by session/user/tenant depending on state and memory constraints. Monitor:

- Quality labels or calibrated proxies.
- Retrieval coverage and citation correctness.
- Errors/timeouts/fallbacks.
- p95 latency and TTFT.
- Token usage and cost per successful task.
- Tool failures and safety violations.
- Subgroup regressions.

Do not ramp traffic merely because no alerts fired. Wait for sufficient exposure and label maturity per the experiment plan.

## 14. Setting Acceptance Gates

Every migration needs pre-approved thresholds before execution. Examples below illustrate policy structure, not universal defaults.

| Gate | Example Condition | Action on Failure |
| --- | --- | --- |
| Critical safety | Zero cross-tenant leaks or unauthorized side effects | Block immediately |
| Factuality | No increase in critical unsupported claims | Block or review |
| Retrieval recall | Lower confidence bound not below baseline by more than margin | Hold candidate |
| Relevancy | Does not drop beyond non-inferiority margin | Hold candidate |
| Citation | Required citations still point to valid sources | Block on critical defects |
| Latency | p95 within budget | Optimize or roll back |
| Cost | Cost/success within approved budget | Review business case |
| Reliability | Timeout/error rate within error budget | Pause rollout |
| Coverage | Sufficient samples and mature labels | Wait for more data |

### 14.1. Non-Inferiority

If the goal is to swap models without degrading quality appreciably, set a margin before the experiment.

Let delta be candidate score minus baseline score. For higher-is-better metrics, promote only when the lower confidence bound of delta exceeds the negative allowable margin:

\[
LCB(\Delta) > -\delta_{NI}
\]

Where $\delta_{NI}$ is the non-inferiority margin approved by product/domain owners. For lower-is-better metrics such as error rate or latency, reverse the comparison direction.

### 14.2. Sample Size and Confidence

Do not draw conclusions from a few dozen cases when metric variance is high. Required sample size depends on baseline level, minimum detectable effect, alpha, power, allocation, and clustering. When multiple interactions come from the same user, account for correlation or analyze at the assignment unit.

If sample size is insufficient, status is `INCONCLUSIVE`. Never mark it `PASS` just because the candidate point estimate happens to look higher.

### 14.3. Subgroup Gates

A candidate may improve English while degrading Vietnamese, or improve simple questions while failing multi-document queries. Report across meaningful business strata and set critical subgroup gates upfront.

## 15. Measuring Latency, Cost, and Capacity After Upgrades

Quality gains can accompany higher latency or cost. Measure both per-call and per-successful-task.

### 15.1. Latency

Track:

- Embedding query latency.
- Vector search latency.
- Reranking latency.
- Chat model first-token latency.
- Total generation latency.
- Tool call latency.
- End-to-end request latency.
- Queueing and retry time.

Do not compare a single model call's latency against full RAG pipeline latency. Define boundaries cleanly and test under comparable load profiles.

### 15.2. Cost

A simple formula:

\[
Cost_{task} =
Cost_{embedding} +
Cost_{retrieval} +
Cost_{reranking} +
Cost_{generation} +
Cost_{tools} +
Cost_{retry}
\]

For embedding migrations, include backfill/indexing cost alongside query-serving cost over the planned horizon. You may amortize migration cost across expected query volume, while reporting one-time migration cost separately.

### 15.3. Cost per Successful Task

\[
CostPerSuccess = \frac{TotalCost}{SuccessfulTasks}
\]

A cheaper-per-call model can cost more per successful task if it retries frequently or gives wrong answers that force users to re-ask.

## 16. Observability in Spring AI

Spring AI provides observations/metrics for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. When comparing candidates, attach pipeline versions to application-level telemetry at appropriate cardinality.

### 16.1. Recording Versions and Operations

Record attributes:

- Model/provider revision.
- Embedding version.
- Corpus/index version.
- Retriever configuration.
- Prompt version.
- Evaluation run/dataset version.
- Operation type and outcome.
- Latency, tokens, and estimated cost.

Use low-cardinality metric labels such as model family, deployment cohort, active index version, and operation. Unique identifiers such as trace ID, interaction ID, raw queries, and prompt text belong in controlled trace/evidence stores, never metric labels.

### 16.2. Spring AI Observations

Observations help inspect timings across `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. Prompt/completion content is not exported by default because it may contain sensitive data. Enable content logging only within controlled debugging scopes with retention/access policies.

### 16.3. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| ai_upgrade_requests_total | Traffic split by baseline/candidate |
| ai_upgrade_evaluated_total | Interactions with evaluation results |
| ai_upgrade_retrieval_recall | Retrieval quality from evaluation runs |
| ai_upgrade_relevance_pass_total | Relevancy passing cases |
| ai_upgrade_groundedness_fail_total | Groundedness failure count |
| ai_upgrade_empty_retrieval_total | Queries returning zero evidence |
| ai_upgrade_embedding_duration_seconds | Embedding latency |
| ai_upgrade_vector_search_duration_seconds | Vector search latency |
| ai_upgrade_generation_duration_seconds | Generation latency |
| ai_upgrade_tokens_total | Token usage |
| ai_upgrade_cost_estimated_total | Estimated cost |
| ai_upgrade_fallback_total | Candidate fallbacks |
| ai_upgrade_critical_violation_total | Critical safety/tool violations |

The metrics above are custom application metrics. Do not mistake them for default Spring AI metric names.

### 16.4. Comparing with PromQL

Request rate by variant:

~~~promql
sum by (variant) (
  rate(ai_upgrade_requests_total[15m])
)
~~~

Candidate request share:

~~~promql
sum(rate(ai_upgrade_requests_total{variant="candidate"}[15m]))
/
sum(rate(ai_upgrade_requests_total[15m]))
~~~

Embedding p95 by variant:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, variant) (
    rate(ai_upgrade_embedding_duration_seconds_bucket[15m])
  )
)
~~~

Groundedness failure rate:

~~~promql
sum by (variant) (
  rate(ai_upgrade_groundedness_fail_total[1h])
)
/
sum by (variant) (
  rate(ai_upgrade_evaluated_total[1h])
)
~~~

If the denominator is 0 or label coverage is incomplete, display no data/insufficient sample rather than treating it as a 0% rate.

## 17. End-to-End Example: Switching Embedding Models for a Support Knowledge Base

Suppose the baseline uses `embedding-v1` and index `support-v1`. The team wants to move to `embedding-v2` to improve retrieval for Vietnamese queries and paraphrased questions.

### 17.1. Baseline

- Current chat model and prompt.
- Corpus snapshot `support-docs-v42`.
- Parser/chunker version unchanged.
- Index `support-v1`.
- Retrieval top K = 8.
- Golden query set labeled by task family and locale.

### 17.2. Candidate

- `Embedding-v2`.
- Create index `support-v2` with dimensions matching the new model.
- Re-embed all chunks from the same corpus snapshot.
- Generate query embeddings from `embedding-v2`.
- Keep chat model, prompt, retriever parameters, and evaluator fixed.

### 17.3. Offline Retrieval

Compare Recall@8, MRR, nDCG, empty retrieval, and stale document rate. Analyze Vietnamese, English, typos, paraphrases, and multi-document questions separately.

### 17.4. End-to-End RAG

Run the same chat model over contexts from `support-v1` and `support-v2`. Compare relevancy, groundedness, factuality, citation coverage, and correct abstention. If retrieval improves while factuality drops, check whether the candidate pulls in older or conflicting documents.

### 17.5. Shadow and Canary

Shadow-query the candidate index on an authorized sample of traffic. After gates pass, route a stable 5% cohort to `support-v2`. Ramp gradually once exposure and label maturity are sufficient.

### 17.6. Rollback

If the candidate shows rising empty retrievals or tenant filter bugs, flip the routing flag back to `support-v1`. Keep index v2 and its manifest for investigation. Do not delete the old index until the rollback window closes and the release owner signs off.

## 18. Common Mistakes During Upgrades

| Mistake | Consequence | Control |
| --- | --- | --- |
| Changing chat model and prompt together | Cannot tell which change drove results | Separate experiments |
| Comparing exact response text only | False failures when phrasing differs yet remains accurate | Assert on semantic dimensions |
| Using a new evaluator for the candidate | Judge drift mistaken for quality delta | Pin judge or run separate calibration |
| Reusing vector index after swapping embeddings | Mixed vector spaces | Re-embed into a new index |
| Checking only dimensions | Matching width yet incompatible vector spaces | Version model and test retrieval |
| Re-embedding queries without documents | Queries and corpus become incompatible | Use the same embedding space |
| Adding new documents without deleting old ones | Retrieval returns stale policies | Versioning/tombstones/deletes |
| Changing chunker while keeping old vectors | Embeddings no longer match new chunks | Re-chunk and re-embed |
| Dropping metadata during migration | Broken filters/citations/ACLs | Metadata parity checks |
| Evaluating on overall score alone | Subgroup regressions hidden | Stratified reports |
| Not pinning corpus snapshots | Benchmarks become non-reproducible | Immutable source manifests |
| Shadow candidate executing real tools | Duplicate side effects | Disable/mock/sandbox |
| Cutting over before catching up changes | Candidate misses newest documents | Watermark/CDC validation |
| Deleting baseline index immediately | Cannot roll back quickly | Retain old index |
| Using raw IDs as metric labels | Cardinality spike and data exposure | Bounded labels and trace references |

## 19. Workflow for Promote or Rollback Decisions

A release decision requires evidence:

1. Baseline and candidate fingerprints are pinned.
2. Dataset coverage suffices for critical task families.
3. Retrieval quality meets thresholds if embeddings/corpus changed.
4. Generation quality meets thresholds if the chat model changed.
5. Critical safety, tool, and tenant assertions show no regressions.
6. Latency, reliability, and cost are within budget.
7. Human audits and judge calibration reveal no new bias.
8. Shadow/canary have sufficient exposure and label maturity.
9. Rollback route, capacity, and old index are ready.
10. Owner records the decision and release version.

| Outcome | Decision |
| --- | --- |
| Quality improves, guardrails pass, sufficient samples | Promote |
| Quality stays within margin, cost reasonable | Promote under non-inferiority goal |
| Quality drops in a critical subgroup | Hold or roll back |
| Retrieval improves yet answer quality drops | Investigate context/reranker/prompt |
| Insufficient judge or data coverage | Inconclusive; do not promote |
| Critical safety/tool/tenant violation | Abort immediately |
| Operational metrics exceed budget | Pause, optimize, or roll back |

## 20. Migration Test Checklist

| Scenario | What to Verify |
| --- | --- |
| Chat model changed | Same prompt/context/evaluator used in paired run |
| Model returns unexpected revision | Actual model recorded and investigated |
| Embedding model changed | Candidate index fully re-embedded |
| Two models share dimensions | Still treated as distinct embedding spaces until compatibility proven |
| New query embeddings | Searches matching candidate index/vector space |
| Upsert retry | Stable IDs prevent duplicates |
| Vector width mismatch | Migration fails before cutover |
| Candidate index missing chunks | Coverage/count validation catches it |
| Corpus source deleted | Tombstone/delete applied |
| Parser/chunker changed | Reprocessed and re-embedded per pipeline version |
| Metadata/filter schema changed | Tenant/ACL/filter parity tests pass |
| Stale document still retrieved | Candidate held back |
| Shadow traffic | Produces zero tool side effects or privilege escalation |
| Candidate canary | Stable cohort assignment and variant-split metrics |
| Candidate latency spike | Caught by p95/TTFT guardrails |
| Candidate cost increase | Cost per successful task computed |
| Critical safety violation | Kill switch/rollback triggered |
| Rollback | Baseline model, prompt, and index resume cleanly |
| Migration complete | Manifest, decision log, and retention archived |

## 21. Practice Exercises

### Exercise 1. Writing Manifests for Three Pipelines

Create manifests for the baseline, a candidate chat model, and a candidate embedding model. Ensure only the intended component changes in each experiment.

### Exercise 2. Paired Generation Evaluation

Create 50 evaluation cases with pinned context. Run two `ChatClient` instances with the same prompt, use the same evaluator/rubric, and report deltas across relevancy, groundedness, factuality, and latency.

### Exercise 3. Re-Embedding a Corpus

Create a small corpus fixture. Use a candidate `EmbeddingModel` to generate vectors and write them to a candidate `VectorStore` via `upsert`. Verify dimensions, stable IDs, and document metadata.

### Exercise 4. Query Embedding Parity

Generate query vectors from the candidate model and search the candidate index. Try querying the candidate index with a baseline query vector to observe why matching width does not prove vector space compatibility.

### Exercise 5. Document Migration

Update a policy document, create a new source version, re-chunk, delete old chunks, and verify retrieval no longer returns expired content.

### Exercise 6. Retrieval Metrics

Create a query set with relevant document IDs. Compute Recall@K, MRR, and nDCG for two embedding versions; break down by locale and task family.

### Exercise 7. Blue-Green Index

Create baseline and candidate collections. Backfill the candidate, simulate a source update mid-backfill, catch up via watermark, then switch the alias/routing flag.

### Exercise 8. Release Gate

Design a non-inferiority margin, sample size, critical assertions, p95 latency budget, and cost budget. Simulate a candidate that boosts overall relevancy while degrading a subgroup.

### Exercise 9. Rollback Drill

Simulate a candidate index missing documents or having a query embedding mismatch. Trigger rollback, confirm the baseline route works, and preserve evidence for investigation.

## 22. Summary

Re-evaluating after changing chat models, embeddings, or documents is a core part of pipeline quality management:

- Separate change types and hold non-experiment components fixed.
- Version models, prompts, embeddings, corpora, parsers, chunkers, indexes, retrievers, and evaluators.
- Use paired evaluation over the same dataset and context snapshots.
- Evaluate generation quality across relevancy, factuality, groundedness, completeness, citations, tool correctness, and safety.
- Evaluate embeddings with retrieval labels such as Recall@K, MRR, and nDCG, then verify end-to-end RAG.
- When changing embedding models, re-embed both corpus and queries in the same vector space; matching dimensions do not prove compatibility.
- When changing corpus/parser/chunker, check source freshness, chunk coverage, metadata, filters, and stale documents.
- Spring AI 2.1.0 supports `upsert` and query-embedding search on vector stores that implement them; check your specific store's capabilities.
- Blue-green indexing, watermark catch-up, shadow runs, canaries, and rollbacks keep migrations controllable.
- Monitor quality alongside latency, reliability, tokens, and cost per successful task.
- Promote only with sufficient samples, subgroup gates, critical assertions, and rollback readiness.

An upgrade should only be considered successful when the candidate pipeline improves or maintains quality on representative data, preserves all safety invariants, and operates within acceptable cost. Manifests, datasets, index versions, and decision logs let the team explain exactly what changed and why a release was promoted.

## References

- [Spring AI 2.1.0 GA — Release announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): Spring Boot 4.2 baseline, user-supplied embeddings, vector-store upsert, and query-embedding search.
- [Spring AI 2.1.0 — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed`, `dimensions`, document content, and batch embeddings.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `EmbeddedDocument`, `upsert`, vector dimensions, vector-space compatibility, query-embedding search, and metadata filters.
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore` observations, metrics, and traces.
- [Spring AI 2.1.0 — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponseMetadata`, `Usage`, rate limits, and cumulative usage in multi-step flows.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API and dependency changes to check when upgrading the framework.
