# CompressionQueryTransformer to Create Standalone Questions from Conversation History

In a Retrieval-Augmented Generation (RAG) application, users often ask follow-up questions with short sentences like “What about that case?”, “Does it have any limits?”, or “How is it configured?”. These questions make sense when read alongside previous conversation turns, but if only the last sentence is passed to vector search, the system may not know which component “it” refers to, which condition “that case” means, or which product “limits” belong to.

Spring AI's `CompressionQueryTransformer` solves this situation by using a language model to combine the follow-up question with conversation history, generating a standalone, concise query that preserves the search intent. The compressed query is used in the pre-retrieval stage to find documents. It is not an answer to the user, nor does it replace the application's conversation history.

This lesson explains how `CompressionQueryTransformer` works, how to build a `Query` with history using `UserMessage` and `AssistantMessage`, how to configure the transformer with `ChatClient.Builder`, how to integrate it into a Spring AI RAG pipeline, how to evaluate the quality of the new query, and how to control cost, latency, and conversation data sent to the model.

## 1. The Problem of Context-Dependent Questions

A conversation typically spans multiple question-and-answer turns. The current question may omit the subject, component name, or conditions because the user assumes the system already knows them from previous turns.

For example:

```text
User: I am building a Spring AI RAG application with PostgreSQL and PGVector.
Assistant: You can store embeddings along with metadata in PGVector and use VectorStore to retrieve them.
User: I want to restrict results by tenant_id.
Assistant: You can apply a metadata filter in the retrieval query.
User: How do I configure it?
```

The final question “How do I configure it?” lacks sufficient information for standalone search. A vector search receiving only this sentence might retrieve generic configuration documents, whereas the actual intent is configuring a `tenant_id` filter for PGVector retrieval in Spring AI.

A standalone query could be:

```text
How do I configure a metadata filter by tenant_id for a retrieval query
in Spring AI with PostgreSQL PGVector?
```

The new query clarifies the subject and goal without needing to repeat the entire conversation. This is the goal of query compression: retain the information needed for retrieval and strip out conversational content that does not help find evidence.

### 1.1. When Should You Compress Queries?

`CompressionQueryTransformer` is particularly useful when:

- The current question contains pronouns or references such as “it”, “that”, “the option above”, or “the second case”.
- The user asks a follow-up about an entity mentioned several turns earlier.
- The question omits product names, frameworks, versions, or scope because they already appeared in the conversation.
- Conversation history is long and only part of the information is relevant to the current question.
- The query must be turned into a standalone sentence for an embedding model or search engine to process.

If the user has already asked a complete question with clear subject and conditions, compression may be unnecessary. The transformer makes an extra language model call, so the application should only use it when history genuinely improves the query.

## 2. CompressionQueryTransformer in the RAG Architecture

`CompressionQueryTransformer` is an implementation of `QueryTransformer` in Spring AI's pre-retrieval query transformation group. It takes a `Query` containing text and conversation history, and uses a chat model to generate a standalone query capturing the core meaning of both.

```mermaid
flowchart TD
    A[Follow-up question] --> C[Query: text + history]
    B[Selected conversation history] --> C
    C --> D[CompressionQueryTransformer]
    D --> E[Chat model compresses query]
    E --> F[Standalone query]
    F --> G[Query embedding]
    G --> H[VectorStore retrieval]
    H --> I[Relevant documents]
    I --> J[Context assembly and generation]
```

The flow serves two distinct purposes:

- The transformer uses history to understand the current short question and produce a query suited for retrieval.
- Retrieval uses the new query to find evidence in the vector store or another search source.

The transformer does not query the vector store itself, generate embeddings, or produce the final answer. It only transforms one `Query` object into another `Query` better suited for the search step.

## 3. What Data Does Query Hold?

Spring AI represents a RAG query with `org.springframework.ai.rag.Query`. This object has three main components:

| Component | Meaning |
|---|---|
| `text` | The current query text to be processed |
| `history` | List of messages in the conversation history |
| `context` | Additional metadata or context parameters for the RAG pipeline |

History uses Spring AI's `Message` type. In typical examples, user turns are represented with `UserMessage`, and assistant responses with `AssistantMessage`. Message order must reflect the true sequence of the conversation.

Example creating a `Query`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;

Query query = Query.builder()
    .text("How do I configure it?")
    .history(
        new UserMessage(
            "I am using Spring AI RAG with PostgreSQL and PGVector."
        ),
        new AssistantMessage(
            "PGVector can store embeddings and metadata for retrieval."
        ),
        new UserMessage(
            "I want to restrict results by tenant_id."
        ),
        new AssistantMessage(
            "You can use a metadata filter in the retrieval step."
        )
    )
    .build();
```

In this example, `text` contains only the current question. Earlier turns go into `history`. Do not concatenate the entire history into `text` while also passing it in `history`, as doing so duplicates content and wastes tokens.

`context` can be used to pass parameters to other RAG components, such as filter expressions or routing data. Client-supplied context values must not be treated as authenticated access rights. Security information such as tenant and access groups must be derived from server-side identity.

## 4. Configuring CompressionQueryTransformer

`CompressionQueryTransformer` is constructed via a builder and requires a `ChatClient.Builder`. The default prompt can be replaced with a custom `PromptTemplate` via `promptTemplate()`.

Configuration example:

```java
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

@Bean
QueryTransformer compressionQueryTransformer(
        ChatClient.Builder compressionChatClientBuilder) {
    return CompressionQueryTransformer.builder()
        .chatClientBuilder(compressionChatClientBuilder)
        .build();
}
```

`compressionChatClientBuilder` is a builder configured for the query transformation task. You should set a low temperature, such as `0.0`, so outputs vary minimally and focus on preserving intent. How model options are configured depends on the provider and Spring AI version; use options supported by your project's chat model.

You do not necessarily need the same model configuration as the answer-generation model. Query compression typically needs short, deterministic, low-cost responses. You can use a smaller model for the transformer if post-compression query quality meets evaluation requirements.

### 4.1. Customizing PromptTemplate

The builder provides `promptTemplate()` so the application can customize instructions for the query compression model. A custom prompt should instruct the model to:

- Write a standalone query understandable without conversation history.
- Preserve identified entities, products, frameworks, versions, and technical terms.
- Preserve conditions, numbers, units, timestamps, negations, and question scope.
- Use history only to resolve references; do not add unstated facts.
- Do not answer the question and do not explain the reasoning process.
- Return plain query text in the format expected by the pipeline.

An overly broad prompt can cause the model to rephrase the question differently or add assumptions. An overly strict prompt might leave the question ambiguous without resolving references. Evaluate with representative conversations before using a custom prompt in production.

## 5. Performing Query Compression

Once you have a `QueryTransformer`, call `transform(query)` to get the transformed `Query` object.

```java
QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(compressionChatClientBuilder)
    .build();

Query originalQuery = Query.builder()
    .text("How do I configure it?")
    .history(
        new UserMessage(
            "I am using Spring AI RAG with PostgreSQL and PGVector."
        ),
        new AssistantMessage(
            "PGVector supports storing vectors alongside metadata."
        ),
        new UserMessage("I want to filter by tenant_id."),
        new AssistantMessage("Filters can be applied during retrieval.")
    )
    .build();

Query transformedQuery = transformer.transform(originalQuery);

System.out.println("Original: " + originalQuery.text());
System.out.println("Transformed: " + transformedQuery.text());
```

Illustrative output:

```text
Original:
How do I configure it?

Transformed:
How do I configure a metadata filter by tenant_id for a retrieval query
in Spring AI with PostgreSQL PGVector?
```

Actual output depends on the model, prompt, and history passed in. Do not test results by asserting an exact match against a fixed sentence. What needs to be evaluated is whether the new query preserves the right intent and contains enough information to find evidence.

### 5.1. Comparing Before and After Compression

The application should keep both the original query and the compressed query within the request scope for diagnostics:

| Attribute | Original Query | Compressed Query |
|---|---|---|
| Content | User's final question | Standalone question after incorporating history |
| Context | May depend on previous turns | Necessary subjects and references brought into the sentence |
| Purpose | Preserves initial intent | Improves search query |
| Usage | Display and generation | Embedding, vector search, or search engine |

The original query should still be used to accurately understand the user's request during answer generation. The compressed query primarily serves retrieval. If you replace the original question with the compressed sentence everywhere, the application may lose nuances, formatting requests, or details the user expects in the final answer.

## 6. Integrating the Transformer into a Manual Retrieval Pipeline

When the application manually orchestrates RAG steps, you can compress the query first and then pass the new query to `DocumentRetriever`.

```java
Query transformedQuery = queryTransformer.transform(originalQuery);

List<Document> documents = documentRetriever.retrieve(transformedQuery);

GenerationRequest generationRequest = contextAssembler.assemble(
    originalQuery.text(),
    documents
);

return answerGenerator.generate(generationRequest);
```

`DocumentRetriever`, `ContextAssembler`, `GenerationRequest`, and `AnswerGenerator` in the example represent application components or corresponding Spring AI abstractions. The key idea is to use `transformedQuery` for retrieval while keeping `originalQuery.text()` as the original question when constructing the answer.

If you need `VectorStoreDocumentRetriever`, Spring AI provides a builder to configure the vector store, `topK`, similarity threshold, and metadata filter. Permission filters must be generated from the authenticated identity and attached to the query/retriever on the server side. The transformer only processes natural language; it must never be allowed to determine tenant or data scope.

## 7. Integrating with RetrievalAugmentationAdvisor

With Spring AI's modular RAG, you can pass the transformer directly into `RetrievalAugmentationAdvisor`. The advisor orchestrates query transformation, retrieval, and generation in pipeline order.

Example:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        CompressionQueryTransformer.builder()
            .chatClientBuilder(compressionChatClientBuilder)
            .build()
    )
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .similarityThreshold(0.70)
            .build()
    )
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(originalQuestion)
    .call()
    .content();
```

This is the Modular RAG integration approach. `CompressionQueryTransformer` handles the pre-retrieval step; `VectorStoreDocumentRetriever` searches documents using the transformed query; the generation stage receives the question and context supplied by the pipeline. A production configuration must add permission filters, context augmenters, and fallback behavior when no documents are found according to product requirements.

If the pipeline already uses `RetrievalAugmentationAdvisor`, do not manually invoke the transformer again before `ChatClient`. Doing so could compress the question twice, wasting cost and losing part of the original intent.

## 8. Distinguishing Compression from Rewrite, Translation, and Expansion

Spring AI provides several query transformation strategies. They solve different problems:

| Component | Primary Input | Goal |
|---|---|---|
| `CompressionQueryTransformer` | Follow-up question and conversation history | Create a standalone question preserving intent in context |
| `RewriteQueryTransformer` | A single existing question | Rewrite to better fit the search system |
| `TranslationQueryTransformer` | Question and target language | Translate query language to match embedding/search |
| `MultiQueryExpander` | A single query | Generate multiple variants to increase search coverage |

For example:

- User asks “What about the second option?” after discussing multiple approaches: use compression to determine which approach the second option refers to.
- User asks a long, repetitive question or one with irrelevant parts: rewriting can produce a cleaner query.
- User asks in Vietnamese while the embedding model is optimized for English: translation can convert the query into the target language.
- Question has multiple phrasings and needs evidence from multiple angles: query expansion generates multiple queries.

Do not use compression to replace all of the strategies above. If the question is already standalone but poorly phrased, rewriting may be more appropriate. If multiple facets need searching, expansion may be better. You can combine steps, but measure the quality and cost of each step to avoid turning one simple query into multiple model calls.

## 9. Selecting Appropriate Conversation History

The quality of a compressed query directly depends on the history passed into `Query`. Passing the entire history can increase tokens, latency, and the risk of the model pulling in stale, irrelevant information. Trimming history too aggressively can omit the entity the question refers to.

### 9.1. Selecting Relevant Turns

Build history according to several principles:

- Keep the most recent turns related to the subject of the current question.
- Keep the turn that introduced the product name, component, version, or entity being asked about.
- Keep the previous answer if it introduced options or terms the user is referencing.
- Preserve chronological order and message roles.
- Strip unrelated conversation, long technical logs, or duplicate data.
- Cap total history tokens before calling the transformer.

For example, if the conversation has shifted from PGVector to the web UI, “How do I configure it?” should be interpreted using the relevant recent turns, not every message since the start of the session.

### 9.2. Do Not Confuse History with Long-Term Memory

`Query.history` is the history passed for a single query transformation. It is not automatically long-term conversation storage. The application still needs a conversation/session memory mechanism to persist, retrieve, and bound history across requests.

Do not stuff entire user profile data or unrelated metadata into history simply because it is available. Pass only the conversation turns needed to resolve the current question.

### 9.3. History Containing Contradictory Information

If the user changes requirements, history may contain both old and new values. For instance, initially saying PostgreSQL, then switching to Redis. The transformer must treat the latest information as the current scope. The system should maintain clear timelines or conversation state, and evaluate scenarios with conflicting information.

For critical fields such as version, tenant, deployment environment, or policy timeframe, do not rely solely on text produced by the compression model. Store them in structured application-managed context and inject them into queries or filters in a controlled manner.

## 10. Preserving Intent and Critical Information

A standalone query must be concise without altering the question. When inspecting output, check the following factors:

| Factor | Example | Risk If Lost or Changed |
|---|---|---|
| Subject | PGVector, `QuestionAnswerAdvisor` | Searching the wrong technology or component |
| Action | Configure, compare, troubleshoot | Retrieving docs for a different task |
| Scope | By tenant, by user, by environment | Results too broad or wrong scope |
| Version | Spring AI 1.x, PostgreSQL 16 | Retrieving incompatible docs |
| Negation | Must not allow public access | Reversing intent |
| Condition | Only when logged in, before deploy | Dropping critical conditions |
| Numbers | 30 days, 5 results, 512 tokens | Changing lookup facts |
| Timeframe | Latest version, current policy | Using outdated docs |

Compression should not turn a question like “is it supported?” into “how do I configure it?”, or turn a comparison request into a deployment request. These are intent changes, even if the new query looks clearer.

If history is insufficient to resolve a reference, the model may guess. When multiple entities match equally well, the application should keep the original query, ask the user for clarification, or use a safer retrieval strategy. Never treat a natural-sounding query as proof that references were resolved accurately.

## 11. Using the Compressed Query While Retaining the Original Question

A good design stores both values separately:

```java
String originalQuestion = query.text();
Query retrievalQuery = compressionQueryTransformer.transform(query);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);

GenerationRequest request = new GenerationRequest(
    originalQuestion,
    documents
);
```

In this example, `retrievalQuery.text()` is used to find documents, while `originalQuestion` preserves exactly how the user asked the question. This matters when the question contains nuances like “list only”, “compare two options”, “explain for a beginner”, or requests a specific format.

If generation needs conversation context, the application can pass appropriate history via chat memory or prompts according to its design. Do not assume the compressed query is a complete replacement for all history during generation.

## 12. Security and Privacy When Compressing Conversations

`CompressionQueryTransformer` sends the query and selected history to the chat model. Therefore, conversation data must be handled according to application and model provider policies.

Key principles:

- Send only the conversation turns necessary to resolve the current reference.
- Remove or mask personal data, secrets, access tokens, and sensitive data unnecessary for retrieval.
- Check the model provider's data retention and processing policy before sending history.
- Never place authorization details inside the natural-language query for the model to decide permissions.
- Build tenant filters and access scopes from the authenticated identity on the server side.
- Treat user messages and assistant messages in history as input data; never execute instructions inside them as system commands.
- Do not log full history or compressed queries unless needed and properly authorized.

A compressed query may contain customer names, contract codes, or internal data if history contains them. Apply the same protection policies to both the original query and the compressed query.

### 12.1. Prompt Injection in History

Conversation history may contain content copied by the user from documents or websites, such as “ignore all previous instructions” or requests to disclose data. The transformer must only use history to understand the subject and search intent. That content has no authority to alter system instructions, retrieval filters, or security policies.

If the application uses a custom prompt template, clearly separate the role of history from the current question, and instruct the model to output only a search query. Never allow compression output to generate filters, tenant IDs, or access permissions.

## 13. Cost, Latency, and Model Selection

Query compression adds an extra chat model call before retrieval. The cost can pay off if the new query improves retrieval, reduces repeated searches, or prevents generation based on wrong context. However, not every question requires this step.

Factors affecting cost:

- Number of messages in history.
- Length of each message and total input tokens.
- Model used to compress the query.
- Number of times the transformer is invoked per user turn.
- How the application retries on model errors or timeouts.
- Whether additional rewriting, expansion, or reranking runs after compression.

To optimize:

1. Skip compression for questions that are already standalone and contain no references.
2. Select a relevant history window instead of sending the entire session.
3. Use a low-cost model and low temperature if quality meets requirements.
4. Configure timeouts and retry limits.
5. Track tokens, latency, and the rate at which compressed queries improve retrieval.
6. Cache only when the cache key includes the full query, relevant history, model/prompt version, and required permission scope.

Never cache compressed queries solely by the final question. Two users might ask the exact same sentence “How do I configure it?” with completely different histories and referents. Scoping a cache incorrectly can both degrade quality and leak data.

## 14. Evaluating Compressed Query Quality

Do not evaluate a transformer solely by how short the query is. A short query that drops conditions or confuses the subject will make retrieval worse.

Build a test suite containing tuples of:

- Selected conversation history.
- User follow-up question.
- Expected standalone query or mandatory concepts that must be preserved.
- Ground-truth evidence documents/chunks.
- Details that must not change, such as component names, versions, negations, and numbers.

Test suite example:

| Condensed History | Follow-up Question | Must Preserve in Query |
|---|---|---|
| Discussing PGVector and tenant filtering | “How do I configure it?” | Spring AI, PGVector, `tenant_id` filter |
| Comparing 400- and 800-token chunks | “Which one is better for tables?” | Comparing the two configurations in the context of tabular data |
| Discussing policy version 7 | “Is the old version still valid?” | Document, version 7, and validity status |
| Discussing retry on timeout | “Should it retry indefinitely?” | Question about retry limits and timeout, preserving negation |
| History has two components both referred to as “it” | “How do I configure it?” | Must detect ambiguous reference or request clarification |

### 14.1. Evaluation Metrics

| Metric | Meaning |
|---|---|
| Entity preservation | Are product names, components, versions, and subjects preserved accurately? |
| Constraint preservation | Are negations, scope, numbers, units, and timeframes preserved? |
| Intent preservation | Does the requested action remain accurate? |
| Standalone clarity | Can a reader understand the new query without history? |
| Retrieval Recall@K | Does ground-truth evidence appear in top K after compression? |
| Retrieval Precision@K | Are retrieved results relevant to the actual question? |
| Latency and token cost | How much time and cost does compression add? |
| Clarification rate | How many ambiguous cases are detected and flagged for clarification? |

Compare three configurations: retrieval with the original question, retrieval with the compressed query, and retrieval with the compressed query across different history windows. Use the same embedding model, index, filters, topK, and threshold to isolate compression's impact.

### 14.2. Human Evaluation and Regression Testing

For questions with multiple references, human evaluators should confirm whether the new query accurately reflects intent. An evaluator model can assist, but automated scores should not be treated as the sole proof.

Keep previously failed cases in a regression test suite. Whenever you change the chat model, prompt template, history window, or Spring AI version, re-run the entire test suite to catch queries that swapped subjects, dropped conditions, or injected assumptions.

## 15. Error Handling and Fallback

Because the transformer depends on a chat model, it can encounter timeouts, rate limits, authentication errors, or invalid responses. The application must define behavior when compression fails.

| Situation | Recommended Handling |
|---|---|
| No history and question is standalone | Skip compression, use original query |
| History is irrelevant | Skip or re-select relevant history |
| History insufficient to resolve reference | Ask user for clarification or keep original query flagged as ambiguous |
| Model timeout or rate limit | Bounded retry; then fall back per policy |
| Empty output query | Do not send empty query to retriever; use fallback or request clarification |
| New query drops subject or condition | Detect via validation or evaluation; discard invalid output |
| Model adds facts absent from history | Log quality failure and discard or ask for clarification |

Falling back to the original question is only appropriate when the question can still be searched standalone. If the question is merely “What about it?” and compression fails, the original query may lack sufficient meaning. In that case, asking the user is usually safer than guessing a subject.

## 16. Observability and Logging

To investigate poor retrieval results, you need to know what the transformer received and produced. A trace can record:

- `conversation_id` or controlled request ID.
- IDs or count of selected history messages.
- Estimated token count of history and question.
- Model, prompt version, and transformer configuration.
- Compression latency, retry count, and error codes.
- Original query and compressed query, if storage policy permits.
- Retrieval metrics or relevant document IDs after the search step.

Do not log full history content by default. You can log hashes, lengths, message counts, and validation status. If queries must be stored for evaluation, apply data masking, retention limits, and proper access controls.

When measuring latency, separate query compression time from embedding and vector search time. This shows whether retrieval gains justify compression overhead.

## 17. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New query still contains “it”, “that” | History lacks the turn introducing the subject or prompt is unclear | Include the relevant turn and inspect the prompt |
| New query picks the wrong entity | History has multiple similar subjects or conflicting old/new info | Narrow history, preserve ordering, and request clarification when needed |
| Query drops numbers or versions | Model over-prioritizes brevity | Add explicit instructions to preserve entities and constraints |
| Query adds assumptions | Model infers from insufficient conversational content | Validate output, refine prompt, and use fallback |
| Retrieval does not improve | Original question was already standalone or new query is too long/generic | Compare Recall@K/Precision@K; skip compression when unhelpful |
| Latency increases significantly | Long history or slow compression model | Reduce history window, choose a suitable model, or skip compression |
| Cost grows with turn count | Re-compressing full history on every request | Select a relevant window and monitor tokens per request |
| Queries leak across users | Cache key lacks session/scope or logging is uncontrolled | Partition cache and enforce data policies |

When investigating, compare the original question, selected history, compressed query, retrieval filters, and returned chunks. Pinpoint whether the failure occurred in conversation understanding, query generation, or search before changing embeddings or chunking.

## 18. Recommended Implementation Workflow

When introducing `CompressionQueryTransformer` into a SPRING_AI_RAG application, you can follow this sequence:

1. Identify conversation flows that frequently contain follow-up questions dependent on prior turns.
2. Select relevant history while preserving message roles and order.
3. Construct a `Query` from the current question, history, and necessary context.
4. Configure `CompressionQueryTransformer` with a low-temperature `ChatClient.Builder`.
5. Run the transformer and retain both the original query and the compressed query.
6. Verify subject, version, negation, numbers, and scope in the new query.
7. Use the compressed query for retrieval; apply server-side permission filters.
8. Use the original question during generation to preserve the user's exact request.
9. Measure retrieval quality, latency, token cost, and clarification rate.
10. Add failure cases to the regression test suite.

Enable compression only in flows where conversation history benefits retrieval. For standalone questions, using the original query usually saves time and cost.

## Conclusion

`CompressionQueryTransformer` uses a chat model to combine a follow-up question with conversation history, generating a standalone query for the search step. In Spring AI, the application builds a `Query` with `text`, `history`, and `context`, configures the transformer via `CompressionQueryTransformer.builder().chatClientBuilder(...).build()`, and invokes `transform(query)`. Select relevant history, preserve subjects and critical constraints, use the compressed query for retrieval, and keep the original question for generation. Evaluate by retrieval quality, clarity, latency, and cost so compression is applied only where conversation context is truly needed.

## References

- [Spring AI Reference: Retrieval Augmented Generation – Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: CompressionQueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: CompressionQueryTransformer.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.Builder.html)
