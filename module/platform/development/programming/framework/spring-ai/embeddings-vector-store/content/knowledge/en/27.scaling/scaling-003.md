# Implementing a Custom DocumentTransformer or BatchingStrategy for Specialized Data

In a Spring AI ingestion pipeline, data often needs normalization before generating embeddings and storing it in a `VectorStore`. Some sources have custom schemas, numerous metadata fields, heterogeneous content, or information that should not be included in embeddings. Meanwhile, some embedding providers simultaneously limit the number of `Document`s, total tokens, and payload size per request. Two appropriate extension points for these scenarios are `DocumentTransformer` and `BatchingStrategy`.

`DocumentTransformer` modifies a list of `Document`s during the transform stage of ETL: normalizing text, constructing domain-specific embedding text, adding metadata, filtering out invalid records, or splitting one `Document` into multiple smaller `Document`s. `BatchingStrategy` decides how `Document`s are grouped into smaller embedding requests to respect provider limits or optimize payloads.

This article covers choosing the right extension point, designing transformers for specialized data, implementing batching by tokens/count/byte size, registering them with Spring Boot or `VectorStore` builders, verifying result ordering, handling oversized data, and operating retryable pipelines. Examples use Spring AI 2.1.0 APIs; verify the BOM and documentation for your exact project version before applying.

## 1. Where the two extension points sit in ETL

Spring AI models ingestion around three components:

- `DocumentReader`: reads a source and produces `List<Document>`.
- `DocumentTransformer`: transforms the list of `Document`s before writing.
- `DocumentWriter`: writes the list of `Document`s to a target, typically a `VectorStore`.

Overall flow:

~~~text
Custom data source
        |
        v
   DocumentReader
        |
        v
 Raw List<Document>
        |
        v
 DocumentTransformer
        |
        +--> normalize content
        +--> filter / validate data
        +--> enrich metadata
        +--> split into child documents
        |
        v
 Embedding-ready List<Document>
        |
        v
     VectorStore
        |
        v
 EmbeddingModel + BatchingStrategy
        |
        +--> batch 1
        +--> batch 2
        +--> batch 3
        |
        v
 Vector database
~~~

The two extension points operate at different stages:

| Extension point | Decision | Example |
|---|---|---|
| DocumentTransformer | Which Documents are written and what content gets embedded | Normalize support tickets, strip PII, create chunks by log structure |
| BatchingStrategy | How Documents are grouped into embedding requests | Limit to 32 items, 6,000 tokens, and 512 KB per request |

A transformer may change the number of `Document`s and their content. `BatchingStrategy` must preserve every `Document` and their relative order; it only partitions the list into groups.

## 2. API contracts in Spring AI 2.1.0

### 2.1. DocumentTransformer

`DocumentTransformer` resides in `org.springframework.ai.document` and extends `Function<List<Document>, List<Document>>`.

Abbreviated contract:

~~~java
public interface DocumentTransformer
        extends Function<List<Document>, List<Document>> {

    default List<Document> transform(List<Document> documents) {
        return apply(documents);
    }
}
~~~

Implementations typically override `apply()`. The `transform()` method reflects ETL terminology, while `apply()` comes from `Function`.

A transformer can:

- Return the same number of `Document`s with modified content or metadata.
- Filter out `Document`s that fail policy checks.
- Produce multiple child `Document`s from a single parent `Document`.
- Combine multiple `Document`s if domain logic allows.
- Leave a `Document` unchanged if its content type is out of scope.

When a transformer creates new `Document`s, intentionally manage IDs, metadata, source references, and versions. Never generate random IDs on every run if the pipeline requires idempotent retries.

### 2.2. BatchingStrategy

`BatchingStrategy` resides in `org.springframework.ai.embedding` and has a single method:

~~~java
public interface BatchingStrategy {

    List<List<Document>> batch(List<Document> documents);
}
~~~

An input list is partitioned into a list of batches. Spring AI's contract requires **preserving `Document` order** because returned embeddings are mapped back to `Document`s by list position.

Example input:

~~~text
[A, B, C, D, E, F]
~~~

A valid partitioning:

~~~text
Batch 1: [A, B]
Batch 2: [C, D, E]
Batch 3: [F]
~~~

An invalid partitioning when input order must be preserved:

~~~text
Batch 1: [A, C]
Batch 2: [B, D]
Batch 3: [E, F]
~~~

Grouping `Document`s out of order can pair vectors with the wrong `Document`, causing content and embeddings to no longer match. If you need to segregate by model, tenant, or data region, split the pipeline before calling embedding, or ensure the strategy preserves order within the list it receives.

## 3. When do you need a custom implementation?

Do not build a custom extension just to tweak a few numbers already supported by Spring AI. Start with built-in implementations and extend only when existing configuration cannot satisfy the requirement.

### 3.1. Use DocumentTransformer when

- The data source has a custom schema that must be mapped into semantic text.
- Content contains boilerplate, headers/footers, or technical fields unhelpful for semantic search.
- You need to normalize Unicode, units of measurement, timestamps, or terminology.
- You need to redact sensitive data before sending it to an embedding provider.
- You need to add standardized metadata such as `sourceType`, `product`, `locale`, `documentVersion`.
- One record must be split into multiple `Document`s by event, section, or entity.
- Embedding content needs to differ from display/citation content.
- Incomplete records must be dropped or routed to a quarantine workflow.

### 3.2. Use BatchingStrategy when

- The provider limits the number of input items per request.
- The provider limits total tokens per request.
- The provider limits payload size in bytes.
- Data lengths vary widely and an oversized batch must be avoided.
- An endpoint has request-based quotas or payload-dependent operational costs.
- Requests must stay within thresholds enforced by a network gateway or proxy.
- The default token estimator does not match how content is formatted in your application.

### 3.3. Do not use the wrong extension point

| Requirement | Appropriate place to handle |
|---|---|
| Splitting PDFs into chunks by token/heading | DocumentTransformer |
| Adding category or tenant metadata | DocumentTransformer |
| Redacting emails/secrets before embedding | DocumentTransformer or a security preprocessing step |
| Limiting to at most 50 Documents per embedding request | BatchingStrategy |
| Limiting total tokens per request | BatchingStrategy |
| Limiting payload bytes per request | BatchingStrategy |
| Retrying HTTP 429 with exponential backoff | Provider/client retry/resilience layer |
| Limiting concurrent requests | Job scheduler, executor, or rate limiter |
| Limiting row count per database transaction | VectorStore/database write configuration |
| Choosing a different model or endpoint per tenant | Router/pipeline/model selection before EmbeddingModel |

`BatchingStrategy` only splits the list for the embedding path. It does not orchestrate retries, rate limits, concurrency, or database batch inserts. Similarly, `DocumentTransformer` should not become the place managing every operational policy of the pipeline.

## 4. Designing transformers for specialized data

A well-designed transformer needs a clear data contract before writing code.

### 4.1. Define what content gets embedded

Avoid concatenating all metadata into the text. Select fields meaningful for queries.

Suppose a support ticket has the following data:

~~~json
{
  "ticketId": "T-1042",
  "customerId": "C-889",
  "product": "vector-search",
  "category": "latency",
  "locale": "vi",
  "priority": "high",
  "traceId": "8f12...",
  "description": "Query latency increased after increasing the chunk count."
}
~~~

The embedding text could be:

~~~text
Product: vector-search
Category: latency
Language: vi
Priority: high
Description:
Query latency increased after increasing the chunk count.
~~~

Fields like `ticketId`, `customerId`, and `traceId` usually belong in metadata or a management store. They do not help semantic matching and can add noise to embeddings. Trace IDs can have very high cardinality; do not put them into embedding text merely for debugging convenience.

### 4.2. Separate embedding text from metadata

Some fields serve semantic search; others serve exact filtering.

| Field type | Examples | How to store |
|---|---|---|
| Semantic content | Description, symptom, resolution | Embedding text |
| Classification | Product, category, locale | Metadata filter; optionally in text if semantically useful |
| Identifiers | Ticket ID, source ID | Metadata |
| Tracing | Trace ID, request ID | Metadata / separate logs |
| Sensitive data | Email, phone, access token | Redact or remove before embedding |
| Versioning | Source version, transformer version | Metadata |

Never use metadata as a substitute for authorization. Tenant or ACL filters must be constructed from a trusted security context and enforced at the data access layer.

### 4.3. Deterministic normalization

Given the same `Document` and the same transformer version, the output should be identical. Common steps include:

1. Normalize Unicode to NFC if sources may use multiple encodings.
2. Normalize newlines and whitespace.
3. Strip known boilerplate.
4. Normalize aliases or terminology using a versioned dictionary.
5. Standardize units according to domain conventions.
6. Redact sensitive fields per policy.
7. Build content using a stable template.
8. Add the transformer's version metadata.

Do not arbitrarily lowercase all content, strip Vietnamese diacritics, or remove punctuation. These operations can destroy meaning, identifiers, or technical syntax.

### 4.4. Preserve provenance

A transformer may alter the text used for embedding. If the application needs to display original content or produce accurate citations, keep source references, source versions, and offsets in metadata or a separate content store.

A safe strategy is:

- `VectorStore` stores normalized embedding text and metadata.
- The source repository stores immutable original content by version.
- Metadata retains `sourceId`, `sourceVersion`, and `transformerVersion`.
- When displaying results, the application fetches the source by ID/version and verifies permissions.

If you simply overwrite original text with redacted/normalized text without keeping the source, the application may lose the ability to reconstruct the original content.

## 5. DocumentTransformer example: normalizing support tickets

The example below converts a ticket into structured embedding text. The transformer preserves the original ID and metadata, adds the transformation rule version, and uses an injected redactor to sanitize sensitive information.

Redaction interface:

~~~java
public interface SensitiveTextRedactor {

    String redact(String text);
}
~~~

Transformer:

~~~java
import java.text.Normalizer;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.stereotype.Component;

@Component
public class SupportTicketTransformer implements DocumentTransformer {

    private static final String TRANSFORMER_VERSION = "support-ticket-v2";

    private final SensitiveTextRedactor redactor;

    public SupportTicketTransformer(SensitiveTextRedactor redactor) {
        this.redactor = redactor;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        Objects.requireNonNull(documents, "documents must not be null");

        return documents.stream()
            .map(this::transformOne)
            .collect(Collectors.toList());
    }

    private Document transformOne(Document source) {
        if (!source.isText()) {
            throw new IllegalArgumentException(
                "SupportTicketTransformer only accepts text documents: "
                    + source.getId()
            );
        }

        String originalText = source.getText();
        if (originalText == null || originalText.isBlank()) {
            throw new IllegalArgumentException(
                "Ticket document has empty text: " + source.getId()
            );
        }

        String normalized = normalize(originalText);
        String safeDescription = redactor.redact(normalized);

        String product = metadataString(source, "product");
        String category = metadataString(source, "category");
        String locale = metadataString(source, "locale");
        String priority = metadataString(source, "priority");

        StringBuilder embeddingText = new StringBuilder();

        appendField(embeddingText, "Product", product);
        appendField(embeddingText, "Category", category);
        appendField(embeddingText, "Language", locale);
        appendField(embeddingText, "Priority", priority);

        embeddingText.append("Issue description:\n")
            .append(safeDescription.strip());

        return source.mutate()
            .text(embeddingText.toString())
            .metadata("transformerVersion", TRANSFORMER_VERSION)
            .build();
    }

    private String normalize(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFC)
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .replaceAll("[\\t ]+", " ")
            .strip();
    }

    private String metadataString(Document document, String key) {
        Object value = document.getMetadata().get(key);
        return value instanceof String text ? text.strip() : null;
    }

    private void appendField(
            StringBuilder target,
            String label,
            String value) {

        if (value != null && !value.isBlank()) {
            target.append(label)
                .append(": ")
                .append(value)
                .append('\n');
        }
    }
}
~~~

Notable points:

- `DocumentTransformer` processes an entire list of `Document`s, not just a single record.
- `Document.mutate()` creates a builder from the existing `Document`, preserving ID, metadata, score, and content formatter when changing only the text.
- The transformer includes only allowlisted metadata fields in the embedding text.
- `SensitiveTextRedactor` is a separate dependency so redaction policies can be tested and evolved independently.
- `transformerVersion` helps trace which rules produced the data.
- The example fails fast on non-text or blank `Document`s. Production pipelines can validate and quarantine bad records before the transformer so a single bad record does not halt the entire batch.

Never put customer IDs, emails, phone numbers, tokens, or trace IDs into embedding text. If those values are needed for filtering or auditing, store them in metadata or governance stores per data policy.

## 6. Combining transformers with an ETL pipeline

Spring AI lets you wire readers, transformers, and writers together:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SupportTicketIngestionService {

    private final DocumentReader ticketReader;
    private final DocumentTransformer ticketTransformer;
    private final VectorStore vectorStore;

    public SupportTicketIngestionService(
            DocumentReader ticketReader,
            SupportTicketTransformer ticketTransformer,
            VectorStore vectorStore) {
        this.ticketReader = ticketReader;
        this.ticketTransformer = ticketTransformer;
        this.vectorStore = vectorStore;
    }

    public void ingest() {
        List<Document> sourceDocuments = ticketReader.read();

        List<Document> embeddingDocuments =
            ticketTransformer.transform(sourceDocuments);

        if (!embeddingDocuments.isEmpty()) {
            vectorStore.write(embeddingDocuments);
        }
    }
}
~~~

In this example, `DocumentReader` and `DocumentTransformer` are injected by interface. If the application has multiple beans of the same type, use `@Qualifier` or inject by bean name to select the right pipeline.

Transformers can be split into multiple stages:

~~~text
Reader
  |
  v
Schema validation
  |
  v
PII redaction
  |
  v
Domain normalization
  |
  v
Chunking / splitting
  |
  v
Metadata enrichment
  |
  v
VectorStore
~~~

Each step should have a single, easily testable responsibility. When a pipeline has multiple stages, you can create an application-defined `CompositeDocumentTransformer` to invoke each transformer sequentially. Do not mistake this composite for a built-in Spring AI class.

## 7. A transformer can produce multiple Documents

A common case is a single record containing multiple events. Instead of embedding the entire payload as one block, the transformer can emit one `Document` per event.

Example:

~~~text
A device emits 3 events:
  - temperature threshold exceeded
  - connection interrupted
  - device automatically restarted

Transformer produces:
  - device-17-event-001
  - device-17-event-002
  - device-17-event-003
~~~

When splitting one `Document` into multiple `Document`s:

- Child IDs must be deterministic from source ID, version, and event index.
- Metadata must retain the parent ID and source version.
- Never reuse the same ID across multiple children.
- Each child must contain enough context to be understood independently.
- If a child is too short, prepend the device type, event type, or meaningful field names.
- Record the number of children created to reconcile against the actual vector count.

A transformer may return multiple `Document`s for a single input, but it must ensure IDs and metadata do not mix up sources. If long documents require chunking, you can use `TokenTextSplitter` or a custom splitter before or after the transformer depending on business order.

## 8. When to run TokenTextSplitter before a custom transformer?

`TokenTextSplitter` is already a built-in `DocumentTransformer`. It splits text by tokens and lets you configure chunk size, overlap, punctuation, minimum chunk length, and maximum chunks.

Example:

~~~java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .withMinChunkSizeChars(350)
    .withMaxNumChunks(5000)
    .build();

List<Document> chunks = splitter.apply(documents);
~~~

Choose the order based on your content:

- Normalize first and then split if you need to strip boilerplate or standardize newlines.
- Split first and then enrich if metadata enrichment applies per chunk.
- Redact before splitting if sensitive data might otherwise be duplicated across multiple chunks.
- For structured data, split by record/section first and then use `TokenTextSplitter` as a final token-bounding layer.

Overlap increases the total tokens embedded because boundary content appears in multiple chunks. Measure retrieval gains against embedding and storage costs.

## 9. Spring AI's default batching

Spring AI provides `BatchingStrategy` to partition a `Document` list into smaller embedding requests. The default implementation is `TokenCountBatchingStrategy`.

Characteristics of the default strategy:

- Estimates token counts for `Document` content.
- Groups `Document`s into batches not exceeding the configured token threshold.
- Supports a reserve percentage for headroom.
- Rejects a single `Document` exceeding the threshold rather than silently truncating content.
- Preserves `Document` order across batches.

Example configuring `TokenCountBatchingStrategy`:

~~~java
import com.knuddels.jtokkit.api.EncodingType;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingConfiguration {

    @Bean
    BatchingStrategy batchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8000,
            0.10
        );
    }
}
~~~

`8000` is the initial input limit in the example; a 10% reserve lowers the effective utilization threshold. The right value must be based on the active model/provider limit—never apply one model's defaults blindly across all providers.

If the model's tokenizer differs from the selected encoding, token estimates may be inaccurate. Use a matching estimator or pick a conservative threshold, then verify with real requests.

## 10. How customizable is TokenCountBatchingStrategy?

`TokenCountBatchingStrategy` supports:

- Encoding type.
- Maximum input token count.
- Reserve percentage.
- `ContentFormatter`.
- `MetadataMode`.
- Custom `TokenCountEstimator`.

If specialized data only needs a different token limit or tokenizer, configure the built-in strategy before writing a new implementation.

Example using a custom estimator:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new YourDomainTokenCountEstimator();

TokenCountBatchingStrategy strategy = new TokenCountBatchingStrategy(
    estimator,
    6000,
    0.12,
    Document.DEFAULT_CONTENT_FORMATTER,
    MetadataMode.NONE
);
~~~

`YourDomainTokenCountEstimator` is an application-provided implementation. The estimator must measure the exact content sent by `EmbeddingModel`. If the model embeds metadata into the input text while the estimator only counts `getText()`, actual provider limits could be exceeded.

Do not raise the token limit excessively just to avoid exceptions. On models without auto-truncation, requests will still fail. On models with auto-truncation, trailing content gets silently cut off and embeddings lose critical information.

## 11. When do you need a custom BatchingStrategy?

Suppose an embedding endpoint has these limits:

- At most 32 input items per request.
- At most 6,000 total tokens.
- At most 512 KB UTF-8 payload.

`TokenCountBatchingStrategy` handles token limits, but does not directly enforce item count and payload byte limits simultaneously. A custom strategy can enforce all three conditions.

A valid batch must satisfy:

~~~text
documentCount <= maxDocuments
sum(tokenCount(document)) <= maxTokens
sum(utf8Bytes(document)) <= maxPayloadBytes
~~~

If adding a `Document` pushes any condition over the threshold, close the current batch and start the next one.

The limits above are examples for a specific endpoint. Read your provider documentation and measure actual payloads; do not treat 32, 6,000, or 512 KB as universal defaults.

## 12. Implementing PayloadBoundBatchingStrategy

The following implementation bounds tokens, `Document` count, and total UTF-8 size simultaneously. It preserves input order and rejects single `Document`s that exceed limits.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class PayloadBoundBatchingStrategy
        implements BatchingStrategy {

    private final TokenCountEstimator tokenEstimator;
    private final int maxTokens;
    private final int maxDocuments;
    private final int maxPayloadBytes;

    public PayloadBoundBatchingStrategy(
            TokenCountEstimator tokenEstimator,
            int maxTokens,
            int maxDocuments,
            int maxPayloadBytes) {

        this.tokenEstimator = Objects.requireNonNull(tokenEstimator);
        if (maxTokens <= 0 || maxDocuments <= 0 || maxPayloadBytes <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }

        this.maxTokens = maxTokens;
        this.maxDocuments = maxDocuments;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    public List<List<Document>> batch(List<Document> documents) {
        Objects.requireNonNull(documents, "documents must not be null");

        if (documents.isEmpty()) {
            return List.of();
        }

        List<List<Document>> batches = new ArrayList<>();
        List<Document> currentBatch = new ArrayList<>();

        int currentTokens = 0;
        int currentBytes = 0;

        for (Document document : documents) {
            if (document == null || !document.isText()) {
                throw new IllegalArgumentException(
                    "This batching strategy accepts text documents only"
                );
            }

            String embeddingContent =
                document.getFormattedContent(MetadataMode.NONE);

            int documentTokens = tokenEstimator.estimate(embeddingContent);
            int documentBytes = embeddingContent.getBytes(
                StandardCharsets.UTF_8
            ).length;

            if (documentTokens > maxTokens
                    || documentBytes > maxPayloadBytes) {
                throw new IllegalArgumentException(
                    "Document exceeds a single-request limit: "
                        + document.getId()
                );
            }

            boolean exceedsLimits =
                !currentBatch.isEmpty()
                && (
                    currentBatch.size() >= maxDocuments
                    || currentTokens + documentTokens > maxTokens
                    || currentBytes + documentBytes > maxPayloadBytes
                );

            if (exceedsLimits) {
                batches.add(List.copyOf(currentBatch));
                currentBatch.clear();
                currentTokens = 0;
                currentBytes = 0;
            }

            currentBatch.add(document);
            currentTokens += documentTokens;
            currentBytes += documentBytes;
        }

        if (!currentBatch.isEmpty()) {
            batches.add(List.copyOf(currentBatch));
        }

        return List.copyOf(batches);
    }
}
~~~

This implementation has several important characteristics:

1. Never reorders `Document`s by token count or byte size.
2. Closes a batch only when adding the next `Document` would exceed a limit.
3. Never returns empty inner batches.
4. Returns `List.copyOf()` so callers cannot accidentally mutate batch structures.
5. An oversized single `Document` throws an exception.
6. The strategy never truncates, drops, or overwrites content.

The example uses `MetadataMode.NONE`, assuming the embedding path also uses text only. If `EmbeddingModel` formats metadata into the input, use the same `ContentFormatter` and `MetadataMode` during estimation; otherwise, token counts and payload byte counts will not reflect the actual request.

This example handles text `Document`s only. If your application embeds media, you need a strategy that estimates media payloads per provider rules or routes media to a separate pipeline.

## 13. Registering a custom BatchingStrategy with Spring Boot

You can register a bean for `VectorStore` auto-configuration to pick up:

~~~java
import com.knuddels.jtokkit.api.EncodingType;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DomainEmbeddingBatchConfiguration {

    @Bean
    TokenCountEstimator tokenCountEstimator() {
        return new JTokkitTokenCountEstimator(EncodingType.CL100K_BASE);
    }

    @Bean
    BatchingStrategy domainBatchingStrategy(
            TokenCountEstimator tokenCountEstimator) {

        return new PayloadBoundBatchingStrategy(
            tokenCountEstimator,
            6000,
            32,
            512 * 1024
        );
    }
}
~~~

When a custom `BatchingStrategy` bean exists, auto-configured `VectorStore` beans use it instead of the default strategy. That means a global bean can affect multiple `VectorStore`s in the same application context.

If an application uses multiple providers with different limits, avoid a single global strategy that is too strict or too loose for all of them. Build each `VectorStore` via its builder and pass a dedicated strategy if the builder/provider supports it.

## 14. Passing the strategy directly to a VectorStore builder

When constructing a `VectorStore` manually, pass the strategy into the builder:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .batchingStrategy(batchingStrategy)
        // Other table, schema, and index options
        .build();
}
~~~

This makes configuration explicit at the store level. If there are multiple `VectorStore`s, create multiple strategy beans with qualifiers or distinct bean names.

Note: `BatchingStrategy` controls how `EmbeddingModel` receives `Document`s to produce vectors. Row-writing batch limits in PostgreSQL, Chroma, Qdrant, or other providers may have separate configuration.

## 15. Batch calculation example

Suppose the limits are:

- Maximum 4 `Document`s.
- Maximum 1,000 tokens.
- Maximum 20 KB payload.

The input list contains:

| Document | Estimated tokens | Payload |
|---|---:|---:|
| A | 250 | 4 KB |
| B | 300 | 5 KB |
| C | 180 | 3 KB |
| D | 400 | 7 KB |
| E | 150 | 2 KB |
| F | 200 | 4 KB |

Ordered batching:

- A + B + C = 730 tokens, 12 KB, 3 `Document`s.
- Adding D would reach 1,130 tokens and 19 KB, exceeding the token limit; close batch 1.
- D + E + F = 750 tokens, 13 KB, 3 `Document`s.

Result:

~~~text
Input:  A, B, C, D, E, F

Batch 1: A, B, C
Batch 2: D, E, F

Flatten(Batch 1..n) == Input
~~~

This example shows batches do not need equal `Document` counts. Batch size adapts to content length. If you limit item count alone, a batch of 32 short documents might be safe while 32 very long documents could exceed token/payload limits.

## 16. Handling Documents that exceed thresholds

If a single `Document` exceeds `maxTokens` or `maxPayloadBytes`, the batching strategy cannot safely split it into sub-`Document`s because its responsibility is batching, not content transformation.

Three approaches exist:

1. **Chunk upstream:** use `TokenTextSplitter` or a custom `DocumentTransformer` to split large `Document`s into smaller pieces.
2. **Quarantine/DLQ:** route unprocessable records to an error queue for inspection.
3. **Overflow pipeline:** process special data types using a model/provider or endpoint with different limits.

Never silently drop a `Document` or truncate text inside `BatchingStrategy`. Truncating content loses evidence at the end of a document and makes embedding behavior hard to explain.

If relying on provider auto-truncation, understand what gets cut and measure its impact on retrieval. Auto-truncation is a model/provider behavior, not a general replacement for chunking.

## 17. Batching and retries

`BatchingStrategy` is not responsible for retries. Retries must sit at the provider call layer or job orchestration layer.

An operational flow might look like:

~~~text
Document batch
     |
     v
Embedding request
     |
     +--> Success
     |      |
     |      v
     |   Map vectors to Documents
     |      |
     |      v
     |   VectorStore write
     |
     +--> Rate limit / transient error
            |
            v
       Backoff + retry
            |
            +--> Success
            |
            +--> Retry exhausted
                   |
                   v
                 DLQ
~~~

Principles:

- Retry only transient errors such as timeouts, 429, or 5xx according to provider policy.
- Use exponential backoff and jitter.
- Honor `Retry-After` if the provider sends the header.
- Never infinitely retry inputs exceeding token limits or invalid payload schemas.
- Record batch ID, source IDs, and retry counts.
- Ensure `VectorStore` writes use an idempotent strategy.
- When retrying a batch, preserve `Document` order and vector mapping.

If the provider returns vectors with an `index`, verify response counts and index mappings before writing. Never pair by position if a response is missing items or ordering is not guaranteed by the provider API.

## 18. Batching does not mean concurrency

A strategy that splits 1,000 `Document`s into 20 batches does not mean you should send 20 concurrent requests.

| Concept | Controls |
|---|---|
| BatchingStrategy | Document count and size per request |
| Concurrency limit | Number of requests running simultaneously |
| Rate limiter | Number of requests/tokens per time window |
| Retry policy | How failed requests are handled |
| VectorStore write batch | Number of rows written per operation/transaction |
| Queue capacity | Number of jobs waiting to be processed |

If each batch has 6,000 tokens and 20 batches run in parallel, the application could create 120,000 in-flight tokens simultaneously. This can blow past quotas or exhaust connection pools.

Concurrency must be tuned according to provider quotas, latency, worker count, database capacity, and memory. `BatchingStrategy` is only one part of load control.

## 19. Observing transformers and batching

Each stage should be measured separately:

### Transformer metrics

- Input `Document` count.
- Output `Document` count.
- Rejected/quarantined record count.
- Child chunks created.
- Transform duration.
- Number of redacted items.
- Empty content rate.
- `Document` count by `sourceType`.

### Batching metrics

- Batches created.
- `Document`s per batch.
- Token count per batch.
- Payload bytes per batch.
- Batches rejected due to an oversized single `Document`.
- Successful/failed embedding requests.
- Embedding duration.
- Retry count and retry delay.

Do not place raw Document IDs, customer IDs, or query text into metric labels. Use low-cardinality labels such as `provider`, `sourceType`, `operation`, and `outcome`. Detailed IDs belong in controlled structured logs or traces.

## 20. Testing DocumentTransformer

Transformers should be tested independently of models and vector databases. Required test cases include:

- Normal text is normalized properly.
- Vietnamese Unicode preserves diacritics.
- Newlines and whitespace are normalized per policy.
- Allowlisted metadata is included in embedding text properly.
- PII is redacted before producing output.
- Original IDs are preserved when modifying only content.
- Original metadata is not lost.
- `transformerVersion` is added accurately.
- Empty or media `Document`s are handled per policy.
- An invalid record is not silently skipped.

Simple test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class SupportTicketTransformerTest {

    @Test
    void keepsIdAndMetadataWhileNormalizingText() {
        Document input = new Document(
            "ticket-42",
            "  Unstable   search\r\nerror. ",
            Map.of(
                "product", "vector-search",
                "category", "retrieval"
            )
        );

        SupportTicketTransformer transformer =
            new SupportTicketTransformer(text -> text);

        Document output = transformer.apply(List.of(input)).get(0);

        assertThat(output.getId()).isEqualTo("ticket-42");
        assertThat(output.getMetadata())
            .containsEntry("product", "vector-search")
            .containsEntry("category", "retrieval")
            .containsEntry("transformerVersion", "support-ticket-v2");

        assertThat(output.getText())
            .contains("Product: vector-search")
            .contains("Unstable search error.");
    }
}
~~~

## 21. Testing BatchingStrategy

`BatchingStrategy` should be tested using invariants:

1. Flattening all batches must equal the input list in exact order.
2. No batch is empty.
3. No batch exceeds `maxDocuments`.
4. Total tokens per batch do not exceed `maxTokens`.
5. Total bytes per batch do not exceed `maxPayloadBytes`.
6. Any single `Document` exceeding limits is rejected.
7. An empty list returns an empty batch list.
8. No `Document` is duplicated or lost.
9. Ordering does not change when two `Document`s have identical token counts.
10. A partially filled final batch is still returned.

Example checking order preservation:

~~~java
List<Document> input = List.of(
    document("A", "text A"),
    document("B", "text B"),
    document("C", "text C"),
    document("D", "text D")
);

List<List<Document>> batches = strategy.batch(input);

List<Document> flattened = batches.stream()
    .flatMap(List::stream)
    .toList();

assertThat(flattened)
    .extracting(Document::getId)
    .containsExactly("A", "B", "C", "D");
~~~

Beyond unit tests, run integration tests with a mock embedding provider or test server to verify the strategy is actually used along the `VectorStore.add()` path. Check request counts, payload sizes, and embedding output ordering.

## 22. Transformer changes may require re-indexing

If a transformer changes the embedding text, old vectors may no longer represent the same content.

Example:

- Version 1 embeds `description`.
- Version 2 adds `product`/`category`/`title` to embedding text.
- Same source, yet the embedding vector has changed.

A versioning strategy is needed:

- Record `transformerVersion` in metadata or ingestion manifests.
- Generate versioned IDs if keeping old data during transition.
- Re-transform and re-embed from original sources.
- Compare retrieval quality before and after.
- Switch the read path to the new version after backfill succeeds.
- Retire old data per retention policy.

Do not simply change code and expect `VectorStore` to automatically update all existing vectors. Transformers run on the ingestion path; they do not automatically rerun over already stored data.

Changing `BatchingStrategy` usually does not alter embedding text, so changing how batches are split does not require re-embedding. Still, verify the new strategy neither drops nor reorders `Document`s.

## 23. Common mistakes

### 23.1. Transformer creates new Documents without stable IDs

Spring AI may generate new IDs via a generator. If each ingestion run creates different IDs, duplicate data can accumulate. Keep stable IDs or derive child IDs from source/version/index.

### 23.2. Transformer changes text but loses metadata

Use `Document.mutate()` to create a builder from the existing `Document`, or copy metadata intentionally. Check ID, score, and content formatter too if the pipeline needs them preserved.

### 23.3. Putting all metadata into embedding text

IDs, trace IDs, and technical metadata can add noise to semantic similarity. Only include semantically meaningful fields in text.

### 23.4. Using a token estimator that does not match the model

Mismatched encodings or metadata formatting can cause requests to exceed limits. Use a tokenizer close to the provider's and keep a reserve percentage.

### 23.5. Custom batching reorders inputs

Sorting `Document`s by size to optimize batches can break the mapping between vectors and `Document`s. Preserve input order, or perform verified ID/index remapping inside a dedicated adapter.

### 23.6. One oversized Document breaks the entire job

Handle oversized `Document`s in validation/chunking or quarantine steps. Do not ignore exceptions or silently truncate content without tracking.

### 23.7. One BatchingStrategy bean affects every VectorStore

A custom bean in the Spring context can override the default strategy of auto-configured stores. Pass dedicated strategies via builders if providers have different limits.

### 23.8. Thinking batching solves rate limits

Small batches do not guarantee a low request rate if the application fires many batches concurrently. Separate rate limiters and concurrency controls are still needed.

### 23.9. Confusing embedding batches with database write batches

Embedding APIs and databases have different limits. Optimizing one batch type does not automatically optimize the other.

### 23.10. Using auto-truncation instead of chunking

Auto-truncation can drop the end of a document. For documents requiring complete coverage, chunk upstream and validate token counts before embedding.

## 24. Step-by-step implementation workflow

1. Gather embedding provider limits: tokens, item count, payload bytes, and rate limits.
2. Identify the source data structure and fields needed for semantic search.
3. Design embedding text, metadata, and source references.
4. Write a focused `DocumentTransformer`, defining explicit behavior for text, media, and malformed data.
5. Test the transformer with representative data, including Vietnamese and special characters.
6. Measure token and payload distributions across a pilot corpus.
7. Try the default `TokenCountBatchingStrategy` or reconfigure it if sufficient.
8. Write a custom `BatchingStrategy` only when extra constraints such as max items or max bytes are required.
9. Test flattened ordering and all batch limits.
10. Register the strategy at the right scope: global bean or store-specific builder.
11. Run a pilot ingestion and measure request count, latency, errors, retries, and write throughput.
12. Verify input/output `Document` counts, successful embeddings, and written row counts.
13. Evaluate retrieval quality before scaling load.
14. Version the transformer and prepare re-indexing if embedding text changes.

## 25. Production checklist

- [ ] Specialized data and transformer goals are clearly defined.
- [ ] Embedding text contains only semantically valuable fields.
- [ ] Identifying and trace metadata are not unnecessarily put into embedding text.
- [ ] A redaction policy runs before calling the embedding provider.
- [ ] The transformer preserves IDs and metadata or generates stable child IDs.
- [ ] `transformerVersion` is recorded to trace how embedding text was generated.
- [ ] Media and text `Document`s follow separate policies.
- [ ] Empty or malformed records have a reject or quarantine workflow.
- [ ] Unicode, newlines, units, and locales have been tested.
- [ ] An appropriate token estimator for the embedding model is selected.
- [ ] A reserve percentage accounts for estimation error.
- [ ] `BatchingStrategy` preserves input order.
- [ ] Flattening batches produces the exact input list.
- [ ] Every batch obeys token, item, and byte limits.
- [ ] Oversized single `Document`s are handled upstream or quarantined.
- [ ] No silent truncation or silent dropping of `Document`s occurs.
- [ ] Identified which `VectorStore`s are affected by custom beans.
- [ ] Batching is separated from rate limits, concurrency, and database write batches.
- [ ] Retries apply only to transient errors with backoff/jitter.
- [ ] Metrics cover transformer throughput, batch size, payload, latency, and errors.
- [ ] Integration tests verify that the batching strategy is actually used.
- [ ] Re-index plan exists whenever transformer changes modify embedding text.
- [ ] Retrieval quality and cost were benchmarked before scaling to the full corpus.

## 26. Key takeaways

- `DocumentTransformer` implements `Function<List<Document>, List<Document>>` and processes `Document` lists in ETL.
- `BatchingStrategy` implements `List<List<Document>> batch(List<Document>)` to split embedding inputs into smaller requests.
- Transformers can alter content, metadata, and `Document` counts; batching only groups `Document`s.
- Use `Document.mutate()` when updating text while preserving IDs, metadata, and related attributes.
- Put only semantically valuable fields into embedding text; keep IDs, trace fields, and sensitive data in metadata or appropriate governance stores.
- `BatchingStrategy` must preserve `Document` order because vector outputs are mapped by input order.
- `TokenCountBatchingStrategy` is the default choice; custom strategies fit cases needing extra constraints like max items or payload bytes.
- Oversized `Document`s must be chunked or quarantined; never silently drop or truncate them.
- Batching does not replace retries, rate limiters, concurrency limits, or database write batching.
- A custom `BatchingStrategy` bean can override defaults for multiple auto-configured `VectorStore`s; use dedicated builders when per-store configuration is needed.
- Transformer changes that modify embedding text may require re-embedding and re-indexing.
- Test transformers, batch limits, ordering, and retrieval quality before large-scale ingestion.

## References

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference – Batching and Schema Initialization](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html)
- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI API – Document](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.html)
- [Spring AI API – Document.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.Builder.html)
- [Spring AI API – BatchingStrategy](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html)
- [Spring AI API – TokenCountBatchingStrategy](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html)
- [Spring AI API – TokenCountEstimator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html)
- [Spring AI 2.1.0 GA Release](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)

Spring AI 2.1.0 is built on Spring Boot 4.2. APIs and auto-configuration mechanisms may change across major/minor releases; use a synchronized BOM, verify actual limits of your embedding provider, and validate builder/bean strategies on your project's exact version.
