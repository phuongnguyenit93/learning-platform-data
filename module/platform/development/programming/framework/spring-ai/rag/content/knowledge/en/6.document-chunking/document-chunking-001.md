# Why Chunking Is Needed for Embeddings and Context Windows

In a **SPRING_AI_RAG** application, source documents are often much longer than the amount of text a single embedding call or a single prompt can process effectively. If you turn an entire document into a single vector, that vector has to represent multiple topics and important details can get blended together. If you put the entire document into a prompt, the application can easily exceed the context limit, increase cost, and make it harder for the model to focus on the necessary evidence.

Chunking solves two related but distinct problems. At the embedding step, chunks create semantic units small enough for a vector to represent a specific idea or topic. At the retrieval and answer-generation step, chunks create units of evidence that can be selectively retrieved, ranked, and placed into the model's context window. Good chunk design helps retrieve the right information while preserving enough context to understand it.

## 1. Where Does Chunking Fit in the RAG Pipeline?

An ingestion pipeline typically reads the source, normalizes the content, splits it into chunks, attaches metadata, generates embeddings, and stores the content along with its vectors in a vector store. When a user asks a question, the system embeds the query, retrieves the nearest chunks, post-processes the results, and passes only the relevant evidence into the prompt.

```mermaid
flowchart TD
    A[Long source document] --> B[Read and normalize]
    B --> C[Split by structure and token limit]
    C --> D[Chunks + source metadata]
    D --> E[Generate embedding per chunk]
    E --> F[Vector store]
    Q[Question] --> QE[Query embedding]
    QE --> R[Retrieve candidates]
    F --> R
    R --> P[Deduplicate and rank]
    P --> K[Select chunks within context budget]
    K --> L[Prompt and language model]
    L --> O[Grounded answer with evidence]
```

Chunking must happen before generating embeddings for the segments. If you change the chunking rules after indexing, existing vectors no longer correspond to the new content units; you must regenerate embeddings and update the index for the affected document set.

## 2. Why Not Embed an Entire Document Into One Vector?

An embedding model converts a piece of text into a numeric vector to compare semantic similarity. Each model has its own input limit measured in tokens. Long documents may exceed this limit and be rejected or truncated. Even when a document fits within the limit, a single vector still has to summarize multiple topics into one representation.

For example, an operations guide contains sections on authentication, network configuration, error handling, and backups. A user asks about `Retry-After` when an API returns HTTP 429. If there is only one vector for the whole document, the document's embedding reflects all those topics simultaneously. The vector may not sufficiently distinguish the rate-limiting section from the rest. Retrieving by a single general vector also returns either the whole document or a large unit, forcing the application to pull in a lot of irrelevant content.

Splitting the document into clearly scoped chunks allows the system to separately index the "handling HTTP 429" section, the authentication section, and the backup section. A query about `Retry-After` can find the exact relevant chunk without putting the entire guide into the prompt.

Document-level embeddings can still be useful as a coarse index layer to locate candidate documents, or when a document is inherently very short and covers only one topic. For RAG that needs to cite specific passages, chunk-level vectors are usually a better fit.

## 3. Why Are Chunks Needed for the Context Window?

The context window is the number of tokens a model can accept in a single processing turn. This limit must hold the entire input prompt, including system instructions, conversation history, the user question, retrieved documents, output formatting instructions, and sometimes tool definitions. Answer generation also requires its own token budget according to model and API limits.

If you place an entire long document into the prompt, the application may:

- Exceed the context limit and receive an error from the model provider.
- Have content truncated, causing critical evidence at the end of the document to disappear.
- Increase input token counts, latency, and cost per request.
- Include too many irrelevant passages in the prompt, making it hard for the model to focus or causing it to conflate different rules.
- Increase the risk of untrusted content inside a document influencing the model's instructions.

Chunking enables retrieving just a small subset of passages likely to answer the question. The system can rank, deduplicate, cap length, and order them before building the prompt.

Illustrative context budget example:

| Component | Assumed Token Budget |
| --- | ---: |
| System prompt and output rules | 700 |
| Question and conversation history | 500 |
| Expected response | 1,200 |
| Budget for retrieved content | 3,600 |
| **Total** | **6,000** |

If each chunk is about 600 tokens, four chunks occupy around 2,400 tokens; six chunks occupy around 3,600 tokens. In practice, the system must also account for metadata, delimiters, and the actual token count after assembling the prompt. These numbers are only a budgeting example; context windows, tokenizer counting rules, and output limits vary by model.

Therefore, you cannot simply set `topK = 10` and assume the prompt will always fit. You must simultaneously control chunk size, chunk count, the token allocation for history, and the token allocation for the answer.

## 4. How Does Chunk Size Affect Quality?

Chunk size is typically measured in tokens; you should not assume character count is an accurate proxy. A Vietnamese string, an English string, source code, or a table can be split by a tokenizer into very different numbers of tokens even with the same character length. When choosing a size, consider both the embedding model's input limit and the chat model's context limit.

| Relative Size | Advantages | Risks |
| --- | --- | --- |
| Small (around 100–300 tokens) | Focused content, precise retrieval of small details | Missing definitions or accompanying conditions; creates many vectors; increases risk of fragmented results |
| Medium (around 300–800 tokens) | Often balances topic focus and context | Can still cut across tables, explanations, or a workflow step |
| Large (around 800–1,500+ tokens) | Preserves extended reasoning and surrounding context | Vector represents multiple ideas; less precise retrieval; consumes more prompt tokens |

These are initial experimental ranges, not mandatory standards. An FAQ document with short answers can use small chunks. A business workflow with many conditions and exceptions may need larger chunks to preserve full meaning. Source code usually needs to be split by class, method, or logical block rather than arbitrarily cut by token count.

### Chunks Too Small

Suppose a document states: "When the server returns HTTP 429, the client must wait according to `Retry-After`; if the header is absent, the client uses exponential backoff with jitter and limits the number of retries." If split into chunks containing only a short sentence or phrase, retrieval might return the "use exponential backoff" segment while omitting the condition "if the header is absent." The model may misinterpret the precedence order.

Small chunks also increase the number of vectors to store and candidates to rank. If an answer requires combining multiple adjacent segments, the application must reassemble them before passing them to the prompt.

### Chunks Too Large

If an entire guide chapter covering authentication, rate limiting, and troubleshooting is combined into a single chunk, a question about a specific header may retrieve a large passage full of unrelated content. Putting several large chunks into the prompt quickly exhausts the context, and the critical evidence can get buried in extraneous text.

### How to Choose an Initial Size

You can start around 500–800 tokens for prose documentation, then test smaller and larger settings on a representative set of questions. Set the size below the embedding model's input limit to leave headroom for tokenizer differences, headings, and prepended metadata. Measure both retrieval and answer quality before deciding.

## 5. Overlap Helps Preserve Context at Boundaries

When splitting continuous text, an idea may begin near the end of one chunk and finish near the beginning of the next. Overlap copies a short segment from the end of the previous chunk to the start of the next chunk to keep related sentences together.

For example, chunk 1 contains tokens 1 through 600; chunk 2 starts at token 520 and ends at 1,120. The two chunks share an overlap of 80 tokens. If a definition sentence sits at the end of chunk 1 and its applicability condition sits at the beginning of chunk 2, overlap gives both chunks a better chance of carrying enough context.

```text
Original text:
[-------------------- chunk 1 --------------------]
                                      [-------------------- chunk 2 --------------------]
                                      <--- overlap --->

Token example:
Chunk 1: 1 -------------------------------------- 600
Chunk 2:                                      520 ------------------------------- 1120
                                             80 shared tokens
```

Too little overlap may fail to preserve semantic boundaries. Too much overlap makes chunks nearly duplicates of each other, increasing vector storage, embedding cost, and duplicate retrieval results. A common starting point to test is 10–15% of the chunk size, adjusted according to document structure.

Not every document needs overlap. When splitting by headings, sections, classes, or records with clear boundaries, you may not need overlap or may only need to prepend contextual info such as the parent heading. Avoid creating overlap across two semantically distinct sections if doing so puts two unrelated rules into the same chunk.

## 6. Split by Structure First, Token Limit Second

Splitting strictly by a fixed token count is easy to implement, but it can slice through headings, sentences, tables, or code blocks. A practical strategy is to preserve document structure first, then apply token limits within each structural unit.

For example, with Markdown:

1. Split by chapter and section headings (`#`, `##`, `###`).
2. Keep the heading path, such as `Operations > Error Handling > HTTP 429`, as metadata or a content prefix.
3. Within each section, split by paragraphs or sentences.
4. If a paragraph is still too long, split further by sentences or the token limit.
5. If a section is too short, merge it with an adjacent section on the same topic while preserving headings and location.

| Strategy | How It Works | Best Suited For |
| --- | --- | --- |
| Fixed-size token | Cuts by a fixed token count and overlap | Plain text, weakly structured data |
| Recursive character/text | Attempts larger separators first, then splits smaller | Markdown, HTML converted to text, documents with clear paragraphs |
| Structure-aware | Uses headings, pages, sections, tables, classes, or methods as boundaries | Technical docs, procedures, code, contracts |
| Semantic chunking | Chooses boundaries based on topic shifts or inter-sentence similarity | Long documents with natural topic transitions |
| Parent-child | Indexes small child chunks while retaining larger parent chunks for post-retrieval expansion | Knowledge bases needing precise matching with broad answer context |

### Handling by Content Type

- **Prose**: keep sentences and paragraphs intact; avoid cutting mid-sentence or separating a definition from its conditions.
- **Tables**: keep the table title, column headers, and related rows in the same chunk. If a long table must be split, repeat the header in each part and preserve row numbers.
- **Lists/procedures**: do not separate a step from its conditions, exceptions, or warning notes.
- **Code**: prefer class, method, or logical block boundaries; preserve package, class name, method signature, and necessary comments.
- **PDF**: preserve page numbers, headings, and positional metadata for citations. Avoid merging content across two columns or two pages in the wrong reading order.
- **HTML**: strip navigation and boilerplate before splitting; preserve headings, sections, and necessary source links.

## 7. Preserving Metadata and Traceability After Splitting

After splitting, every chunk must be traceable back to its source document and specific location. Useful metadata includes:

| Field | Purpose |
| --- | --- |
| `source_document_id` | Identifier of the original document |
| `chunk_index`, `chunk_count` | Chunk position and total chunks in the version |
| `heading_path` | Heading hierarchy path of the section containing the chunk |
| `page_start`, `page_end` | Page range in a PDF or paginated document |
| `document_version` | Source version |
| `language` | Language of the chunk |
| `source_checksum` | Detects whether source content has changed |

Access-control metadata such as `tenant_id`, permission groups, status, and effective dates must also be propagated to every chunk if used for retrieval filtering. These fields must come from trusted server-side sources or a document catalog. Never trust tenant or publication status extracted from user-uploaded file content.

Chunk IDs must be stable and unique within the index scope. One convention is `tenant:document:version:chunk-index`. If chunking rules change, a chunk content checksum or pipeline revision can be included in the ID to avoid accidentally overwriting data indexed under a different structure.

## 8. Example: Splitting Documents with Spring AI TokenTextSplitter

Spring AI provides `TokenTextSplitter` to split content by tokens. The following example illustrates using the splitter before adding chunks to a vector store. The parameters are experimental starting values, not an optimal configuration for every embedding model.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeIngestionService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.splitter = TokenTextSplitter.builder()
                .withChunkSize(700)
                .withChunkOverlap(70)
                .withMinChunkSizeChars(300)
                .withMinChunkLengthToEmbed(5)
                .withMaxNumChunks(10_000)
                .withKeepSeparator(true)
                .build();
    }

    public List<Document> splitAndIndex(Document sourceDocument) {
        List<Document> chunks = this.splitter.apply(List.of(sourceDocument));

        // Each chunk must preserve source metadata and have a unique ID.
        this.vectorStore.add(chunks);
        return chunks;
    }
}
```

`TokenTextSplitter` is a good starting option for general text. In Spring AI 2.1.x, `withChunkOverlap(70)` configures 70 overlapping tokens; the overlap is counted within the `chunkSize` limit, and the overlap value must be smaller than the chunk size. The splitter's default tokenizer is `CL100K_BASE`; if your model uses a different encoding, choose the appropriate `withEncodingType(...)` and verify the provider's actual token limit. The splitter's token counter is a splitting tool, not a substitute for validating the embedding model's input limit.

For Markdown, PDF, or source code, combine a structure-aware splitting step first or use an appropriate transformer to preserve semantic boundaries. Check the documentation for your exact Spring AI version to confirm builder options and the splitter's metadata/ID preservation behavior. [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

In production applications, ensure chunks have unique IDs. If the splitter generates new IDs or omits positional metadata required by business logic, the application should add `source_document_id`, `chunk_index`, `chunk_count`, heading/page info, and version before calling `VectorStore.add(...)`. Also verify how the splitter filters out overly short or empty segments according to your configuration.

## 9. Chunking and Embedding Budget

Chunking directly affects the cost and performance of the embedding step:

- Smaller chunks usually mean more vectors, increasing record count, index storage size, and management overhead.
- Larger chunks mean each embedding request consumes more tokens and may hit the model's input limit.
- Overlap repeats tokens across chunks, so the total tokens embedded will typically exceed the token count of the source text.
- Batch embedding can reduce network overhead, though each batch must still comply with the provider's item-count and token limits.
- When a document changes, regenerate embeddings only for the affected content if the pipeline can accurately identify the revision and chunks to replace.

For example, consider a 12,000-token document. Splitting into 600-token chunks with a 60-token overlap yields more than 20 chunks because each new chunk adds only about 540 tokens of new content. Reducing chunk size to 300 tokens with a 30-token overlap increases the vector count significantly. This may yield finer-grained retrieval, but the index grows larger and requires more deduplication at query time. Measure with real data before deciding.

## 10. Evaluating a Chunking Configuration

Do not evaluate chunking purely by skimming a few passages. Build a question set with ground-truth source documents, chunks, or content spans considered valid evidence. Test multiple combinations of chunk size and overlap, then run the same query set across all of them.

| Evaluation Layer | Metrics / Questions | What to Observe |
| --- | --- | --- |
| Chunk integrity | Do chunks preserve sentences, tables, headings, and related conditions? | Rate of mid-sentence splits, missing table headers, missing headings, or lost positional metadata |
| Embedding/retrieval | Does the right evidence appear in the top K? | Recall@K, Precision@K, MRR, nDCG |
| Context construction | Are selected chunks complete and low in redundancy? | Context precision, context recall, token count, repeated overlap ratio |
| Answer quality | Is the answer grounded in sufficient evidence? | Faithfulness, groundedness, citation correctness, and manual review |
| Operations | Is the configuration operationally viable? | Vector count, index size, ingestion time, retrieval latency, and embedding cost |

A sample experiment might compare:

| Configuration | Chunk Size | Overlap | Objective |
| --- | ---: | ---: | --- |
| A | 300 tokens | 30 tokens | Test fine-grained retrieval |
| B | 600 tokens | 60 tokens | Balanced baseline |
| C | 900 tokens | 90 tokens | Test broad context retention |

Keep the embedding model, vector store, query set, top K, and reranker fixed during the initial comparison so you can isolate the impact of chunking. Afterward, you can jointly optimize chunk size and top K against your context budget. Avoid changing multiple variables in a single experiment if your goal is to identify what caused an improvement or regression.

## 11. Common Chunking Pitfalls

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Finds the right document, but not the right passage | Chunks are too large or only document-level vectors exist | Split smaller by heading/paragraph and evaluate Recall@K |
| Retrieves a statement, but misses its conditions | Chunks are too small or boundaries split related sentences | Increase chunk size, add selective overlap, or use parent-child retrieval |
| Prompt contains nearly identical passages | Overlap is too large or duplicate chunks are not filtered | Reduce overlap, deduplicate by ID/checksum, and merge adjacent segments |
| Answers from tables reference wrong columns or values | Tables were split without headers or rows separated from headings | Split by rows with repeated headers; preserve captions and positional metadata |
| Retrieved source code lacks declarations | Code was split purely by token count | Split by class/method and keep class names, signatures, and necessary imports |
| Some chunks fail to be embedded | Chunks are empty, too short, or exceed the input limit | Check normalization, min chunk size, and model limits |
| Unexpected spike in embedding costs | Small chunks, excessive overlap, or duplicate revision ingestion | Measure actual token counts, deduplicate, and enforce idempotent indexing |
| Changing the splitter degrades retrieval quality | Index contains mixed vectors created under old and new chunk structures | Create a new revision/index, re-embed consistently, and switch queries in a controlled rollout |

## 12. Chunking Design Workflow for RAG Applications

1. Measure document lengths and identify the embedding model's token limit.
2. Classify content types: prose, Markdown, PDF, tables, code, or record-based data.
3. Choose appropriate structural boundaries before applying token limits.
4. Pick an initial chunk size and small overlap for testing.
5. Preserve source metadata, version, language, access permissions, and location on every chunk.
6. Check for empty chunks, overly short chunks, overly long chunks, duplicate content, and broken boundaries.
7. Generate embeddings and index with stable chunk IDs.
8. Evaluate retrieval, context construction, and answers against the same benchmark question set.
9. Tune chunk size, overlap, top K, and context merging based on metrics.
10. When changing chunking rules, rebuild the index consistently and monitor quality after release.

Chunking is not merely slicing text into equal-length pieces. It is a decision about the semantic unit an embedding will represent and the unit of evidence the model will read. When chunks preserve meaning, structure, and provenance, a RAG system can retrieve more accurately, use its context window more efficiently, and produce verifiable answers.

## References

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): document readers, transformers, and text splitters in the data ingestion pipeline.
- [Spring AI API — TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): configuration and API for token-based text splitting.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): writing `Document`s, embeddings, and querying via `VectorStore`.
