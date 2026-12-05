# Controlling Text Truncation and Detecting Input Information Loss

Embedding quality depends directly on the text the model actually receives. A document can lose its ending, drop tables, omit headings, or get split mid-sentence during extraction, cleaning, chunking, or transmission to the embedding provider. If the application stores vectors without validating the inputs, this flaw can silently degrade search quality.

In Spring AI, **EmbeddingModel** accepts text and produces vectors, while **VectorStore** stores vectors alongside content and metadata for retrieval. Neither abstraction guarantees on its own that content was extracted completely or fits within the provider's token limits. The application must proactively validate data before embedding, log processing outcomes, and handle oversized inputs explicitly.

## 1. Where Does Text Truncation Occur?

A document processing pipeline spans multiple steps, and each step can drop information:

1. **Source extraction:** reading PDF, HTML, DOCX, or external system exports. Parsers may skip pages, tables, columns, characters, or text inside images.
2. **Cleaning:** stripping headers, footers, whitespace, corrupted characters, and boilerplate. Overly broad rules can delete critical content.
3. **Normalization:** converting Unicode, punctuation, whitespace, or formatting. Faulty transformations can alter codes, numbers, and symbols.
4. **Chunking:** bounding passage lengths to fit the model. Unchecked chunking can slice sentences, drop transitions between sections, or discard the end of a document.
5. **Embedding generation:** the model or provider API enforces token-based input limits. Depending on the service and settings, oversized inputs may be rejected or handled per provider policy.
6. **Storage:** the application might store processed text that differs from the text sent for embedding, causing displayed content to mismatch the vector.

Therefore, distinguish data loss inside your pipeline from model length limits. Both failures can produce the same symptom: search results fail to surface information that exists in the source document.

## 2. Distinguishing Characters, Bytes, and Tokens

Embedding model limits are typically defined in tokens, not character counts or byte counts. A token is the unit used by the model's tokenizer to represent text. One word can split into multiple tokens; punctuation, digits, identifiers, Unicode characters, and different languages also yield varying token counts.

For example, two passages of similar character length do not necessarily have the same token count:

~~~text
Passage A:
The service accepts requests within the configured timeout.

Passage B:
Dịch vụ tiếp nhận yêu cầu trong thời hạn đã được cấu hình.
~~~

You cannot rely on a fixed rule of thumb like “one token equals four characters” to guarantee every input stays within bounds. The token-to-character ratio varies by tokenizer, language, and content. In particular, accented Vietnamese text, code strings, URLs, tables, and PDF-extracted text must be measured using an appropriate tokenizer.

| Quantity | What it is used for | Can it replace token count? |
|---|---|---|
| Character count | Statistics, UI limits, or anomaly checks on text | No |
| Byte count | Estimating network transfer and storage sizes | No |
| Token count | Checking input limits per tokenizer | Suitable metric, if tokenizer matches |
| Whitespace-split word count | Simple statistics for certain languages | No |

Use the tokenizer corresponding to your active embedding model. If a provider updates its tokenizer or model, update your estimation logic and re-verify limits.

## 3. Understanding Provider Input Limits

Each model has its own input limit, typically specified as maximum tokens per input. Some APIs also enforce caps on inputs per request, total tokens per batch, or payload size. These limits vary across models, versions, and providers.

Never take one model's limit and apply it across all providers. For example, **text-embedding-3-small** has its own input limit per OpenAI documentation; an embedding model running via Ollama or another provider may have a different context length and behavior. Always identify:

- Exact name and version of the invoked model.
- Maximum tokens per input.
- Total token and item limits per batch, if applicable.
- Whether the provider errors on overflow or truncates automatically.
- Whether a truncate option, if available, is enabled or disabled.
- Whether the API returns usage or token counts for reconciliation.

Overflow behavior differs across services. Some APIs reject the request with an error; some SDKs or pipelines truncate text before sending; some services expose options for long inputs. Never assume a successful request means the model consumed the entire text.

## 4. Choosing a Policy for Oversized Inputs

When a passage exceeds the token limit, the application needs an explicit policy. Common choices:

| Policy | How it works | When suitable |
|---|---|---|
| Reject and report error | Do not send oversized inputs; fail with source identifier | Data must remain complete with zero content loss |
| Split into multiple chunks | Divide text into smaller passages and embed each | Long documents requiring passage-level search |
| Trim per business rules | Retain only fields designated as essential | Structured fields with intentional content bounds |
| Use provider truncation option | Let the provider truncate excess input per config | Only when business rules accept content loss and log it |

For knowledge bases or RAG systems, chunking is usually preferable because each vector represents a specific unit of content. However, chunking must preserve context and avoid dropping critical conditions. If business rules require storing all content without loss, reject or route documents to an error-handling queue when safe splitting fails.

Never silently slice the first N characters just to fit under the cap. Doing so can cut mid-sentence, discard trailing exceptions or conditions, and misrepresent the model's true token limit.

## 5. Measuring Tokens Before Calling EmbeddingModel

A pre-flight validation step catches oversized inputs early. The counter must use a tokenizer compatible with the model. If no local tokenizer library is available in the project, invoke a counting endpoint from the provider's SDK/service or build a dedicated adapter.

The example below illustrates a provider-independent validation gate:

~~~java
public interface TokenCounter {
    int countTokens(String text);
}

public record EmbeddingInput(
        String sourceId,
        String text,
        int tokenCount) {
}

public class EmbeddingInputValidator {

    private final TokenCounter tokenCounter;
    private final int maxInputTokens;

    public EmbeddingInputValidator(
            TokenCounter tokenCounter,
            int maxInputTokens) {
        this.tokenCounter = tokenCounter;
        this.maxInputTokens = maxInputTokens;
    }

    public EmbeddingInput validate(String sourceId, String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                "Embedding input must not be blank");
        }

        int tokenCount = tokenCounter.countTokens(text);
        if (tokenCount > maxInputTokens) {
            throw new IllegalArgumentException(
                "Input exceeds embedding token limit: "
                    + sourceId + ", tokens=" + tokenCount);
        }

        return new EmbeddingInput(sourceId, text, tokenCount);
    }
}
~~~

**TokenCounter** is an application-defined abstraction; implement it with a tokenizer compatible with the actual model. **maxInputTokens** must come from per-model configuration rather than a hardcoded constant shared across all providers. In production, translate validation exceptions into observable, retryable ingestion states instead of failing an entire batch of documents.

Only after validation should the application send text to **EmbeddingModel** or add **Document** items to **VectorStore**. When **VectorStore** handles embedding internally, place validation ahead of the add call so you do not rely on backend length checks.

## 6. Token-Aware Chunking with Source Provenance

Chunking should rely on token counts or a verified token-bounded strategy. Each chunk should target a size safely below the model's limit to leave headroom for prepended titles, field labels, or surrounding context.

A safe chunking workflow can follow these steps:

1. Split the document along natural boundaries such as headings, paragraphs, sections, or table rows.
2. Count tokens for each segment using the model's tokenizer.
3. Merge adjacent segments up to the target chunk threshold.
4. If an individual segment still exceeds the limit, split further along sentence or safe boundaries.
5. Add moderate overlap to preserve continuity between passages where needed.
6. Re-count tokens after prepending titles, semantic metadata, or prefixes.
7. Record each chunk's position within the source document.

Example:

~~~text
Source document: refund-policy.pdf

Chunk 0:
Title: Refund Policy
Content: Customers may submit a request within seven days...
Metadata: documentId=refund-policy, chunkIndex=0, pageStart=1

Chunk 1:
Title: Refund Policy - Conditions
Content: Products must remain in original condition with a receipt...
Metadata: documentId=refund-policy, chunkIndex=1, pageStart=1

Chunk 2:
Title: Refund Policy - How to Submit a Request
Content: Customers submit requests via...
Metadata: documentId=refund-policy, chunkIndex=2, pageStart=2
~~~

Chunks may include overlap to preserve context, but avoid excessive repetition, which inflates embedding calls, storage usage, and the risk of returning near-duplicate results.

### 6.1. Preserving Positional Traces

Each chunk should store metadata such as **documentId**, **chunkIndex**, **pageStart**, **pageEnd**, **startOffset**, **endOffset**, or identifiers matching the source format. This enables verifying which segments were processed, spotting gaps in chunk sequences, and citing the exact source passage.

Offsets must follow a single convention matching the text pipeline—such as Unicode character indices in normalized strings or byte offsets in raw source content. Do not mix pre-normalization and post-normalization offsets without explicitly documenting the convention.

## 7. Detecting Information Loss Before and After Embedding

Vectors are semantically compressed numerical representations; you cannot inspect a vector alone to reconstruct verbatim text or prove every sentence from the source was embedded. Therefore, loss detection must rely on text checks and processing traces rather than inspecting vector components.

### 7.1. Checks Immediately After Extraction

Compare extracted output against the source:

- Does the count of read pages or records match the source?
- Are there unexpectedly blank pages, duplicated blocks, or text ending abruptly?
- Were headings, tables, lists, and footnotes preserved?
- Are there replacement characters, encoding corruptions, or anomalous strings?
- For structured documents, did section counts or key row counts drop unexpectedly?

For scanned PDFs, text-only parsers cannot read text embedded in images. Add OCR or a dedicated pipeline step if that content falls within search scope.

### 7.2. Checks After Cleaning and Chunking

Record sizes and token counts at each stage:

| Stage | Metrics to record |
|---|---|
| Source | Identifier, page count, byte size, or checksum |
| Post-extraction | Character count, paragraph count, pages containing text |
| Post-cleaning | Character/token count, items dropped by rules |
| Post-chunking | Chunk count, tokens per chunk, start/end positions |
| Pre-provider call | Model, tokenizer, token count, and enforced limit |
| Post-provider call | Request status, errors, usage if returned, vector count received |

If cleaned text is unusually short compared to the input, or large gaps appear between chunk offsets, flag the document for inspection. Metrics such as retained character ratio or tokens per page help spot anomalies, though they do not prove which specific content was lost. Set thresholds per document type and investigate outliers.

### 7.3. Verifying Provider Responses

If the API or SDK returns processed token counts, log usage and compare against expected token counts. If the provider fails due to oversized input, record the error with the model, sourceId, and token count so the document enters reprocessing.

Not every abstraction or provider returns granular usage through the same API. When your **EmbeddingModel** does not expose token usage, record the pre-request estimated token count, success/failure status, and returned vector count. Never treat a successful request as definitive proof that the provider used the entire text if truncation behavior has not been verified.

## 8. Recording and Handling Truncated or Failed Inputs

Each ingestion run should assign statuses clear enough for operations teams to distinguish:

- **ACCEPTED:** content is valid and within bounds.
- **CHUNKED:** long document was split into valid chunks.
- **REJECTED_TOO_LONG:** input exceeded limits and was not processed.
- **EXTRACTION_INCOMPLETE:** extraction showed signs of missing content.
- **PROVIDER_ERROR:** provider rejected or errored while generating embeddings.
- **EMBEDDED:** all expected vectors were received and stored successfully.

The status names above illustrate an application-level business state model, not a built-in Spring AI enum.

A tracking record might look like:

~~~json
{
  "sourceId": "refund-policy.pdf",
  "model": "text-embedding-3-small",
  "tokenizer": "provider-compatible-tokenizer",
  "inputTokenCount": 2140,
  "maxInputTokens": 8191,
  "chunkCount": 3,
  "embeddedChunkCount": 3,
  "status": "EMBEDDED",
  "pipelineVersion": "v2"
}
~~~

Numeric values in the example illustrate log structure only. Limits must come from documentation for the active model. Never log full sensitive document text for debugging; log source IDs, checksums, counts, offsets, and error codes instead.

If only a single chunk fails, retry that chunk under a bounded retry policy. If the provider reports input too long, re-chunk smaller rather than retrying the exact same payload repeatedly. For authentication, configuration, or quota errors, repeated retries rarely resolve the root cause.

## 9. Testing Provider Truncation Behavior

Before promoting an embedding provider to production, build a test suite with inputs of increasing length:

1. Input well below the limit.
2. Input near the limit.
3. Input slightly over the limit.
4. Input containing Vietnamese, identifiers, URLs, punctuation, and Unicode characters.
5. Input placing critical facts at the beginning, middle, and end.

Record status codes, error types, token usage where available, and returned vector counts. Verify whether the provider rejects, truncates, or applies a configurable option. Re-run this verification whenever changing models, SDK versions, starters, or configuration.

To test the internal pipeline, insert sentinel markers at the start, middle, and end of test documents in staging, then verify the post-extraction and post-chunking text still retains every marker. This catches text-pipeline drops; it does not directly prove the model consumed every token, so still check provider behavior via documentation and returned usage.

## 10. Controlling Costs Without Losing Information

Truncating inputs lowers token counts at the risk of discarding vital facts. Increasing chunk overlap or injecting excessive headings also inflates tokens and vectors. Optimization must balance retrieval quality, cost, and latency.

Practical techniques:

- Strip repeated headers/footers, navigation menus, and boilerplate once verified to carry no searchable information.
- Keep titles and concise context rather than prepending the entire table of contents to every chunk.
- Split at sentence, paragraph, section, or table boundaries to avoid slicing mid-thought.
- Tune chunk size and overlap using a representative query set.
- Batch within the provider's item and total token limits.
- Skip re-embedding when content and pipeline version have not changed.
- Store checksums or hashes of normalized content to detect unchanged documents.
- Monitor average tokens, max tokens, overflow error rates, and cost per source.

Never strip conditions, exceptions, effective dates, or figures solely to save tokens. In policy documents, contracts, or technical guides, a single short sentence at the end can alter the meaning of an entire rule.

## 11. Recommended Input-Control Workflow

An ingestion pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A["Source document"] --> B["Extract text"]
    B --> C["Verify completeness"]
    C -->|Missing or corrupted| X["Flag for reprocessing"]
    C -->|Valid| D["Controlled cleaning"]
    D --> E["Split structurally"]
    E --> F["Count tokens per chunk"]
    F --> G{"All chunks within limit?"}
    G -->|No| H["Split smaller or reject"]
    H --> F
    G -->|Yes| I["Generate embeddings"]
    I --> J{"Provider succeeded?"}
    J -->|No| K["Log error and retry appropriately"]
    J -->|Yes| L["Store vector, text, and metadata"]
    L --> M["Reconcile chunk count and source trace"]
    M --> N["Mark complete"]
~~~

At every step, preserve the source identifier and pipeline version. When an error occurs, the system can reprocess the exact affected document or chunk without re-ingesting the entire knowledge base.

## 12. Implementation Principles with Spring AI

When using **EmbeddingModel** and **VectorStore**, uphold these principles:

1. Obtain token limits from the exact model and provider; never infer them from character counts.
2. Use a compatible tokenizer to validate inputs before sending requests.
3. Split long documents into semantically bounded chunks with safety headroom below the limit.
4. Store source identifiers, chunk positions, and pipeline versions for traceability.
5. Inspect text after extraction, cleaning, and chunking to catch missing content.
6. Log provider errors, usage, and returned vector counts whenever available.
7. Never use vectors to conclude that source text was fully embedded; verify text and processing traces instead.
8. Retry according to error cause; split oversized inputs rather than resending the same payload.
9. Re-measure retrieval quality after changing tokenizers, models, chunk sizes, or cleaning rules.

Embeddings can only represent the content your pipeline actually delivers to the model. By enforcing token-aware length controls, preserving chunk boundaries, and recording processing traces, a Spring AI application can catch missing data early, handle oversized inputs deliberately, and maintain stable retrieval quality.
