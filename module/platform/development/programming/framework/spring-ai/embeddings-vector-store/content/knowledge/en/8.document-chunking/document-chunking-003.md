# Text Splitting Mechanics and TokenTextSplitter Options

Before storing documents in a `VectorStore`, RAG applications usually divide long content into smaller segments called chunks. Chunk size and boundaries directly affect embeddings, search quality, the ability to provide sufficient context to an LLM, and storage costs. Chunks that are too large can pack multiple topics into a single vector; chunks that are too small can separate conditions, subjects, or conclusions from the necessary explanation.

Spring AI provides `TokenTextSplitter` to split a `Document` by a target token count while attempting to end chunks at appropriate punctuation marks. This class is a `DocumentTransformer`, so it can be applied directly to a `List<Document>` in an ETL pipeline. This lesson explains the algorithm, each builder parameter, how to customize it for Vietnamese, and how to evaluate results before writing chunks to a `VectorStore`.

## 1. Why Split Documents Into Chunks?

A PDF document or web page can contain multiple topics, conditions, and examples. If you generate a single embedding for the entire document, that vector must represent all content simultaneously. A specific question might relate only to a tiny portion, preventing the document-level vector from clearly representing the target topic.

Chunking creates smaller units so that each embedding represents a more focused passage of content. When a user asks a question, vector search can return the relevant passage instead of loading the entire document into context.

```mermaid
flowchart TD
    A[Long source Document] --> B[TokenTextSplitter]
    B --> C1[Chunk 1: concept]
    B --> C2[Chunk 2: conditions]
    B --> C3[Chunk 3: example]
    B --> C4[Chunk 4: exceptions]
    C1 --> E[EmbeddingModel]
    C2 --> E
    C3 --> E
    C4 --> E
    E --> F[(VectorStore)]
```

A good chunk must remain meaningful when read on its own. For example, if the sentence “This condition only applies when the account is verified” is separated from the preceding paragraph that defines which condition is being discussed, the new chunk can become ambiguous. Therefore, token size is only one constraint; sentence, paragraph, heading, and domain structure boundaries must also be considered.

## 2. Where Does TokenTextSplitter Fit in the ETL Pipeline?

Spring AI models document processing around three component groups:

- `DocumentReader` reads sources and creates `Document` instances.
- `DocumentTransformer` cleans text, enriches metadata, or splits documents into smaller units.
- `DocumentWriter` writes results to a destination store, such as a `VectorStore`.

`TokenTextSplitter` belongs to the transformer group. It accepts a list of `Document` instances and returns a new list of `Document` instances corresponding to the chunks. The application then sends the chunk list to the vector store for embedding generation and indexing.

```mermaid
flowchart LR
    A[PDF / HTML / Text] --> B[DocumentReader]
    B --> C[Source Document]
    C --> D[TokenTextSplitter]
    D --> E[Chunk list]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
```

`TokenTextSplitter` does not call an LLM for summarization, nor does it use embedding similarity to locate split points. It counts tokens, slices by a token window, and tries to adjust the end boundary to configured punctuation marks. It is a punctuation-aware token splitter, not a semantic chunker.

## 3. How TokenTextSplitter Splits Text

In Spring AI 2.x, create the splitter using `TokenTextSplitter.builder()`. Older constructors have been deprecated and replaced by the builder.

Conceptually, processing follows these steps:

1. Read the `Document` text content and encode it into tokens using `encodingType`.
2. Take a window of up to `chunkSize` tokens.
3. If the remaining text is longer than `chunkSize`, the splitter looks for a suitable punctuation mark near the end of the window, provided the split point meets `minChunkSizeChars`.
4. If a split point is found, the chunk ends at that punctuation mark; otherwise, the splitter uses the computed token boundary.
5. The chunk content is trimmed and separators are handled according to `keepSeparator`.
6. The chunk is included in the output only if its length meets `minChunkLengthToEmbed`.
7. The next chunk begins immediately after the previous chunk, or steps back by `chunkOverlap` tokens if overlap is configured.
8. Processing continues until the end of the content or until `maxNumChunks` is reached. Any remaining text is appended if it meets the minimum length.

Two details are important to understand accurately:

- Punctuation is used to adjust boundaries only when the text exceeds `chunkSize`. Text whose token count is less than or equal to `chunkSize` is kept as a single chunk rather than being split simply because it contains periods or newlines.
- Punctuation-based splitting is a heuristic. The splitter does not understand subjects, conditions, headings, or business meaning the way a human does. If no suitable punctuation mark is found, it can still cut at a token boundary.

## 4. TokenTextSplitter Parameters

The default values below are based on Spring AI 2.1.x documentation:

| Builder Parameter | Default | Unit | Meaning |
|---|---:|---|---|
| `withEncodingType(...)` | `CL100K_BASE` | Encoding | Token encoder used to count tokens |
| `withChunkSize(...)` | `800` | Tokens | Target size for each chunk |
| `withChunkOverlap(...)` | `0` | Tokens | Number of trailing tokens from the previous chunk repeated at the start of the next |
| `withMinChunkSizeChars(...)` | `350` | Characters | Minimum length before the splitter considers punctuation-based split points |
| `withMinChunkLengthToEmbed(...)` | `5` | Characters | Minimum length required to retain a chunk in the output |
| `withMaxNumChunks(...)` | `10000` | Chunks | Maximum number of chunks generated from one input |
| `withKeepSeparator(...)` | `true` | Boolean | Whether to preserve separators such as newlines in the chunk |
| `withPunctuationMarks(...)` | `.`, `?`, `!`, newline | Characters | Characters treated as candidate ending points for adjusting chunks |

The parameters use different units. `chunkSize` and `chunkOverlap` are measured in tokens; `minChunkSizeChars` and `minChunkLengthToEmbed` are measured in characters. Do not interpret `minChunkSizeChars=350` as 350 tokens or `chunkSize=800` as 800 characters.

### 4.1. `chunkSize`: Target Token Size

`chunkSize` sets the maximum target token window before the splitter searches for a suitable ending point. The default is 800 tokens. Actual chunks may be shorter because the splitter snaps to punctuation near the end of the window.

Smaller chunks typically focus on a single idea and match specific questions well, but may lack context if the answer spans multiple paragraphs. Larger chunks keep more relationships within the same passage, though embeddings may blend multiple topics and LLM context may include extra tangential content.

There is no single optimal `chunkSize` for all document types. You can start with the default 800 tokens, then test smaller or larger values on an evaluation question set. Documents with many short clauses may require smaller chunks; technical documents with long explanations and interconnected conditions may retain better context with larger chunks.

### 4.2. `chunkOverlap`: Repeated Content Between Chunks

By default, overlap is 0. When overlap is configured, the next chunk starts earlier than the end of the previous chunk by the configured number of tokens. For example:

```text
Token stream:   [1 2 3 4 5 6 7 8 9 10 11 12 13 14 15]

chunkSize=8, chunkOverlap=2
Chunk 1:        [1 2 3 4 5 6 7 8]
Chunk 2:                      [7 8 9 10 11 12 13 14]
Chunk 3:                                            [13 14 15]
```

Overlap helps preserve partial context around boundaries. If a sentence or condition is split at the end of the previous chunk, the repeated portion can help the next chunk hold enough information for independent retrieval. In this example, tokens 7 and 8 appear in both of the first two chunks.

Overlap also increases the number of tokens to embed, storage record count, and the likelihood of returning near-duplicate chunks. Overlap must be non-negative and smaller than `chunkSize`; overly large values repeat substantial content without meaningfully improving semantic coverage. Start with a small overlap and increase it only when evaluation shows that chunk boundaries are causing context loss.

Overlap support was added in Spring AI 2.1.0. When working on an older branch, verify the exact version's API before calling `withChunkOverlap(...)`.

### 4.3. `minChunkSizeChars`: Condition for Punctuation Cut Points

The splitter only considers a punctuation-based cut point after the chunk reaches this minimum character length. The default is 350 characters. This prevents cutting too early at a punctuation mark near the start of a token window.

For example, if `minChunkSizeChars` is 350, a period appearing at character 120 will not be selected as the end point under this rule. The splitter continues looking for a suitable punctuation mark later in the window; if none exists, it can fall back to the token boundary.

This parameter does not enforce a final minimum length on every chunk. It only affects punctuation selection during boundary adjustment.

### 4.4. `minChunkLengthToEmbed`: Filtering Overly Short Chunks

The default is 5 characters. After splitting and separator handling, a chunk must exceed this length threshold to be included in the output under the current logic.

This parameter helps avoid generating vectors for tiny fragments such as a stray punctuation mark, symbol, or blank header line. However, consider datasets with short yet meaningful content, such as status codes, product SKUs, or brief FAQ answers. Setting this threshold too high can discard valid information units.

### 4.5. `maxNumChunks`: Chunk Count Limit

The default is 10,000 chunks per input content. This limit protects the application from massive documents generating too many records. If the limit is reached, trailing content may remain unprocessed. Pipelines should monitor output chunk counts and alert when hitting the limit instead of assuming full source coverage.

If a document might exceed the threshold, pre-process by page, chapter, or source unit before calling the splitter. This reduces memory pressure and preserves more accurate source location metadata.

### 4.6. `keepSeparator`: Preserving Separators

The default is `true`. Separators such as newlines can carry structural information: paragraph breaks, list items, or formatting boundaries. Keeping separators keeps chunks readable and prevents lines from running together.

When set to `false`, the splitter may strip separators processed during splitting. This can be useful for sources with excessive newlines, though it may erase structural cues. Compare actual chunk outputs before choosing.

### 4.7. `encodingType`: Choosing the Tokenizer Encoding

The default is `CL100K_BASE`; Spring AI supports encodings such as `CL100K_BASE`, `P50K_BASE`, and `O200K_BASE`. The encoding determines how text is converted into tokens when computing chunk size.

Choose an encoding close to the tokenizer used by your embedding model. If you select a mismatched encoding, `chunkSize` still caps size according to the splitter's tokenizer, but the token count calculated by the actual provider may differ. Leave safety headroom and test against the real model. For providers that do not use the built-in encodings, consider a custom splitter or check token counts at the provider layer before sending.

### 4.8. `punctuationMarks`: Customizing Ending Punctuation

By default, the splitter uses periods, question marks, exclamation marks, and newlines. For Vietnamese documents, you can add semicolons or colons when they commonly mark appropriate boundaries in your corpus. For Chinese or Japanese documents, you can add corresponding punctuation such as `。`, `？`, and `！`.

Do not add characters indiscriminately. A comma usually does not end a complete thought; using commas as split boundaries can produce chunks missing their subject or conditions. Technical documents may also need to keep expressions, parameter lists, or code intact, so evaluate punctuation choices per source type.

## 5. Configuring TokenTextSplitter With the Builder

The following example configures a splitter with 800-token chunks, no overlap, and explicit defaults so the development team can review them easily:

```java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class ChunkingConfiguration {

    public TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(800)
            .withMinChunkSizeChars(350)
            .withMinChunkLengthToEmbed(5)
            .withMaxNumChunks(10_000)
            .withKeepSeparator(true)
            .build();
    }
}
```

In a Spring application, you can register the splitter as a bean for shared use in an ingestion service:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

@Configuration
public class DocumentChunkingConfig {

    @Bean
    TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(700)
            .withChunkOverlap(80)
            .withMinChunkSizeChars(300)
            .withMinChunkLengthToEmbed(10)
            .withMaxNumChunks(5_000)
            .withKeepSeparator(true)
            .build();
    }
}
```

The 700/80 values in this example are an illustrative configuration for experimentation, not a universal preset for every project. An 80-token overlap must be factored into your chunk budget and embedding costs.

## 6. Customizing Encoding and Punctuation for Vietnamese

The example below uses `O200K_BASE` and adds punctuation marks commonly found in Vietnamese documents:

```java
import java.util.List;

import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class VietnameseChunkingConfiguration {

    public TokenTextSplitter vietnameseSplitter() {
        return TokenTextSplitter.builder()
            .withEncodingType(EncodingType.O200K_BASE)
            .withChunkSize(800)
            .withChunkOverlap(60)
            .withMinChunkSizeChars(300)
            .withMinChunkLengthToEmbed(10)
            .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
            .withKeepSeparator(true)
            .build();
    }
}
```

`O200K_BASE` is only an illustrative choice. If your embedding provider uses a different tokenizer, verify actual token counting. Vietnamese diacritics and compound words may be split by a tokenizer into a different number of tokens than visible word count; do not infer token count from word count or character count.

For Vietnamese documents, periods, question marks, exclamation marks, and newlines are usually enough to start. Colons and semicolons should be added only when real data shows they mark meaningful boundaries. If documents contain many tables, lists, source code, or headings, consider structural preprocessing before applying a token splitter.

## 7. Applying the Splitter to Documents and Writing to VectorStore

`TokenTextSplitter` implements `DocumentTransformer` and `Function<List<Document>, List<Document>>`. You can call `apply(...)` to transform a list of source documents into a list of chunks.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public KnowledgeIngestionService(
        TokenTextSplitter splitter,
        VectorStore vectorStore
    ) {
        this.splitter = splitter;
        this.vectorStore = vectorStore;
    }

    public void ingest(String sourceId, String text) {
        Document source = new Document(
            text,
            Map.of(
                "source_id", sourceId,
                "source_type", "plain_text",
                "language", "vi",
                "document_version", "1"
            )
        );

        List<Document> chunks = splitter.apply(List.of(source));
        if (chunks.isEmpty()) {
            throw new IllegalStateException(
                "No valid chunks were produced from document " + sourceId
            );
        }

        vectorStore.add(chunks);
    }
}
```

`VectorStore.add(...)` accepts the chunk list and uses the vector store's configured embedding model to generate vectors and persist records. This example illustrates a minimal flow; a production system should assign a stable `Document.id` to each chunk and record `chunk_index`, total chunk count, source location, and chunking version.

### How Is Metadata Inherited?

Spring AI's `TokenTextSplitter` preserves the source `Document` metadata and copies it to each generated chunk. This ensures fields such as `source_id`, `language`, or `document_version` remain present after splitting.

However, copied metadata does not mean every location field automatically stays accurate. If a source `Document` represents an entire multi-page PDF, all chunks may inherit the same page range. If exact citations are required, split by page first or add logic to resolve the exact page/section for each chunk.

Additionally, `chunk_index` and `chunk_count` are not automatically populated as a complete business schema for every application. Add them after obtaining the chunk list, and verify whether your version's splitter or transformer preserves `Document.id` and content formatters as required.

## 8. Choosing Chunk Size and Overlap by Data Type

Chunking should be tuned according to document structure and how users ask questions. The following table offers initial experimentation guidelines, not fixed settings:

| Data Type | Starting Direction | What to Watch |
|---|---|---|
| FAQs, short answers | Small chunks, low or zero overlap | Avoid merging multiple independent answers into one vector |
| Policies, regulations | Keep full clauses and exceptions together; small overlap when conditions cross boundaries | Chunks retain subject, conditions, and exceptions |
| Technical documentation | Keep explanations, headings, and code blocks together when possible | Do not separate parameter names from descriptions or examples |
| Long step-by-step guides | Consider splitting by heading first, then capping tokens | Steps do not lose order or preconditions |
| Transcripts or conversations | Preserve speaker, timestamp, and turn boundaries | Do not mix unrelated speakers or topics |

### When Chunks Are Too Small

- A sentence may be split into fragments lacking a clear subject or object.
- Conditions and exceptions may end up in different chunks.
- A question requiring multi-step explanation may have to retrieve too many chunks to reconstruct context.
- Vector count increases, raising embedding and storage costs.

### When Chunks Are Too Large

- A single vector must represent multiple topics simultaneously.
- Search may return long passages containing substantial irrelevant content.
- Context sent to the LLM grows, increasing token usage and latency.
- Specific evidence becomes harder to pinpoint inside a large block.

### When Overlap Is Too Large

- Many chunks repeat nearly identical content.
- Search may return redundant results, reducing context diversity.
- Embedded token volume and index storage grow.
- Deduplication or per-source result limits become necessary to avoid repeating evidence.

Measure both retrieval quality and answer quality. Looking solely at chunk length or chunk count cannot establish that a configuration is good.

## 9. Known Limitations of TokenTextSplitter

`TokenTextSplitter` works well when you need token size control on relatively linear prose. However, certain cases require structural preprocessing or a different strategy:

1. **Tables:** cutting across rows or columns can break the relationship between values and headers. Convert tables into structured text or split by row groups beforehand.
2. **Code blocks:** periods, semicolons, and newlines represent syntax rather than prose boundaries. Consider a language-aware parser or keeping code blocks intact.
3. **Hierarchical documents:** the splitter does not inherently understand level 1, 2, or 3 headings. Split by headings first, then apply the token splitter per section.
4. **Multi-page documents:** page metadata is inherited from the source document; re-locate page bounds if a chunk crosses a page boundary.
5. **Languages and tokenizers:** the default encoding is not guaranteed to match token counts across all providers. Validate with the real tokenizer or reserve headroom.
6. **Small inputs:** text that does not exceed `chunkSize` will not be split on punctuation even if it contains multiple sentences. If you want each sentence as its own document, use a dedicated sentence splitter.
7. **The `maxNumChunks` limit:** extremely long documents may stop before being fully processed. Monitor chunk counts and divide oversized sources into smaller units first.

When complex structural or semantic splitting is required, combine multiple transformers: a format-specific parser, heading/section splitting, and then `TokenTextSplitter` to enforce token limits. For semantic chunking, the application needs a separate strategy capable of evaluating similarity across sentences or paragraphs; `TokenTextSplitter` does not perform that calculation.

## 10. Inspecting Chunking Results

After calling `apply`, do not index immediately without inspecting the output. Record statistics such as:

| Metric | Purpose |
|---|---|
| Chunks per document | Detect documents producing too many or too few chunks |
| Average, min, and max token count | Confirm actual sizes align with targets |
| Rate of dropped short chunks | Detect content lost due to `minChunkLengthToEmbed` |
| Rate of documents hitting `maxNumChunks` | Detect risk of truncated processing |
| Overlap ratio and duplicated content | Assess cost and result diversity |
| Metadata completeness | Ensure source, page, section, language, and version remain on each chunk |

Sample chunks from the beginning, middle, and end of each document type for manual inspection. Verify that chunks start clearly, preserve conditions intact, do not begin with dangling pronouns, and do not end mid-list or mid-critical-sentence.

Then run a reference query set to compare configurations. Metrics can include Recall@K, Precision@K, MRR, or nDCG for retrieval, while also evaluating whether generated answers have sufficient evidence and accurate source citations. Also track context tokens, latency, and embedding cost per document.

## 11. Configuration Comparison Example

Suppose a guide is 6,000 tokens long. You can test three configurations to observe the trade-offs:

| Configuration | `chunkSize` | `chunkOverlap` | Expected Chunk Count | Trade-off |
|---|---:|---:|---|---|
| A | 400 | 0 | More | Focused passages, less boundary context |
| B | 800 | 0 | Fewer | Preserves longer passages, may lose continuity at boundaries |
| C | 800 | 80 | More than B | Preserves boundary context, increases repeated tokens |

Actual chunk counts cannot be calculated accurately by simply dividing 6,000 by `chunkSize`, because the splitter adjusts boundaries to punctuation, drops short chunks, and enforces the chunk cap. The table above only illustrates relative trends.

During evaluation, hold the query set, embedding model, vector store, `topK`, and filter conditions constant across runs. Change only the chunking configuration so that retrieval quality shifts can be attributed to the right cause. Once a configuration is chosen, record the chunking version so the index can be reproduced later.

## 12. Pre-VectorStore Chunking Checklist

- [ ] Identified document types and structural elements to preserve before splitting.
- [ ] Selected an encoding close to the embedding model's tokenizer.
- [ ] `chunkSize` fits within model input limits with safety headroom.
- [ ] `chunkOverlap` is smaller than `chunkSize` and has a clear rationale.
- [ ] Properly distinguish token units for `chunkSize`/`chunkOverlap` from character units for the two `min*` parameters.
- [ ] Punctuation marks match the language and content type.
- [ ] `keepSeparator` does not strip necessary structure.
- [ ] No unexpected empty or overly short chunks.
- [ ] No documents silently hitting `maxNumChunks` without alerts.
- [ ] Source metadata inherited; location metadata updated accurately per chunk.
- [ ] Visually inspected sample chunks from the start, middle, and end.
- [ ] Evaluated Recall@K/Precision@K or other retrieval metrics on a representative query set.
- [ ] Measured vector count, embedding cost, index size, and context tokens.
- [ ] Recorded configuration and chunking version for reproducible ingestion.

`TokenTextSplitter` provides a standardized way to split documents by a token budget while adjusting boundaries at punctuation marks. Good results depend on choosing the right encoding, chunk size, overlap, and separator rules for your actual data. Treat chunking as part of retrieval quality: inspect outputs, measure on a query set, and only then run bulk indexing.

## 13. References

- [Spring AI — ETL Pipeline and TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): algorithm, builder, parameters, encoding, punctuation, overlap, and metadata preservation.
- [Spring AI 2.1.0 GA — Release Announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): adds chunk overlap to `TokenTextSplitter` in the 2.1 line.
- [TokenTextSplitter API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): builder and API for the token splitter class.
- [TextSplitter API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TextSplitter.html): `DocumentTransformer`, `apply`, and `split`.
