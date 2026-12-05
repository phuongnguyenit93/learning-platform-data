# Tuning Chunk Size, Minimum Length, and Maximum Chunk Limits

Before loading documents into a `VectorStore`, Spring AI applications typically split content into smaller segments called chunks. Chunk size determines how much context is embedded together, how many vectors are generated, and how much content can be retrieved in a single search. Chunks that are too long can pack multiple topics into one vector; chunks that are too short easily lose context and yield fragmented results.

Spring AI provides `TokenTextSplitter` to split a `Document` by token count and allows tuning the target size, minimum character length, maximum chunk count, overlap, and punctuation marks used as split boundaries. In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, these parameters must be chosen alongside the embedding model, document structure, and the application's retrieval budget.

## 1. Why Tune Chunk Size?

An embedding model converts the supplied content into a single vector. If a chunk contains multiple unrelated topics, its vector may represent a blend of meanings and reduce search accuracy. If a chunk contains only a few isolated words, the vector may lack enough context to distinguish it from similar snippets.

Chunk size also affects cost and latency:

- Smaller chunks produce more vectors for the same document, increasing embedding volume, storage size, and the number of records to manage.
- Larger chunks generally produce fewer vectors, but each retrieved result carries more text and may inject irrelevant information into the prompt.
- Overly short chunks can break the connection between headings, conditions, and explanations.
- Overly long chunks can exceed the embedding model's input limit or consume too much of the chat model's context window during RAG.

There is no single size that fits every document type. An operations guide section, a policy clause, a long article, and a code block each have different structures. Start from data characteristics, then evaluate retrieval results on a real question set.

## 2. TokenTextSplitter and Its Key Parameters

`TokenTextSplitter` is a `DocumentTransformer` that accepts a `List<Document>` and returns a list of split documents. In Spring AI 2.1.0, create the splitter using its builder:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(documents);
```

Key parameters:

| Parameter | Unit | Default | Meaning |
|---|---|---:|---|
| `chunkSize` | tokens | 800 | Target size of each chunk |
| `minChunkSizeChars` | characters | 350 | Character threshold before the splitter searches for a punctuation cut point in a chunk exceeding the token limit |
| `minChunkLengthToEmbed` | characters | 5 | Retain only chunks longer than this threshold for embedding |
| `maxNumChunks` | chunks | 10,000 | Maximum number of chunks generated from a single input content |
| `chunkOverlap` | tokens | 0 | Number of trailing tokens from the previous chunk repeated at the start of the next |
| `encodingType` | tokenizer type | `CL100K_BASE` | Encoding used for counting tokens |
| `keepSeparator` | boolean | `true` | Preserve separators such as newline characters in the chunk |
| `punctuationMarks` | characters | `.`, `?`, `!`, `\n` | Characters used to locate sentence break points |

The constructors of `TokenTextSplitter` are marked deprecated in the current API line; using `TokenTextSplitter.builder()` keeps configuration readable and aligned with the library's evolution.

## 3. Distinguishing Tokens and Characters

`chunkSize` is measured in tokens, whereas `minChunkSizeChars` and `minChunkLengthToEmbed` are measured in characters. These two units cannot be converted using a fixed ratio.

A token is the unit a tokenizer uses to represent text for a model. A word can correspond to one token or multiple tokens; punctuation, whitespace, accented Vietnamese text, proper nouns, and source code all affect how text is tokenized. Therefore, 800 tokens does not equal 800 words or 800 characters.

`TokenTextSplitter` defaults to the `CL100K_BASE` encoding from the `jtokkit` library. The builder supports other encodings such as `P50K_BASE` and `O200K_BASE`. Select an encoding matching the tokenizer of the model in use if the provider and model configuration specify one.

For example, two passages of 800 characters each can have very different token counts:

- A Vietnamese prose passage containing compound words, punctuation, identifiers, or interspersed English terminology.
- A code snippet containing symbols, brackets, periods, and variable names.

Therefore, check token counts on representative data and never treat character counts as an exact proxy for a model's token limits.

## 4. Tuning chunkSize

`chunkSize` sets the target size in tokens. The default value for `TokenTextSplitter` is 800 tokens. You can increase or decrease it depending on content characteristics:

- **Decreasing `chunkSize`:** suitable when documents contain many short topics, require fine-grained retrieval, or need to cap the amount of context fed to a chat model. In return, vector count and embedding cost may increase.
- **Increasing `chunkSize`:** suitable when an idea requires multiple continuous explanatory paragraphs, such as procedures with interdependent conditions and steps. In return, results may include more content outside the core question.

Example configuring a 600-token target:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(600)
    .build();
```

Suppose a policy document contains definitions, applicability conditions, and execution procedures. If each section is brief, small chunks can help locate the exact item. If a condition only makes sense alongside the explanation immediately following it, overly small chunks may separate them. Increasing `chunkSize` preserves context, though it may cause vectors to represent multiple ideas.

Chunk size must also stay within the embedding model's limits. Do not choose a value right against the provider's maximum limit, since metadata included in the content, tokenizer differences, and discrepancies between the splitter's count and the service's tokenizer can push inputs over. Leave headroom and test with live requests.

## 5. Tuning minChunkSizeChars

`minChunkSizeChars` is the character threshold tied to locating a punctuation break point. When text exceeds `chunkSize`, the splitter decodes the token segment back into text and searches for an appropriate punctuation mark once at least this specified number of characters has accumulated. If found, the chunk is cut at that location to keep a sentence or passage relatively intact.

The default is 350 characters. You can raise the threshold to avoid cutting too early, or lower it if documents have short sentences and need splits closer to sentence boundaries.

Example:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(250)
    .build();
```

An important distinction: `minChunkSizeChars` does not guarantee that every output chunk will have at least 250 characters. It is a threshold for finding a sentence break within a chunk that already exceeded the token target. The final chunk or short input texts can still be shorter than this threshold.

If no suitable punctuation mark is found after the character threshold, the splitter still splits the token segment according to its splitting mechanics. Do not rely on this parameter to guarantee that every passage ends on a complete sentence.

## 6. Tuning minChunkLengthToEmbed

`minChunkLengthToEmbed` determines whether overly short chunks are kept in the output. The unit is characters; the default is 5. After splitting and trimming content, a chunk is added to the result list only if its length exceeds this value.

This parameter helps filter out tiny fragments such as stray punctuation, a few leftover characters, or content too short to meaningfully embed.

For example, with a 20-character threshold:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkLengthToEmbed(20)
    .build();
```

Chunks whose length does not exceed 20 characters will be omitted from the output. Be cautious when raising this threshold: a short title, error code, or product name may be critical searchable data despite its short length. If you need to retain these short fields, combine them with descriptive text before chunking or handle them in a dedicated indexing path.

`minChunkLengthToEmbed` differs from `minChunkSizeChars`: the first filters short chunks after splitting; the second influences where to look for a break point when a chunk exceeds the target token count.

## 7. Limiting Chunk Count With maxNumChunks

`maxNumChunks` caps the maximum number of chunks produced from a single input content (per `Document`). The default is 10,000. This acts as a safeguard when processing extremely long documents or anomalous data that could generate a huge number of chunks.

Example capping at 2,000 chunks:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMaxNumChunks(2000)
    .build();
```

Once the limit is reached, splitting for that document stops even if the source still has unprocessed content. Therefore, `maxNumChunks` is not a mechanism for arbitrarily sampling data and silently discarding the rest without monitoring.

In an ingestion pipeline, log the number of chunks produced per document. If many documents frequently hit the limit, review your input sources, `chunkSize`, structural splitting steps, and batching strategy. For an extremely long document, divide it into logical sections before passing each section through the splitter.

Do not set `maxNumChunks` excessively high merely to avoid truncation. A high limit can let a single malformed file produce tens of thousands of items to embed, driving up time, cost, and memory pressure. Set the cap according to your processing budget and emit alerts when chunk counts approach the limit.

## 8. Chunk Overlap and Punctuation Marks

### Chunk overlap

By default, adjacent chunks do not share content. If a sentence is cut right at a boundary, the preceding and following pieces may each lack enough context to convey the full meaning. `chunkOverlap` repeats a number of trailing tokens from the previous chunk at the start of the next chunk.

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .build();
```

With a 100-token overlap, the next chunk begins from the trailing tokens that appeared in the previous chunk. Overlap tokens count toward `chunkSize`, so chunks do not exceed the target size. Overlap must be non-negative and less than `chunkSize`.

Overlap can preserve boundary context, but it also introduces duplicate content into the vector store. Repeated tokens are embedded and stored in every chunk containing them, increasing token volume and storage footprint. Avoid large overlaps when passages already have clear natural boundaries.

### Punctuation marks for breaking segments

By default, the splitter looks for `.`, `?`, `!`, and the newline character `\n`. You can customize these via `withPunctuationMarks()`:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(300)
    .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
    .build();
```

For Vietnamese documents, you can add semicolons or colons if they commonly mark boundaries between ideas. Keep the list short and tailored to your document structure. Including a character that appears too frequently can cause the splitter to cut at meaningless positions.

Punctuation scanning applies only when the text exceeds `chunkSize` in tokens. Text with a token count less than or equal to the target size is kept as a single chunk rather than split simply because punctuation is present. `TokenTextSplitter` uses punctuation rules to improve boundaries; it does not perform deep semantic analysis like an AI model.

## 9. Complete Configuration in Spring Boot

You can expose the splitter as a bean so ingestion services share a unified configuration:

```java
import java.util.List;

import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DocumentChunkingConfiguration {

    @Bean
    TokenTextSplitter tokenTextSplitter() {
        return TokenTextSplitter.builder()
            .withChunkSize(800)
            .withMinChunkSizeChars(350)
            .withMinChunkLengthToEmbed(20)
            .withMaxNumChunks(5000)
            .withChunkOverlap(80)
            .withKeepSeparator(true)
            .withPunctuationMarks(List.of('.', '?', '!', ';', ':', '\n'))
            .build();
    }
}
```

This example serves as a starter configuration illustrating how the parameters work together. Suitable values must be determined using your system's data and metrics. If you need a non-default encoding, configure `withEncodingType(EncodingType.O200K_BASE)` and import `com.knuddels.jtokkit.api.EncodingType`.

A service can apply the splitter before writing to the vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentIndexingService {

    private final TokenTextSplitter splitter;
    private final VectorStore vectorStore;

    public DocumentIndexingService(
            TokenTextSplitter splitter,
            VectorStore vectorStore) {
        this.splitter = splitter;
        this.vectorStore = vectorStore;
    }

    public int index(List<Document> documents) {
        List<Document> chunks = splitter.apply(documents);
        if (chunks.isEmpty()) {
            return 0;
        }

        vectorStore.add(chunks);
        return chunks.size();
    }
}
```

`TokenTextSplitter` preserves the source document's metadata and copies it onto the generated chunks. As a result, fields such as `source`, `documentId`, `category`, or `tenantId` remain available for provenance tracking and filtering. If you need chunk sequence numbers, versions, or distinct chunk IDs, add those metadata fields in an explicit post-splitting step.

## 10. Choosing Initial Values and Evaluating Results

A practical approach is to create several experimental configurations and run them against the same labeled query set. For example:

| Test Config | `chunkSize` | `minChunkSizeChars` | `minChunkLengthToEmbed` | `maxNumChunks` | `overlap` |
|---|---:|---:|---:|---:|---:|
| Short chunks | 400 | 200 | 20 | 5,000 | 40 |
| Balanced | 800 | 350 | 20 | 5,000 | 80 |
| Long chunks | 1,200 | 500 | 30 | 5,000 | 100 |

These are experimental configurations, not universal optimal thresholds. During comparison, keep the embedding model, vector store, metadata filters, and query set fixed so that observed differences come from chunking.

Evaluate at least the following dimensions:

- **Recall@k:** whether chunks containing the required information appear in the top-k results.
- **MRR or nDCG:** whether relevant passages are ranked highly.
- **Context completeness:** whether chunks retain the conditions, definitions, and explanations needed to answer the question.
- **Noise:** whether results contain excessive irrelevant content simply because it sat adjacent to the right passage in the source document.
- **Indexing cost:** how chunk count, embedded tokens, processing time, and vector storage grow.
- **Query cost:** total tokens from retrieved chunks injected into the prompt and answer generation latency.

Never judge solely by the number of chunks created. A configuration generating fewer chunks may cut costs while losing the ability to retrieve fine details; one generating more chunks may boost recall while flooding the context with duplicate results.

## 11. Common Pitfalls When Tuning Chunking

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Chunks still exceed desired limit | Confusing tokens with characters or using a mismatched tokenizer | Verify encoding and the provider's actual token limits |
| Chunks cut mid-sentence | No suitable punctuation mark in the inspected text region | Customize punctuation marks, add overlap, or switch to structure-aware splitting |
| Many very short chunks dropped | `minChunkLengthToEmbed` set too high or documents have many short titles | Lower the threshold or merge headings with related content before splitting |
| Too many chunks generated | `chunkSize` too small, very long documents, or high overlap | Increase `chunkSize`, reduce overlap, or pre-split sources by structure |
| End of document not indexed | Hit `maxNumChunks` cap | Monitor chunk count, raise cap thoughtfully, or split documents into logical parts |
| Search results lack context | Chunks too small or boundaries separate conditions from explanations | Increase `chunkSize`, add overlap, or align boundaries with structure |
| Results contain excessive noise | Chunks too large or retrieving too many results | Decrease `chunkSize`, tune `topK`, and re-evaluate retrieval |

When changing chunking configuration for already indexed data, regenerate the corresponding chunks and embeddings. Continuing to query an index built with an old configuration while ingesting new data with a new configuration creates inconsistent chunk sizes and boundaries.

## 12. Recommended Tuning Workflow

1. Identify the token limits of both the embedding model and chat model used in your application.
2. Select a representative document set covering short text, long text, multi-level headings, lists, tables, and Vietnamese content mixed with technical terms.
3. Start with the default or a baseline configuration, recording chunk counts and token/character lengths.
4. Vary one parameter group at a time: `chunkSize`, character thresholds, `maxNumChunks`, and `overlap`; avoid changing everything at once.
5. Re-index into a test collection or namespace and run the same labeled query set.
6. Compare ranking quality, context completeness, embedding cost, storage footprint, and latency.
7. Choose the configuration that meets requirements, and record the splitter version and configuration in indexing metadata.

Chunk sizing is a core part of retrieval design. By properly tuning `chunkSize`, `minChunkSizeChars`, `minChunkLengthToEmbed`, and `maxNumChunks`, an application can balance precision, required context, vector count, and operational cost.

## References

- [Spring AI 2.1.0 – ETL Pipeline and TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 – Document Transformers](https://docs.spring.io/spring-ai/reference/rag/etl/transformers.html)
- [Spring AI 2.1.x API – TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html)
- [Spring AI 2.1.x API – TokenTextSplitter.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.Builder.html)
