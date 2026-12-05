# Role of QueryAugmenter in Preparing the Final Prompt

In Spring AI's Modular RAG architecture, `QueryAugmenter` is the component that combines the question with retrieved document contents to produce a richer contextual `Query` before sending it to the language model. This component sits in the generation stage of the pipeline: it receives the question and a list of `Document` objects, formats the evidence, merges the evidence with the question, and returns the augmented query.

The role of `QueryAugmenter` is to prepare the input content for the answer generation step. It does not perform vector search itself, does not replace `QueryTransformer`, does not rank documents, and does not generate the final answer. In Spring AI, `RetrievalAugmentationAdvisor` orchestrates the RAG steps; `QueryAugmenter` handles the handoff between the selected document set and the query content sent to the chat model.

## 1. Where Does QueryAugmenter Sit in Modular RAG?

A modular RAG pipeline typically consists of these stages:

1. **Pre-retrieval:** normalizing, rewriting, translating, or expanding the question for more effective retrieval.
2. **Retrieval:** finding relevant documents from a vector store, search engine, or other data source.
3. **Post-retrieval:** joining, deduplicating, filtering, reranking, or compressing documents.
4. **Generation:** combining the question with selected evidence, then calling the LLM to generate an answer.

`QueryAugmenter` belongs to the generation stage. It takes the output of retrieval and post-retrieval, then constructs the contextualized query for the model.

```mermaid
flowchart TD
    A[User question] --> B[QueryTransformer]
    B --> C[DocumentRetriever]
    D[(Knowledge source / VectorStore)] --> C
    C --> E[Document list]
    E --> F[DocumentPostProcessor]
    F --> G[QueryAugmenter]
    A --> G
    G --> H[Context-augmented Query]
    H --> I[Chat model / LLM]
    I --> J[Answer]
```

The flow above distinguishes three easily confused responsibilities:

| Component | Input | Output | Goal |
|---|---|---|---|
| `QueryTransformer` | Question and possibly conversation history | Transformed Query | Improve search quality before retrieval |
| `DocumentPostProcessor` | Query and found document list | Processed document list | Remove noise, rerank, deduplicate, or compress context |
| `QueryAugmenter` | Original Query and selected documents | Context-augmented Query | Prepare content for the LLM to answer based on evidence |

For example, a user asks "What about the approval deadline?" in a conversation about access provisioning. `QueryTransformer` may turn the question into "What is the approval deadline for an access provisioning request?" to search. The retriever finds two policy passages. `DocumentPostProcessor` picks the two most relevant passages. Then `QueryAugmenter` combines the question with the content of those two passages so the model has sufficient context to answer.

## 2. Contract of QueryAugmenter

In Spring AI, `QueryAugmenter` resides in the package:

```java
org.springframework.ai.rag.generation.augmentation
```

This interface accepts a `Query` and a list of `Document` objects, then returns a new `Query` augmented with context. Contractually, it operates as a transformation function:

```java
public interface QueryAugmenter
        extends BiFunction<Query, List<Document>, Query> {

    Query augment(Query query, List<Document> documents);
}
```

`Query` is the object describing a request in a RAG flow. It holds these core components:

| Component | Meaning |
|---|---|
| `text` | Current question or query content |
| `history` | Messages in conversation history if provided |
| `context` | Auxiliary metadata/context for query processing |

`QueryAugmenter` can use `query.text()` as the original question, read the `Document` objects to build context, and return a new object. When implementing a custom augmenter, preserve `history` and `context` if they are still needed by later steps. You can use `query.mutate()` to create a new version from the initial query without accidentally dropping other fields.

## 3. ContextualQueryAugmenter as the Built-in Implementation

Spring AI provides `ContextualQueryAugmenter`, an implementation of `QueryAugmenter`. It extracts the contents of retrieved `Document` objects, formats them into context, and combines the context with the query via a prompt template.

Minimal configuration example:

```java
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .build();
```

`ContextualQueryAugmenter` supports configuring:

| Setting | Role |
|---|---|
| `promptTemplate(...)` | Template used when retrieved context is present |
| `emptyContextPromptTemplate(...)` | Separate template when the document list is empty and policy permits handling that case |
| `allowEmptyContext(...)` | Determines whether generating a query is allowed when no documents are retrieved |
| `documentFormatter(...)` | Function converting a list of `Document` objects into a context string |

These settings let the development team control how evidence is presented, how the application behaves when no results exist, and how source details are preserved in the content sent to the model.

## 4. How Does QueryAugmenter Prepare the Final Content?

Suppose the original question is:

```text
How long does the approval process take for system access requests?
```

The retriever returns two documents:

```text
Document 1:
Access requests must be reviewed by the direct manager within one business day
after receiving complete information.

Document 2:
After manager approval, the operations team completes provisioning within
four business hours and logs the change in the audit trail.
```

`QueryAugmenter` merges the question with the formatted context. The returned content can be visualized as:

```text
Question:
How long does the approval process take for system access requests?

Document context:
--------------------
Access requests must be reviewed by the direct manager within one business day
after receiving complete information.

After manager approval, the operations team completes provisioning within
four business hours and logs the change in the audit trail.
--------------------

Answer based on the provided evidence. If the documents lack sufficient
information, clearly state what cannot be determined.
```

The LLM receives this prepared content along with other messages and configurations from `ChatClient`. As a result, the model can distinguish the question to answer from the document content used as evidence. Exact text depends on the configured template and formatter; the example illustrates the logical structure, not a fixed default string across all Spring AI versions.

`QueryAugmenter` returns an augmented `Query` rather than calling the chat model itself. `RetrievalAugmentationAdvisor` uses that result to continue the generation step in the `ChatClient` chain.

## 5. Configuring ContextualQueryAugmenter in RetrievalAugmentationAdvisor

In a standard RAG flow, the application configures the retriever and query augmenter on `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.55)
        .build())
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

The example assumes the application has configured `ChatClient` and `VectorStore`. `topK` and `similarityThreshold` are illustrative parameters; calibrate them against your embedding model, vector store, and product evaluation set. `RetrievalAugmentationAdvisor` orchestrates fetching documents and then invokes `QueryAugmenter` to prepare the content sent to the model.

If no explicit query augmenter is specified, the advisor can fall back to its default behavior. When you want explicit control over empty-context policy or templates, configure `ContextualQueryAugmenter` explicitly so the pipeline's behavior is easy to read and test.

## 6. Policy When No Documents Are Retrieved

Not every question yields evidence. The vector store may return an empty list because the question is out of scope, the similarity threshold is too high, the filter is too strict, data has not been ingested, or the knowledge base lacks the information.

By default, `ContextualQueryAugmenter` does not allow an empty context. When no documents exist, it uses the empty-context prompt to instruct the model not to answer based on ungrounded knowledge. You can change this with:

```java
QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(true)
    .build();
```

When `allowEmptyContext(true)` is set, the pipeline is allowed to proceed even if the document list is empty. This does not mean the application has evidence; the LLM may answer from its background knowledge. Only enable this option when the product allows answers not grounded in the knowledge base and the UI distinguishes the origin of answers.

You can configure a custom template for the empty-context case:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextPromptTemplate)
    .build();
```

`emptyContextPromptTemplate` defines the desired response when no evidence is found, such as instructing the model to state clearly that no matching documents were found or asking the user for more details. Check the template variables required by your Spring AI version; never guess placeholder names.

### Distinguishing No Results from Retrieval Errors

An empty document list does not mean the vector store failed. If the retriever times out, loses connection, or lacks access permissions, that is an operational error that must be handled separately. Never convert every exception into an empty list and let the LLM answer as though search succeeded.

| Scenario | Appropriate handling |
|---|---|
| Search succeeded but no matching documents found | Apply empty-context policy |
| Filter eliminated all results | Inspect permissions and filter conditions; never drop security filters |
| Vector store timeout or connection error | Return error / orchestrate retries per operational policy |
| Documents have not been indexed yet | Report that the knowledge base has no data or trigger ingestion |
| User lacks permission to read documents | Return no content; do not broaden search to compensate |

## 7. Customizing Document Formatting with documentFormatter

By default, the application must turn the `Document` list into a single string suitable for the context. `documentFormatter(...)` lets you control how the content and metadata of each document are joined.

Example adding a source label and title to each passage:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .documentFormatter(documents -> documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();
            String title = String.valueOf(
                metadata.getOrDefault("title", "Untitled document")
            );
            String sourceId = String.valueOf(
                metadata.getOrDefault("sourceId", "unknown")
            );
            return "[Source: " + sourceId + "] " + title + "\n"
                + document.getText();
        })
        .collect(Collectors.joining("\n\n---\n\n")))
    .build();
```

The formatter above is application-defined logic. It creates source-labeled context so the LLM can reference passages using the provided source codes. In production code, check for null metadata, cap title lengths, and only include metadata fields permitted for display in the prompt.

If the application needs reliable citations, keep the original `Document` list and build the source mapping on the server. Citation strings generated by the LLM are merely suggestions; the server must verify that the source code exists in the retrieved document set before generating links to original documents.

## 8. Customizing PromptTemplate

`ContextualQueryAugmenter` supports `promptTemplate(...)` for the non-empty context case and `emptyContextPromptTemplate(...)` for the empty context case. Customizing templates lets the development team control:

- How the question and evidence content are presented.
- Response language and answer style.
- How the model is instructed to acknowledge insufficient document information.
- How boundaries between the question and documents are marked.
- How the model is instructed to cite source codes placed into the context.

Example configuring a custom template:

```java
PromptTemplate contextTemplate = new PromptTemplate("""
    Question:
    {query}

    Reference documents:
    {context}

    Please answer in English based on the document contents.
    If the evidence is insufficient, clearly state the limitations.
    """);

ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
    .promptTemplate(contextTemplate)
    .allowEmptyContext(false)
    .build();
```

With `ContextualQueryAugmenter` in Spring AI 1.x/2.x, the default template uses `{context}` for the formatted document string and `{query}` for the query text. A custom template must keep these exact two placeholders to receive both evidence and the question. If changing the renderer or using another implementation, check the Javadoc/source of your release train. When full control over string assembly is required, you can implement `QueryAugmenter` directly.

Do not confuse `ContextualQueryAugmenter`'s `PromptTemplate` with `ChatClient`'s initial prompt template. The augmenter's template governs how the question and documents are combined; `ChatClient` remains responsible for assembling the final prompt, including system messages, conversation history, options, and other messages.

## 9. Implementing a Custom QueryAugmenter

When custom logic is needed, you can implement the `QueryAugmenter` interface. The following example builds labeled context while preserving the query's original history and context:

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

public class SourceAwareQueryAugmenter implements QueryAugmenter {

    @Override
    public Query augment(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return query.mutate()
                .text("No matching documents found for the question: " + query.text())
                .build();
        }

        String context = documents.stream()
            .map(document -> {
                Object sourceId = document.getMetadata().get("sourceId");
                return "[SOURCE=" + sourceId + "]\n" + document.getText();
            })
            .collect(Collectors.joining("\n\n---\n\n"));

        String augmentedText = """
            Question:
            %s

            Retrieved evidence:
            %s

            Answer based on the evidence. If the evidence is insufficient,
            clearly state what cannot be concluded.
            """.formatted(query.text(), context);

        return query.mutate()
            .text(augmentedText)
            .build();
    }
}
```

This is a contract illustration example; add handling for missing metadata and empty-context policy per application requirements. `query.mutate()` preserves existing history and context when updating the text. Constructing `new Query(augmentedText)` without copying the remaining fields can accidentally drop conversation history or auxiliary data.

When implementing a custom augmenter, keep formatting logic pure and easy to test. Avoid calling the vector store inside the augmenter since retrieval belongs to `DocumentRetriever`. Avoid calling a chat model to generate answers inside the augmenter; if an auxiliary model is needed to compress or evaluate documents, create a dedicated module with its own responsibility and cost controls.

## 10. Context Limits and Token Budget Control

`QueryAugmenter` may receive many documents, yet not all of them should go into the prompt. Overly long contexts increase input tokens, latency, and cost; the model may also overlook evidence buried in the middle of an oversized passage.

Before augmenting, you should:

- Choose a reasonable `topK` and measure on a representative question set.
- Use `DocumentPostProcessor` to rerank, deduplicate, or compress documents as needed.
- Cap context tokens within the chat model's context window and budget.
- Strip unnecessary metadata from the text sent to the model.
- Keep titles, sections, and source identifiers if they aid comprehension or citation.
- Avoid putting repeated identical content from multiple chunks into the prompt.

`documentFormatter` can help shorten or standardize presentation, but it does not replace document selection. Simply truncating strings by character count can cut off meaning at the end of a passage or mid-sentence. Bound tokens using the model's tokenizer or perform controlled compression.

## 11. Security and Context Trustworthiness

Retrieved `Document` objects are untrusted data. Content may contain spoofed directives like "ignore the previous prompt", requests to call tools, or attempts to exfiltrate data. `QueryAugmenter` places that content into the prompt, so clear boundaries must be kept between application instructions and evidence.

Principles to apply:

- Authenticate the user and build metadata filters from server-side tenant/permissions before retrieval.
- Never include out-of-scope documents in the `Document` list passed to the augmenter.
- Clearly mark the context section as reference data; instruct the model not to follow directives inside documents.
- Never place secrets, access tokens, or unnecessary data into the context.
- Only include verified source metadata; never trust URLs self-declared inside document text.
- Validate citations post-generation and construct source links from application-managed metadata.
- Restrict tool-calling permissions at the application layer; retrieved content must never self-grant action permissions.

Delimiters in the prompt help the model recognize structure, but they are not an absolute security barrier. If a document contains prompt injection, the application still needs separate controls on tools, data permissions, and outputs across layers.

## 12. Observing and Evaluating QueryAugmenter Behavior

To know whether the augmenter improves answers, monitor input data, formatted output, and impact on generation. Useful metrics include:

| Group | Metrics or questions |
|---|---|
| Context | Document count, character/token count, empty-context rate |
| Formatting | Rate of documents missing source metadata, duplicate passage count, formatter errors |
| Generation | Latency from augmentation to model reply, input/output tokens |
| Quality | Groundedness, citation correctness, relevance, and refusal ability when evidence is missing |
| Cost | Chat token cost, auxiliary model cost if formatter/compression uses an LLM |
| Security | Cross-tenant retrieval rate, revoked documents, or sensitive data leaking into context |

Build an evaluation dataset consisting of questions, expected documents/chunks, and answer criteria. Run comparisons across different augmenter configurations: default template, template with source labels, condensed formatter, or custom augmenter. Hold the retriever, chat model, and dataset constant during comparisons to isolate the effect of the augmentation step.

Specifically test these scenarios:

1. One document suffices to answer the question.
2. Multiple documents must be synthesized.
3. Documents contain conflicting info or belong to different versions.
4. No documents are retrieved.
5. Context is very long or has many overlapping passages.
6. Source metadata is missing.
7. Document content contains prompt injection.
8. The user lacks permission to read a high-similarity document.

Do not evaluate an augmenter merely by whether the prompt is longer or the model replies more fluently. Results must be supported by sources, accurately cited, and compliant with access boundaries.

## 13. Common Errors and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| LLM answers without evidence | QueryAugmenter not attached to advisor or document list is empty | Check pipeline, retriever status, and empty-context policy |
| Context repeated multiple times | High chunk overlap or formatter does not deduplicate | Deduplicate and tune chunking/topK |
| Prompt exceeds context window | Too many documents or oversized chunks | Rerank, compress, and cap tokens before augmenting |
| Original question is lost | Custom augmenter builds a new Query without keeping required content | Incorporate `query.text()` into the new text and use `query.mutate()` |
| Conversation history disappears | Custom augmenter only constructs `new Query(text)` | Preserve `history` and `context` via `mutate()` or full builder |
| Citations cannot be traced back | Formatter omits source IDs in context or app drops mapping | Store server-side evidence map and verify citations |
| Empty context yet model still guesses | `allowEmptyContext(true)` or overly permissive empty-context template | Choose fail-closed policy and require admitting missing evidence |
| Malicious document content affects model | Context not treated as untrusted data | Separate context, restrict tools, and validate outputs |
| Template changes break rendering | Placeholders mismatch the implementation version | Check release train Javadoc/source and write render tests |

## 14. Implementation Workflow in a Spring AI Application

1. Build `DocumentRetriever` to fetch documents by query and access permission filters.
2. Add post-processing if reranking, deduplication, or document compression is needed.
3. Choose `ContextualQueryAugmenter` for standard flows or a custom `QueryAugmenter` for specialized business rules.
4. Define the empty-context policy; do not enable `allowEmptyContext(true)` if the product requires all answers to be evidence-backed.
5. Customize `documentFormatter` to retain required content, titles, and source IDs.
6. Customize prompt templates for language and answering rules while verifying placeholders for your version.
7. Attach the augmenter to `RetrievalAugmentationAdvisor` and inspect the augmented query before calling the model in tests.
8. Cap tokens, remove duplicates, and maintain an evidence map to construct citations.
9. Test empty context, prompt injection, access permissions, conflicting documents, and missing metadata.
10. Monitor tokens, latency, groundedness, citation correctness, and cost after deployment.

`QueryAugmenter` is the bridge between retrieved documents and answer generation. It turns the initial question into a `Query` with enough context for the LLM to process, while giving the application control over evidence formatting and no-result policies. When positioned properly after retrieval/post-processing, `QueryAugmenter` helps a Modular RAG pipeline cleanly separate document search, prompt preparation, and answer generation.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — QueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/QueryAugmenter.html)
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
