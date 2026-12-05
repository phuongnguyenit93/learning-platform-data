# Formatting Content for Embeddings Using ContentFormatter and MetadataMode

A `Document` in Spring AI can contain main text content along with metadata such as title, document source, content type, department, or version. When generating embeddings, the application must decide which text string is sent to the model. Using only the raw text may lose useful context; including all metadata may inject technical IDs, sensitive data, or values that do not improve search.

Spring AI provides `ContentFormatter` to convert a `Document`'s content and metadata into a text representation suitable for AI. `MetadataMode` selects which group of metadata is allowed into that representation. Together, these two components help applications control how documents are formatted for embeddings and how documents are presented when passed into inference context.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, you need to understand `ContentFormatter`, `DefaultContentFormatter`, and `MetadataMode` to create context-rich embeddings, keep metadata available for filtering in `VectorStore`, and ensure ingestion and querying apply consistent formatting.

## 1. From Document to the Embedded Text String

`Document` is the object that carries data through Spring AI's document processing pipeline. For text documents, it usually has three main parts:

- **ID:** identifier of the document or segment, used for updating, deleting, and traceability.
- **Text:** main content to process, typically the text of a chunk.
- **Metadata:** key/value pairs describing the document, such as `title`, `source`, `category`, `page`, `tenant_id`, or `chunk_id`.

For example, a paragraph in a leave policy might be represented as follows:

```java
Document document = Document.builder()
    .id("leave-policy-0007")
    .text("Employees submit leave requests to their direct manager.")
    .metadata("title", "Leave Policy")
    .metadata("source", "hr/leave-policy.pdf")
    .metadata("department", "hr")
    .metadata("page", 7)
    .metadata("chunk_id", "leave-policy-0007")
    .build();
```

The text answers the question “what does this document segment say?” Metadata adds information for locating, filtering, authorizing, or presenting results. Not every metadata field belongs in the embedded string.

For compatibility across multiple vector databases, `Document` metadata should use simple values such as strings, integers, floating-point numbers, or booleans. For nested structures or complex data, intentionally convert them to backend-supported types before storing.

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    A[Document: text + metadata] --> B[ContentFormatter]
    C[MetadataMode] --> B
    B --> D[Formatted text string]
    D --> E[EmbeddingModel]
    E --> F[Embedding vector]
    A --> G[VectorStore stores ID and metadata]
    F --> G
```

`ContentFormatter` produces the input string for the model. `VectorStore` still stores metadata as separate fields for filtering or returning with results; including a metadata field in the embedding does not mean that metadata is turned into a separate vector.

## 2. ContentFormatter and DefaultContentFormatter

`ContentFormatter` is an interface in the `org.springframework.ai.document` package. It defines the method:

```java
String format(Document document, MetadataMode mode);
```

This method takes a `Document` and a metadata mode, then returns the formatted text string. Spring AI provides `DefaultContentFormatter` as the default implementation. This class lets you configure how metadata is rendered, the separators between metadata entries and main content, and which metadata keys to exclude for each purpose.

Common configuration options:

- `withMetadataTemplate(...)`: formats each metadata pair consisting of key and value.
- `withMetadataSeparator(...)`: sets the separator string between metadata pairs.
- `withTextTemplate(...)`: formats the combination of the metadata string and the document's text.
- `withExcludedEmbedMetadataKeys(...)`: excludes keys that should not appear in embedding content.
- `withExcludedInferenceMetadataKeys(...)`: excludes keys that should not appear in content sent to the model during inference.

Example configuring a formatter:

```java
import org.springframework.ai.document.DefaultContentFormatter;

DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withMetadataTemplate("%s: %s")
    .withMetadataSeparator("\n")
    .withTextTemplate("%s\n\n%s")
    .withExcludedEmbedMetadataKeys(
        "chunk_id", "tenant_id", "internal_id"
    )
    .withExcludedInferenceMetadataKeys(
        "internal_id", "embedding_profile"
    )
    .build();
```

In the templates above, `%s` is a placeholder in `String.format` argument order: the metadata template receives the key followed by the value; the text template receives the joined metadata string followed by the text body. With this configuration, each metadata entry renders as a `key: value` line, lines are separated by newlines, and the main content follows a blank line.

If no customization is needed, you can use `DefaultContentFormatter.defaultConfig()`. When changing templates, inspect the actual output string to verify that both metadata and main content are preserved in the intended order.

## 3. MetadataMode Controls Which Metadata Is Included

`MetadataMode` is an enum in the `org.springframework.ai.document` package. It specifies how the formatter filters metadata before generating the output string. The values are:

| Mode | How Metadata Is Handled | Use Case |
|---|---|---|
| `EMBED` | Includes metadata in the embedding representation, excluding keys in the embedding exclusion list | Creating context-aware vectors using title, topic, or document type |
| `INFERENCE` | Includes metadata in the inference representation, excluding keys in the inference exclusion list | Presenting source, title, or relevant info in the context sent to the LLM |
| `ALL` | Includes all metadata per the formatter | Inspecting or producing an internal representation when every field is genuinely needed |
| `NONE` | Excludes metadata from the string; keeps only main content per the text template | When embeddings should be based solely on text content |

For example, if metadata contains `title`, `department`, `chunk_id`, and `tenant_id`, the formatter can allow `title` and `department` into the embedding while excluding `chunk_id` and `tenant_id`. Fields excluded from the embedding string still remain in `Document` metadata for `VectorStore` filtering or traceability.

`MetadataMode` is a choice about how content sent to the model is constructed. It is not an authorization mechanism and does not replace query-time tenant filtering. If a user may only view documents from their own department, the application must still authenticate and apply reliable metadata filters when searching.

## 4. Previewing Formatted Content

`Document` provides `getFormattedContent(...)` methods to retrieve the formatted string. You can apply a custom formatter directly or attach the formatter to the document.

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;

document.setContentFormatter(formatter);

String embeddingText = document.getFormattedContent(MetadataMode.EMBED);
String inferenceText = document.getFormattedContent(MetadataMode.INFERENCE);

System.out.println("Embedding input:\n" + embeddingText);
System.out.println("Inference context:\n" + inferenceText);
```

If you want to test a formatter without replacing the formatter attached to the document, pass the formatter to the helper overload:

```java
String preview = document.getFormattedContent(
    formatter,
    MetadataMode.EMBED
);
```

Note: `document.getFormattedContent()` with no mode argument uses `MetadataMode.ALL`, which includes all metadata in the output. When content is sent to an external embedding provider or LLM, specify the mode explicitly to avoid accidentally sending internal fields in the request.

Suppose the formatter keeps `title` and `department`, while excluding `chunk_id` and `tenant_id` for embeddings. The output string might look like:

```text
title: Leave Policy
source: hr/leave-policy.pdf
department: hr
page: 7

Employees submit leave requests to their direct manager.
```

The output example above illustrates the structure; metadata order depends on the order in which entries are processed by the formatter and the configured template. Preview actual output in your development environment, especially when metadata comes from multiple sources or contains user-supplied values.

## 5. Integrating ContentFormatter into the VectorStore Embedding Flow

When `VectorStore.add(documents)` is called, the vector store asks `EmbeddingModel` to generate vectors for the `Document` objects and stores the vectors alongside the documents and metadata. For embedding models that support `MetadataMode`, the model can format document content before sending it to the provider.

Example with OpenAI integration in Spring Boot:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        metadata-mode: EMBED
```

`metadata-mode: EMBED` instructs the integration to use the embedding metadata mode. The application can attach a custom formatter to each `Document`, preview the content, and add the document to the vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DefaultContentFormatter;
import org.springframework.ai.vectorstore.VectorStore;

DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withMetadataTemplate("%s: %s")
    .withMetadataSeparator("\n")
    .withTextTemplate("%s\n\n%s")
    .withExcludedEmbedMetadataKeys("chunk_id", "tenant_id")
    .build();

Document document = Document.builder()
    .id("leave-policy-0007")
    .text("Employees submit leave requests to their direct manager.")
    .metadata("title", "Leave Policy")
    .metadata("department", "hr")
    .metadata("chunk_id", "leave-policy-0007")
    .metadata("tenant_id", "internal")
    .build();

document.setContentFormatter(formatter);
String preview = document.getFormattedContent(
    org.springframework.ai.document.MetadataMode.EMBED
);

// vectorStore is a bean configured with the corresponding EmbeddingModel.
vectorStore.add(List.of(document));
```

In this flow, `preview` lets you inspect the expected string. `vectorStore.add(...)` still receives the original `Document` with its metadata; an embedding model that supports metadata mode retrieves content via `getEmbeddingContent(Document)` and the formatter attached to the document. Thus, `chunk_id` and `tenant_id` are still stored as metadata even though they do not appear in the string sent to the embedding provider.

Property names, auto-configuration mechanisms, and `MetadataMode` support depend on the Spring AI version and provider. Check the exact integration your application uses, as not every `EmbeddingModel` supports metadata formatting identically.

## 6. Metadata for Embedding vs. Metadata for Inference

Metadata that helps embeddings is not necessarily helpful when placing retrieved content into a prompt. For example:

- `title`, `section`, `product_category` can help vectors represent topics and context better.
- `source_uri`, `page_number` can help display sources or generate citations after retrieval.
- `chunk_id`, `internal_id`, `tenant_id` are usually needed for management, querying, or authorization; they do not necessarily help the model understand content meaning.
- `embedding_profile`, `vector_dimensions`, `ingested_at` usually serve operations and auditing; they rarely need to go into embeddings or prompts.

Therefore, `withExcludedEmbedMetadataKeys(...)` and `withExcludedInferenceMetadataKeys(...)` let you define two independent policies. A field may be kept in the embedding string while excluded from the prompt, or vice versa, depending on application goals.

Example configuring both exclusion lists:

```java
DefaultContentFormatter formatter = DefaultContentFormatter.builder()
    .withExcludedEmbedMetadataKeys(
        "chunk_id", "tenant_id", "source_uri", "ingested_at"
    )
    .withExcludedInferenceMetadataKeys(
        "chunk_id", "tenant_id", "embedding_profile", "vector_dimensions"
    )
    .build();
```

The lists above are illustrative. If the application needs to display document sources, you can keep `source_uri` in the inference content or return it as separate metadata so the presentation layer can build links. Never dump every field into the prompt simply because it exists in metadata.

## 7. MetadataMode Does Not Replace Metadata Filters

Two distinct operations are often confused:

1. **Content formatting:** `ContentFormatter` and `MetadataMode` determine which metadata is rendered into text sent to the embedding model or LLM.
2. **Result filtering:** `VectorStore` metadata filters restrict which documents can be searched based on stored metadata fields.

For example, `tenant_id` may be excluded from embedding content to keep vectors from being skewed by tenant identifiers. However, the `tenant_id` field still needs to be stored and used in query filter conditions to isolate data across tenants. Never omit query filters on the assumption that the metadata was already excluded from embeddings.

Similarly, `source_uri` may not need to participate in vectors while still being required for displaying sources. Decide independently which fields enter embeddings, which enter inference, and which are retained as metadata for filtering or display.

## 8. Selecting Metadata That Helps Embedding Quality

Adding metadata can improve content disambiguation, but it also increases input token counts and can inject noise into vectors. Before adding a field to embeddings, ask yourself:

- Does this value help clarify the topic or context of the passage?
- Is it stable across data re-ingestion runs?
- Does it duplicate text already present in the body?
- Could the value be very long, change frequently, or contain random IDs?
- Does it contain secrets, personal data, or information that must not be sent to external providers?
- Does including this field in embeddings improve retrieval accuracy on your evaluation set?

Metadata such as titles, section names, or product categories often adds useful context. Fields like random IDs, timestamps, technical paths, or tenant keys are usually better suited for filtering and provenance. Never assume a field is helpful just because it has a descriptive name.

For metadata provided by users or external sources, validate data types, lengths, and content. `ContentFormatter` only formats data; it does not verify origin, sanitize malicious input, or defend against prompt injection. If metadata enters LLM context, treat it as untrusted data and handle it according to application policy.

## 9. Impact on Tokens and Cost

Embedding providers enforce limits or charge based on input volume, typically measured in tokens. Adding metadata to embedding text increases the total input per chunk. This can:

- Increase embedding generation costs during initial ingestion and document updates.
- Cause batches to exceed token or request size limits.
- Shrink the proportion of main content inside a fixed token window.
- Produce vectors that emphasize repeated metadata rather than meaningful content.

Measure token counts before and after formatting, check provider batch limits, and evaluate retrieval quality. If many chunks from the same document repeat lengthy metadata such as a full source description, consider including only short, high-signal fields in embeddings.

## 10. Compatibility Notes Across Spring AI Versions

The `ContentFormatter`, `DefaultContentFormatter`, and `MetadataMode` APIs exist across Spring AI 1.x and 2.x branches, but batched embedding path behavior and provider integrations can vary between versions.

The `VectorStore.add(List<Document>)` path typically invokes batched embedding methods. In an early Spring AI 2.0 milestone, an issue caused the batch path to read `Document.getText()` directly and ignore `MetadataMode`, whereas the single-`Document` embedding path formatted metadata. Current Spring AI API docs describe `EmbeddingModel.getEmbeddingContent(Document)` as the content extraction point and confirm that the batch path used by vector stores calls this method. When using older releases or a custom embedding provider, verify whether the implementation actually calls `getEmbeddingContent(Document)`.

You can test with a sample document having easily recognizable text and metadata such as `title=TEST_TITLE`. Inspect the actual input string sent to the embedding provider when calling `embed(document)` directly versus calling `vectorStore.add(...)`. Both paths should follow the same formatting policy if the application expects consistent results.

Additionally, if you implement a custom `EmbeddingModel`, implement `getEmbeddingContent(Document)` according to the model's metadata policy and ensure the batched embedding method uses that result. Do not test only the single-document call path.

## 11. Formatter Verification Workflow

Before rolling a formatter out to your pipeline, you can perform these steps:

1. Create a sample `Document` with text, useful metadata, and several fields to exclude.
2. Call `getFormattedContent(MetadataMode.EMBED)` to inspect the string intended for embedding.
3. Call `getFormattedContent(MetadataMode.INFERENCE)` to inspect the string intended for prompts.
4. Confirm that fields excluded from the string are still present in `Document.getMetadata()` when the application needs to store or filter on them.
5. Run `VectorStore.add(...)` and verify that the embedding provider receives the expected formatted string.
6. Run queries with metadata filters to confirm that excluding fields from embeddings does not break filtering.
7. Measure tokens, latency, and retrieval quality before and after changing templates or exclusion lists.

Common mistakes include misconfiguring `MetadataMode`, using the wrong exclusion key list, templates dropping the text body, adding overly long metadata, or assuming metadata excluded from embeddings is also removed from the vector store. Inspect both the string passed to the model and the stored metadata to pinpoint which step has the issue.

## 12. Conclusion

`ContentFormatter` converts a `Document` into a text string suitable for AI; `DefaultContentFormatter` provides templates, separators, and metadata exclusion lists; `MetadataMode` chooses which metadata enters embedding or inference content. When integrating with Spring AI `EmbeddingModel` and `VectorStore`, verify the batched call path to ensure the formatter is applied consistently. Choose metadata for semantic value, keep filtering and provenance fields separate, and monitor tokens, sensitive data, and retrieval quality.

## Official References

- [Spring AI Document API — ContentFormatter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/ContentFormatter.html)
- [Spring AI Document API — DefaultContentFormatter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DefaultContentFormatter.html)
- [Spring AI Document API — MetadataMode](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/MetadataMode.html)
- [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI issue #5442 — MetadataMode in batched embedding path](https://github.com/spring-projects/spring-ai/issues/5442)
