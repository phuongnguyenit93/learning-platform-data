# Why Document Chunking Is Needed Before Creating Embeddings

A long document can contain many topics, procedures, conditions, and examples. If you create a single embedding for the entire document, the resulting vector has to represent all of that content at once. When a user asks a specific question, that vector may not reflect the specific piece of information they need clearly enough. Conversely, if you split a document into pieces that are too small, each piece can lose context and no longer express a complete thought.

Chunking is the step of splitting a document into smaller content units before generating embeddings and storing them in a `VectorStore`. The goal is to produce chunks that are focused enough for accurate retrieval while preserving enough context so each chunk remains meaningful when returned to the application or language model.

In Spring AI, the workflow typically starts from a `Document`, uses a `TextSplitter` or an appropriate chunking strategy to produce a list of child `Document` instances, and then writes these chunks to a `VectorStore`. Chunk size, content boundaries, overlap, and metadata all directly affect semantic search quality, embedding cost, and the ability to reconstruct answers.

## 1. Why Not Embed an Entire Document Into a Single Vector?

Suppose an operations guide is 30 pages long and includes the following sections:

- Installing PostgreSQL.
- Configuring the connection in Spring Boot.
- Creating indexes and optimizing queries.
- Backup, recovery, and troubleshooting.

A user asks: “How do I configure the JDBC URL in Spring Boot?”. If all 30 pages are passed into a single embedding call, the vector must summarize signals from every topic. The paragraphs discussing the JDBC URL are only a small fraction of the overall representation. On query, the system might return this document without pinpointing the exact page or paragraph containing the required configuration.

If you split the document into chunks by section—for example, a chunk about `application.yml`, a chunk about connection pooling, and a chunk about backups—each vector represents more focused content. A query about the JDBC URL has a much better chance of matching the connection configuration chunk directly. The result can also carry the page number, heading, and source so the application can display the exact location.

Embedding an entire document can also cause the following issues:

- **Mixing multiple topics:** unrelated ideas simultaneously influence a single vector, diluting the signal of the target topic.
- **Exceeding input limits:** embedding models have token or request size limits. Text that is too long may be rejected, truncated, or handled according to provider-specific rules.
- **Difficulty locating exact passages:** results point only to a large document, forcing the application or user to search for the relevant section manually.
- **Difficulty performing partial updates:** changing a small section may force the system to re-embed the entire document.
- **Difficulty controlling context for RAG:** passing the whole document into a prompt consumes tokens and may include many irrelevant parts.

Chunking brings each indexed unit closer to the unit that users actually want to find and read.

## 2. Why Not Split Into Individual Sentences or Tiny Fragments?

Small chunks can make retrieval more precise when each chunk expresses a complete idea. However, if you split too finely, a passage can lose its subject, conditions, or necessary explanation.

For example, if you split a procedure into standalone sentences:

| Chunk | Content |
|---|---|
| 1 | Create a new database. |
| 2 | Grant permissions to the application account. |
| 3 | Update the JDBC URL in the configuration. |
| 4 | Restart the service. |

These sentences may depend on each other to explain a procedure. The sentence “Grant permissions to the application account” lacks information about which account, which permissions, and which database. A query about connection configuration might retrieve only chunk 3, missing the permission requirement in chunk 2.

Chunks that are too small often lead to:

- **Loss of context:** pronouns, terms, conditions, and references from preceding paragraphs are no longer attached to the content.
- **Increased vector count:** the same document produces more records, increasing index storage and management overhead.
- **More duplicate or fragmented results:** a single question may retrieve several isolated sentences instead of one complete explanation.
- **More retrieval rounds required:** the application has to stitch multiple chunks together to reconstruct a procedure or argument.

A good chunk unit is typically a paragraph or group of paragraphs on the same topic, a procedure step complete with its conditions, a documentation section, or a group of data rows with complete semantics. The length must suit the document type and how users phrase their questions.

## 3. How Does Chunking Improve Retrieval?

When querying, `EmbeddingModel` generates a vector for the question. `VectorStore` searches for document vectors close to the query vector according to the configured similarity metric. When each vector represents a focused passage, the system can rank specific content sections rather than ranking a multi-topic document as a whole.

Chunking can improve:

1. **Precision of top results:** focused chunks reduce irrelevant content within each retrieval unit.
2. **Ability to locate the exact source:** metadata can specify the document, page, heading, or line range.
3. **Control over RAG context:** the application sends only relevant passages into the prompt, saving context window space.
4. **Updatability:** when part of a document changes, embeddings can be regenerated only for affected chunks if the system tracks versions and stable identifiers.
5. **Access control:** per-chunk metadata allows filtering by tenant, status, document scope, or access permissions at retrieval time.

Chunking does not automatically guarantee good results. If split without regard to structure, a chunk can separate a heading from its body, separate conditions from rules, or combine unrelated topics. Quality must be measured using representative queries and real documents.

## 4. How Does Chunk Size Affect Retrieval?

Chunk size is one of the most important parameters. Large chunks contain more context, but the vector may represent multiple ideas. Small chunks are more focused, but risk losing information needed to understand the answer.

| Size | Advantages | Limitations | Suitable Examples |
|---|---|---|---|
| Small | Focused content, fine-grained localization | Easy to lose context, increases vector count and fragmented results | Short FAQs, event logs, standalone code functions |
| Medium | Balances context and focus | Still requires choosing appropriate boundaries | Guides, technical documentation, handbook sections |
| Large | Preserves explanations and relationships across paragraphs | Vector may blend multiple topics, consumes more context in RAG | Long analyses, procedures with many interconnected conditions |

There is no single optimal number for every system. You can start experimenting with a few hundred tokens per chunk, then compare smaller and larger sizes on the same dataset. The size must fit within the embedding model's input limit while remaining small enough for the application to fit multiple chunks into the generative model's context window.

### Distinguishing Tokens and Characters

Model limits are usually measured in tokens, not characters. Accented text, code snippets, URLs, or identifier strings can be tokenized very differently from a character count. Therefore, `chunkSize = 1000` is ambiguous unless you know the unit of that parameter.

When configuring a splitter, read the documentation for the exact version in use to verify whether the size is measured in tokens, characters, or an internal unit. To ensure you do not exceed provider limits, use a model-compatible tokenizer or set a safety threshold checked before calling the embedding API.

## 5. Overlap Helps Preserve Context Across Chunk Boundaries

When splitting text into consecutive segments, an idea may begin near the end of one chunk and finish at the beginning of the next. Without overlap between adjacent chunks, a query that matches only half of the idea may miss the remaining condition or conclusion.

Overlap is the portion of content repeated between two adjacent chunks. For example, with a 500-token chunk and an 80-token overlap, the next chunk starts back far enough to retain roughly the last 80 tokens of the previous chunk. These values are illustrative only; adjust them based on document structure and model limits.

```mermaid
flowchart LR
    A["Chunk 1: tokens 1-500"] --> B["Chunk 2: tokens 421-920"]
    B --> C["Chunk 3: tokens 841-1340"]
    A -. "80-token overlap" .-> B
    B -. "80-token overlap" .-> C
```

Overlap is useful when:

- A definition or rule spans across a paragraph boundary.
- An explanatory paragraph depends on the sentence immediately preceding it.
- A document presents procedures or conditions continuously.
- Users frequently ask about a detail located near the end of a section.

Excessive overlap increases duplicate content, vector count, embedding cost, and the likelihood that top-k returns multiple nearly identical chunks. If overlap accounts for most of the chunk size, the benefits of splitting diminish. Use just enough overlap and evaluate the rate of duplicate results in your query set.

## 6. Choosing Chunk Boundaries Based on Content Structure

Not every document should be split simply by cutting after a fixed number of tokens. Semantic and structural boundaries are often more important than hitting an exact length.

For Markdown documents, for example, you should prioritize:

1. Keeping a heading together with the content it describes.
2. Splitting between major sections or groups of paragraphs with different topics.
3. Keeping lists of conditions and procedure steps together if they form a complete unit.
4. Avoiding splitting a table away from its column headers or unit notes.
5. Keeping code blocks together with their explanations, language, and related file names whenever possible.

For legal or policy documents, keep clauses, exceptions, definitions, and applicability scopes within the same context. For API documentation, keep the endpoint name, HTTP method, parameters, data types, and request/response examples together. For logs, consider splitting by request ID, trace ID, or time window rather than purely by token count.

### Common Chunking Strategies

| Strategy | How It Works | Advantages | Risks |
|---|---|---|---|
| Fixed-size | Cuts at a target token/character count, optionally with overlap | Simple, predictable chunk count | May cut mid-sentence, mid-table, or mid-code block |
| Sentence-based | Groups sentences up to a length limit | Preserves natural sentence boundaries | Long sentences or cross-paragraph references can still be separated |
| Recursive/structure-aware | Prioritizes headings, paragraphs, sentences before finer splits | Preserves structure and meaning better | Requires parsers or rules tailored to each format |
| Semantic | Uses semantic signals to detect topic shifts | Chunks can align closely with topics | Higher processing cost; results depend on embeddings/heuristics and data |
| Parent-child | Stores small chunks for search while keeping larger parent passages for context | Fine-grained retrieval while returning broader context | Requires managing parent/child relationships and IDs |

Strategies can be combined. For example, parse Markdown by headings first, then apply a token-based splitter to sections that are too long. For code, split by class, method, or logical block rather than cutting arbitrarily across lines.

## 7. The Chunking Workflow in Spring AI

Spring AI provides `Document` as a structure carrying text and metadata, along with transformer/splitter abstractions to convert documents into smaller units. `TokenTextSplitter` is an option when you want to split text according to size limits. Exact class names, builders, and configuration options should be verified against the Spring AI release your project uses.

The example below illustrates a simple pipeline using `TokenTextSplitter`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class DocumentIngestionService {

    private final VectorStore vectorStore;
    private final TokenTextSplitter textSplitter;

    DocumentIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.textSplitter = TokenTextSplitter.builder()
                .withChunkSize(800)
                .withMinChunkSizeChars(350)
                .withMinChunkLengthToEmbed(5)
                .withMaxNumChunks(10000)
                .withKeepSeparator(true)
                .build();
    }

    void ingest(String text, String sourceId) {
        Document source = new Document(
                text,
                java.util.Map.of("sourceId", sourceId));

        List<Document> chunks = textSplitter.split(source);
        vectorStore.add(chunks);
    }
}
```

The values in this example are only a starting point. Verify the builder API and the unit of each parameter for your Spring AI version. `withChunkSize` generally expresses a target chunk size according to how the splitter is implemented; do not assume every parameter is in tokens unless the version documentation confirms it.

A production pipeline needs to add empty-input checks, chunk count limits, source metadata, and handling for oversized documents. If your application requires boundaries along headings or tables, parse the structure first and then apply a token splitter to oversized sections. Do not let a default splitter strip out page numbers, headings, or document IDs.

## 8. Metadata Must Travel With Each Chunk

When a document is split into multiple chunks, each chunk needs to retain information to trace back to the original document and its position. If metadata exists only on the parent document and is not copied or linked properly, search results may not reveal where the content came from.

Commonly useful metadata fields include:

- `sourceId`: stable ID of the original document.
- `sourceUri`: URI or path to the source.
- `chunkIndex`: position of the chunk within the document.
- `page`, `section`, `heading`, or `startLine`/`endLine`: location within the source.
- `documentVersion` or `contentHash`: content version.
- `tenantId`, `visibility`, `accessScope`: data scope and access permissions.
- `chunkingVersion`: version of the chunking algorithm or configuration.

For example, a result can display “PostgreSQL Guide, section 3.2, page 14” instead of displaying an unsourced text snippet. Metadata also enables filtering by tenant, document type, or status before vector search returns results.

In Spring AI, `Document` holds a metadata map. Verify whether the splitter you use preserves the source document's metadata in the resulting chunks; if not, attach the metadata after splitting. Avoid embedding all metadata fields into the text itself, because operational fields like tenant ID or URI should generally be used for filtering and attribution rather than influencing the semantic vector.

## 9. Chunk Identifiers and Document Updates

If every ingestion run generates new random IDs, updating a document can leave stale chunks behind in the vector store. When users search, both old and new versions may appear at the same time.

One design approach is to derive identifiers from the document, content version, and chunk index, or to use a stable hash of the chunk content combined with the source ID. When a document changes:

1. Recompute the content hash or increment the document version.
2. Re-run the parser and chunker with a versioned configuration.
3. Generate embeddings for the new chunks.
4. Write the new chunks to a new index generation or update via an idempotent strategy.
5. Delete or invalidate the old chunks after confirming the new data is ready.

If the chunking configuration changes, the same document can produce a different number of chunks and different boundaries than before. Store `chunkingVersion` so you can reproduce and reconcile the index. Do not delete solely by `chunkIndex` if chunk ordering can change; use a document version or generation to identify the exact set of chunks to replace.

## 10. Measuring the Impact of Chunking on Retrieval Quality

Do not choose a chunk size based on intuition or a single example. Build a representative query set and record the chunks expected to be relevant. Then test multiple chunking configurations on the same dataset.

Useful metrics include:

- **Precision@k:** the proportion of relevant chunks among the top `k` results. Helps detect noisy results or duplicate chunks.
- **Recall@k:** the proportion of relevant chunks found within the top `k` results. Helps detect splitting too small or too large, which causes required parts to be missed.
- **MRR:** the mean reciprocal rank of the first relevant chunk.
- **nDCG:** evaluates ranking quality when there are multiple levels of relevance.
- **Context completeness:** whether the returned chunks contain enough conditions, definitions, and explanations to answer the question.
- **Cost and performance:** chunks per document, number of embedding requests, ingestion time, vector storage size, and query latency.

A simple experiment can compare three configurations:

| Configuration | Target Chunk Size | Overlap | Evaluation Question |
|---|---:|---:|---|
| A | 300 tokens | 30 tokens | Does it find detailed passages while keeping enough context? |
| B | 600 tokens | 60 tokens | Does it balance focus and completeness? |
| C | 900 tokens | 90 tokens | Does it reduce fragmentation without hurting accuracy? |

These numbers are examples for designing experiments, not default settings for every model. Use a consistent tokenizer and counting method when comparing. Keeping the same embedding model, document set, and query set helps isolate the effect of chunking.

## 11. How Does Chunking Affect Cost?

When splitting a document into many chunks, each chunk typically needs to be embedded and stored as a vector. Smaller chunks produce more vectors, which can increase:

- The number of embedding calls or items per batch.
- Ingestion duration and total indexing time.
- Storage size for vectors, metadata, and indexes in the database.
- API costs if the provider charges per token or per request.
- Operational overhead for updating, deleting, and re-indexing.

Chunks that are too large can degrade retrieval quality and increase the number of tokens sent into the prompt when RAG returns long passages. Therefore, you need to balance embedding cost against retrieval quality and context cost during answer generation.

Common cost controls include:

- Only re-embedding chunks whose content or configuration actually changed.
- Using content hashes to detect unchanged documents.
- Batching chunks when supported by the provider and controlling batch size.
- Filtering out empty chunks, chunks containing only punctuation/whitespace, or chunks too short to carry meaning.
- Capping the maximum number of chunks per document and detecting anomalous documents.
- Monitoring average chunk count, length percentiles, failed chunk rate, and duplicate vectors.

## 12. Common Chunking Pitfalls

- **Choosing chunk size solely by character count:** the model's tokenizer may count differently, leading to exceeded input limits.
- **Cutting across headings or tables:** chunks lose titles, column names, units, or tabular context.
- **Excessive overlap:** creates many near-identical vectors and causes top-k results to be dominated by duplicate content.
- **Chunks too small:** loses conditions, subjects, or relationships between sentences.
- **Chunks too large:** vectors represent multiple topics and retrieval results lack focus.
- **Dropping metadata:** prevents pointing users back to the right document, page, or section.
- **Not versioning the chunker:** makes it difficult to explain why the same document produces a different set of vectors after a new ingestion run.
- **Failing to delete stale chunks:** search results contain both outdated and current content simultaneously.
- **Not evaluating against real queries:** optimizing solely around size without measuring Precision@k, Recall@k, or context completeness.

## 13. Recommended Implementation Workflow

1. Identify the content unit users need to find: an explanatory paragraph, documentation section, procedure step, record, or code block.
2. Choose an appropriate parser to preserve document structure and source location.
3. Choose a chunking strategy based on format: structure-aware, sentence-based, token-based, or a hybrid approach.
4. Select chunk size based on the embedding model's limits and the generative model's needs.
5. Add just enough overlap if content has dependencies across chunk boundaries.
6. Preserve source, location, tenant, version, and chunker configuration metadata on every chunk.
7. Write chunks to `VectorStore` using the same `EmbeddingModel` that will be used at query time.
8. Evaluate retrieval on a representative query set while monitoring cost, vector count, and latency.
9. When changing chunking, version the index, regenerate vectors in a controlled manner, and clean up stale chunks.

Chunking before creating embeddings ensures each vector represents a content unit that is focused enough to search accurately and rich enough in context to use effectively. In Spring AI, you can start with `TokenTextSplitter`, then refine boundaries according to document structure, size, overlap, and metadata. A good configuration should always be validated by retrieval quality and cost on your application's actual data.
