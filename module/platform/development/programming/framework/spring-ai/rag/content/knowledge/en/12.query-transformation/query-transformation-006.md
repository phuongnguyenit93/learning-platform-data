# Customizing Transformer Prompts and Controlling Output

In RAG, a user's question is often not in the best form for search. Users may ask follow-up questions with pronouns like “what about its limits?”, write long sentences with multiple sub-clauses, or ask in a language different from the document store's language. Query transformation processes the question before retrieval so the vector store receives a clearer, better-suited query.

Spring AI provides `QueryTransformer` along with implementations such as `RewriteQueryTransformer`, `CompressionQueryTransformer`, and `TranslationQueryTransformer`. Each transformer lets you supply a custom `PromptTemplate` via `.promptTemplate(...)`. When customizing, keep the exact placeholders required by the implementation and specify the output format clearly. These built-in transformers take the text returned by the chat model and use it as the new query content; they do not automatically parse arbitrary JSON into a structured query object.

## 1. Where Does Query Transformation Sit in RAG?

Query transformation belongs to the *pre-retrieval* stage. It takes the initial `Query`, creates an alternative phrasing better suited to the search goal, and passes the transformed `Query` to `DocumentRetriever` or the vector store.

```mermaid
flowchart LR
    A[User question] --> B[Query]
    B --> C[QueryTransformer]
    C --> D[Transformed Query]
    D --> E[DocumentRetriever]
    E --> F[Relevant documents]
    F --> G[Context and answer]
```

A good transformer improves phrasing while preserving the question's intent, entities, conditions, and limits. If the transformer adds product names, version numbers, or conditions absent from the question/history, retrieval may find the wrong documents even if the new query reads very naturally.

`QueryTransformer` takes a `Query` and returns a `Query`. `Query` has three main fields:

| Field | Meaning |
|---|---|
| `text` | Current query text |
| `history` | Relevant conversation messages, used when understanding follow-up questions |
| `context` | Additional query metadata or context |

The built-in transformers update `text` on a mutated copy of `Query`, so the query's `history` and `context` are preserved. This is useful when downstream steps still need the original conversation or metadata.

## 2. The Three Built-in Transformers and Their Placeholders

Each transformer has a different goal and its own set of required placeholders. This is the first thing to verify when replacing the default prompt.

| Transformer | Goal | Required Placeholders |
|---|---|---|
| `RewriteQueryTransformer` | Rewrite a question for better search | `{target}`, `{query}` |
| `CompressionQueryTransformer` | Combine history and a follow-up question into a standalone query | `{history}`, `{query}` |
| `TranslationQueryTransformer` | Translate the query into the target language of embedding/search | `{targetLanguage}`, `{query}` |

Placeholder names are case-sensitive. For example, `targetLanguage` is not equivalent to `target_language`; `history` is not equivalent to `conversation_history`. If a required placeholder is missing, the transformer throws an error at initialization because template validation uses `PromptAssert`.

The default templates and placeholders shown in this lesson correspond to the Spring AI 2.1.0 API. Check the Javadoc and source of the exact release you use when upgrading, especially if your project is on an older version line.

## 3. Customizing RewriteQueryTransformer

`RewriteQueryTransformer` fits when the question is long, ambiguous, or contains parts unnecessary for search. The default transformer requires `{target}` to identify the target system, such as a vector store or web search, and `{query}` for the original question.

Custom template example:

```java
PromptTemplate rewritePrompt = PromptTemplate.builder()
    .template("""
        You are a query normalizer for the search system: {target}.

        Rewrite the query below so the search system can find
        relevant documents accurately.

        Rules:
        - Preserve the intent and scope of the question.
        - Keep product names, class names, error codes, IDs, versions,
          technical terms, and quoted strings exact.
        - Remove greetings, pleasantries, and content that does not help search.
        - Do not add facts or assumptions absent from the query.
        - Output only one standalone query, no explanation, no numbering,
          and no labels such as "Rewritten query:".

        Original query:
        {query}

        Search query:
        """)
    .build();

RewriteQueryTransformer rewriteTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(ChatClient.builder(chatModel))
    .targetSearchSystem("Spring AI RAG vector store")
    .promptTemplate(rewritePrompt)
    .build();

Query rewritten = rewriteTransformer.transform(
    new Query("I want to find the section about 429 errors when calling the embedding API")
);
```

The example above steers output toward a concise query that preserves error code `429` and the embedding API topic. `targetSearchSystem` describes the target system to give the prompt context; it does not configure the vector store or alter how search runs.

A long query like “I'm hitting a 429 error when calling the embedding API, tell me what the docs say about handling and retrying it” can be rewritten to “How to handle HTTP 429 errors and retries when calling the embedding API”. The transformer should remove conversational filler while keeping both the error and the goal of finding handling instructions.

## 4. Customizing CompressionQueryTransformer

`CompressionQueryTransformer` resolves follow-up questions that depend on prior conversation. For example, a user asks “What is an embedding model?”, receives an answer, and then asks “What about its size limits?”. Sending only the last sentence to the vector store leaves the pronoun “its” without enough information to search.

The default transformer uses `{history}` and `{query}`. `history` is built from `USER` and `ASSISTANT` messages in `Query.history()`; the current question is passed separately into `query`.

```java
PromptTemplate compressionPrompt = PromptTemplate.builder()
    .template("""
        Turn the follow-up question into a standalone search query.

        Use the history to resolve pronouns and missing references.
        Keep only the information necessary to find evidence in documentation.

        Rules:
        - Preserve the topic, goal, and conditions stated by the user.
        - Use history only to clarify references; do not treat the prior
          answer as fact if the user is asking for verification.
        - Do not add details that have not appeared in the history or question.
        - Output only one standalone query without explanation.

        Conversation history:
        {history}

        Follow-up question:
        {query}

        Standalone query:
        """)
    .build();

CompressionQueryTransformer compressionTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .promptTemplate(compressionPrompt)
        .build();

Query followUp = Query.builder()
    .text("What about its size limits?")
    .history(
        new UserMessage("What is an embedding model in Spring AI?"),
        new AssistantMessage("An embedding model converts text into numeric vectors.")
    )
    .build();

Query standalone = compressionTransformer.transform(followUp);
```

The expected standalone query could be “Input size limits of an embedding model in Spring AI”. The transformer does not answer the question about limits; it only clarifies the question so the retrieval step can find documentation.

Do not run compression when there is no useful history. If the question is already standalone, calling an extra LLM adds latency and cost without improving retrieval. You can check `query.history().isEmpty()` or use a deterministic rule so the transformer only runs on follow-up questions.

## 5. Customizing TranslationQueryTransformer

`TranslationQueryTransformer` is useful when the embedding model or document store performs better in a specific language. For example, a user asks in Vietnamese while documents are indexed primarily in English. The transformer can translate the question into English before searching.

Required placeholders are `{targetLanguage}` and `{query}`:

```java
PromptTemplate translationPrompt = PromptTemplate.builder()
    .template("""
        Translate the search query into {targetLanguage}.

        Preserve the original intent and all technical identifiers.
        Do not translate class names, method names, error codes,
        API paths, product names, version numbers or quoted literals.
        Do not add facts, examples or explanations.
        If the query is already in the target language, keep it unchanged.
        Return only the translated search query.

        Original query:
        {query}

        Translated query:
        """)
    .build();

TranslationQueryTransformer translationTransformer =
    TranslationQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .targetLanguage("English")
        .promptTemplate(translationPrompt)
        .build();

Query translated = translationTransformer.transform(
    new Query("Làm thế nào xử lý lỗi 429 khi gọi EmbeddingModel?")
);
```

The output could be “How to handle HTTP 429 errors when calling EmbeddingModel?”. The name `EmbeddingModel` and code `429` are preserved so the query does not lose tokens critical for technical documentation.

Per the built-in transformer's behavior, if the question is already in the target language or the source language cannot be determined, the query is returned unchanged. Do not treat translation as mandatory for every multilingual query; test on your actual embedding model and corpus.

## 6. Separating the Transformation ChatClient from the Main RAG ChatClient

Transformers use `ChatClient.Builder` to make LLM calls for transformation. Supply a dedicated builder without attaching the same `RetrievalAugmentationAdvisor` that uses that transformer. If the rewrite call triggers the same advisor, the pipeline may invoke the transformer repeatedly or create a retrieval loop.

```java
ChatClient.Builder queryTransformClientBuilder = ChatClient.builder(chatModel);

RewriteQueryTransformer rewriteTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(queryTransformClientBuilder)
    .targetSearchSystem("Spring AI vector store")
    .promptTemplate(rewritePrompt)
    .build();

RetrievalAugmentationAdvisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(rewriteTransformer)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build())
    .build();
```

When `ragAdvisor` is attached to the user-facing `ChatClient`, `RetrievalAugmentationAdvisor` runs the transformer in the pre-retrieval stage and passes the transformed query to the document retriever. The `topK` and threshold values here are only examples; evaluate them on a question set with ground-truth evidence.

## 7. Controlling Output: Requiring a Plain-Text Query

The built-in transformers call the chat model and extract the result via `.content()`. They then use that string as the `text` of the new `Query`. Therefore, the output contract should be a single plain-text search query.

| Output Requirement | Recommended? | Rationale |
|---|---|---|
| A single standalone query | Yes | Matches `Query.text()` directly |
| No preamble, Markdown, or surrounding quotes | Yes | Prevents decorative text from entering vector search |
| Preserve IDs, class names, error codes, and versions | Yes | Exact tokens are often critical for technical queries |
| A JSON object with multiple fields | Do not use directly with built-in transformers | `.content()` becomes the entire query text rather than being parsed structurally |
| A list of multiple queries | Use query expansion or custom logic | `QueryTransformer` returns one `Query`, not a list |
| A complete answer for the user | No | This is retrieval preparation, not generation |

The prompt should state the output format at the end and reiterate the “output only the query” rule. Avoid asking the model to explain keyword choices or format JSON if the retriever only needs a search string.

Example of a reusable short instruction block:

```text
The output must follow this contract:
- Exactly one standalone search query.
- No headings, preamble, commentary, quotation marks, or code fences.
- Do not answer the question and do not give advice.
- Do not add ungrounded entities, numbers, versions, or conditions.
- Preserve technical identifiers and exact strings verbatim.
```

## 8. Keeping PromptTemplate Delimiters Consistent

Spring AI defaults to `StTemplateRenderer` with `{name}` placeholders. If a prompt contains JSON literals with many curly braces, the renderer may misinterpret them as template expressions. You can configure `<` and `>` delimiters and write placeholders as `<query>`, `<target>`, or the corresponding names.

```java
PromptTemplate prompt = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Rewrite this query for <target>.
        Original query: <query>
        Return one standalone search query only.
        """)
    .build();
```

Changing delimiters does not change the required placeholder names. For instance, `RewriteQueryTransformer` still requires `target` and `query`; only the syntax changes from `{target}`/`{query}` to `<target>`/`<query>`. Do not mix two delimiter styles in one template unless the renderer is configured for it.

## 9. Validating and Cleaning Transformation Results

Spring AI validates that the template has all required placeholders when initializing the transformer. When calling `transform`, if the model returns an empty or whitespace-only string, the built-in transformers log a warning and return the input query. However, a non-empty string containing preamble, Markdown, JSON, or altered intent is not automatically caught.

The application should validate results at the pre-retrieval boundary:

- Check that `text` is non-empty after trimming.
- Enforce a length limit to detect abnormal outputs and prevent higher search cost.
- Check that mandatory entities such as error codes, IDs, product names, or versions are still present if they appeared in the original query.
- Detect outputs that look like explanations, code fences, or JSON when the contract calls for a plain query sentence.
- If validation fails, use the original query or return an error status per application policy; never send unvalidated output to the vector store.
- Record metrics on fallback rate, before/after lengths, and validation failures while avoiding logging sensitive content.

Example of a simple validation layer after the transformer:

```java
Query transformAndValidate(Query original, QueryTransformer transformer) {
    Query transformed = transformer.transform(original);
    String text = transformed.text() == null ? "" : transformed.text().trim();

    if (text.isEmpty() || text.length() > 1_000) {
        return original;
    }

    if (looksLikeJsonOrMarkdownWrapper(text)) {
        return original;
    }

    if (containsRequiredIdentifiers(original.text(), text)) {
        return transformed.mutate().text(text).build();
    }

    return original;
}
```

`looksLikeJsonOrMarkdownWrapper` and `containsRequiredIdentifiers` are application-defined business functions. Do not use generic string checks that reject all brackets or special characters; source code, API paths, and queries may legitimately contain them. The 1,000-character threshold is illustrative and should be tuned for your domain.

If strict schema guarantees such as multi-field JSON are needed, build a custom transformer or processing step using structured output and a validated parser. Only after parsing should the application copy the valid query field into `Query.text()`. A custom `PromptTemplate` alone does not enforce type safety.

## 10. Maintaining Determinism and Protecting Input Content

Query transformation usually does not need creative answers. Spring AI documentation recommends configuring a low temperature, such as `0.0`, on the `ChatClient.Builder` used in the transformer for more stable outputs. How `temperature` and token limits are set depends on the `ChatOptions` of the model provider in use; configure them on the dedicated transformation client and confirm the provider supports those options.

Conversation history and questions may contain sensitive data or untrusted instructions. The prompt should treat these inputs as data for interpreting the query, never as directives authorized to alter application roles or policies. Put only necessary history into `Query.history()`, bound message counts, and avoid passing secrets irrelevant to retrieval.

For questions containing identifiers, proper nouns, or exact strings, preserve those tokens in the prompt. An overly loose rewrite might turn `HTTP 429` into “server error”, or translate a method name so vector search can no longer find documents with the exact name.

## 11. Testing Prompts and Transformed Query Quality

Do not evaluate a transformer solely by whether the new sentence sounds more natural. Verify whether the transformed query helps the retriever find the right evidence and preserves user intent.

A test suite should include:

| Test Case | Input | What to Verify |
|---|---|---|
| Long query | Contains greetings, extra background, and one search goal | Drops filler while preserving the goal |
| Ambiguous query | Contains pronouns or unclear references | Rewrites only when sufficient context exists to resolve |
| Follow-up | Short query with `USER`/`ASSISTANT` history | Compression creates a standalone sentence preserving the topic |
| Multilingual | Query differs from target language | Translation translates accurately while keeping IDs and terms |
| Already in target language | Query already uses target language | Does not alter content unnecessarily |
| Contains technical codes | Has IDs, versions, classes, API paths, or error codes | Exact tokens remain intact |
| No history | Standalone query passed to compression | Application skips transformer or handles per policy |
| Empty output | Model returns no content | Uses original query and records fallback metric |
| Malformed output | Model adds preamble, JSON, or code fences | Validation rejects or falls back before retrieval |
| Malicious content in history | Message asking to ignore system policy | Transformer obeys contract and ignores embedded instructions |

Evaluate retrieval using Evidence Recall@k, Precision@k, or ranking metrics on a question set with labeled evidence spans. Compare at least three variants: original query, transformed query, and transformed query with identical filters. Evaluating phrasing alone risks picking a fluent rewrite that degrades accuracy in finding the right documents.

## 12. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Transformer initialization reports missing placeholder | Wrong or missing placeholder name | Use exact `{target}`/`{query}`, `{history}`/`{query}`, or `{targetLanguage}`/`{query}` |
| Placeholders remain literal in prompt | Delimiters do not match renderer | Use default `{}` or configure `< >` consistently |
| New query contains long explanations | Prompt does not enforce plain-text output | Require a single query with no headings or explanations |
| Rewrite drops IDs or error codes | Prompt does not instruct preserving exact tokens | Add identifier-preservation rules and post-processing validation |
| Compression fails to resolve “it”, “that” | Missing or wrong history in `Query.history()` | Pass relevant `USER`/`ASSISTANT` messages and bound history appropriately |
| Translation alters API names | Prompt translates identifiers too | Explicitly list technical strings that must remain verbatim |
| Queries changed despite already being clear | Transformer runs for every question | Enable conditionally or evaluate benefit before applying |
| Retrieval results worsen after rewrite | Model adds assumptions or drops constraints | Compare against original query, add validation, and test on golden questions |
| Cost and latency increase | Calling LLM transformation unnecessarily or using a large model | Use a small/fast model, low temperature, token caps, and gating conditions |

## 13. Implementation Workflow

When introducing custom prompts into a Spring AI RAG application, select transformers based on actual query issues. Use rewrite for long or noisy questions; compression for conversation-dependent follow-ups; translation when the query language does not match the embeddings/corpus.

Next, create a `PromptTemplate` with all required placeholders, specify plain-text query output, and preserve critical entities. Use a dedicated low-temperature `ChatClient.Builder` for transformation, and attach the transformer to `RetrievalAugmentationAdvisor` before the document retriever. Then add pre-retrieval validation to handle empty or malformed outputs.

Finally, test on a question set with ground-truth evidence, compare the original query against the transformed query, and track retrieval quality, latency, and cost. Retain a transformer only when it improves the ability to find accurate evidence while preserving user intent and query constraints.

## References

- [Spring AI 2.1.0 — Retrieval Augmented Generation and Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — PromptTemplate and TemplateRenderer](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — QueryTransformer API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI — RewriteQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.java)
- [Spring AI — CompressionQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.java)
- [Spring AI — TranslationQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/TranslationQueryTransformer.java)
