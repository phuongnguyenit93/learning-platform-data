# Where Retrieved Documents Are Injected into the Question

Spring AI's `QuestionAnswerAdvisor` connects vector store search with the chat call. The advisor receives the user's question, retrieves relevant `Document` entries, and appends their content to the user text sent to the model. This injection point matters: the model receives both the original question and retrieved evidence in the same augmented user message, while the application can still extract the list of used documents from advisor metadata to display sources or evaluate results.

In Spring AI applications within the `SPRING_AI_RAG` scope, understanding exactly how the advisor builds the prompt helps teams control context placement, prompt instructions, token budgets, citations, and execution order alongside other advisors. `QuestionAnswerAdvisor` fits streamlined RAG flows where querying the vector store and appending document content happen before the chat model generates an answer.

## 1. Where Does QuestionAnswerAdvisor Sit in ChatClient?

`ChatClient` accepts a system message, a user message, and settings for a single chat invocation. An advisor is a component participating in `ChatClient`'s processing chain; it can inspect and modify the request before it reaches the chat model, and enrich the response once the call completes.

With `QuestionAnswerAdvisor`, the main flow consists of four steps:

1. Read the current user message text to serve as the search query.
2. Build a `SearchRequest` from the supplied configuration, set the question as the query, and apply filters if any.
3. Call `VectorStore.similaritySearch(...)`, collect the `Document` list, and join their text content into context.
4. Render the prompt template with the question and context, then use `augmentUserMessage(...)` to append the text to the user message before the request reaches the chat model.

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant Q as QuestionAnswerAdvisor
    participant V as VectorStore
    participant L as Chat model
    U->>C: Send question
    C->>Q: Advisor before(request)
    Q->>Q: Read user message as query
    Q->>V: similaritySearch(SearchRequest)
    V-->>Q: List<Document>
    Q->>Q: Join document text into context
    Q->>Q: Render query + question_answer_context
    Q-->>C: Request with augmented user message
    C->>L: Send augmented prompt
    L-->>C: Answer
    C->>Q: Advisor after(response)
    Q-->>C: Response with retrieved documents
    C-->>U: Return answer
```

Remember that retrieval occurs before the chat model generates an answer. The advisor uses the user message as it exists at the moment it runs as the query; if the application wants retrieval based on a rewritten question or conversation history, that normalization step must run before the advisor or be designed as a separate step in the advisor chain.

## 2. Where Are Documents Inserted in the Prompt?

By default, `QuestionAnswerAdvisor` injects context into the **user text**. It does not convert retrieved passages into a system message. The system message configured by the application retains its role for high-level instructions; the user message is expanded using a template containing the question and document content.

The advisor's default template has the following general structure:

```text
{query}

Context information is below, surrounded by ---------------------

---------------------
{question_answer_context}
---------------------

Given the context and provided history information and not prior knowledge,
reply to the user comment. If the answer is not in the context, inform
the user that you can't answer the question.
```

The two placeholders have specific roles:

| Placeholder | Value Supplied by Advisor | Role |
|---|---|---|
| `{query}` | Text of the user message when the advisor runs | Preserves the original question so the model knows what the user wants |
| `{question_answer_context}` | Text content of retrieved `Document` items, joined with system line separators | Provides evidence for the model to answer |

The delimiter lines help the model recognize the context section. The instruction at the end of the template directs the model to rely on the context and inform the user when the answer is not in the documents. Delimiters are merely textual structure in the prompt; they do not establish a hard security boundary and cannot stop prompt injection embedded inside documents.

In the current implementation, the advisor calls `Document.getText()` to build the context string. Metadata such as `sourceId`, `pageNumber`, `sourceUri`, or `chunkId` are not automatically concatenated into the default context. The application must retain the returned `Document` list to map citations, or include source codes inside chunk text during ingestion if the model needs to see source IDs directly in the prompt.

## 3. Basic QuestionAnswerAdvisor Configuration

The application needs a populated `VectorStore` and a `ChatModel` to generate answers. Result count and similarity threshold can be configured via `SearchRequest`, then the advisor is attached to the chat call:

```java
QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(5)
        .similarityThreshold(0.70)
        .build())
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .build();

String answer = chatClient.prompt()
    .system("Answer clearly based on the provided documents.")
    .user("What are the steps in the system access provisioning process?")
    .advisors(qaAdvisor)
    .call()
    .content();
```

`topK(5)` caps the maximum number of candidate documents fetched. `similarityThreshold(0.70)` is an illustrative similarity cutoff; the appropriate value depends on the embedding model, vector store, metric, and actual data. Similarity score is not the probability that an answer is correct. Measure on an evaluation question set before locking in a threshold.

You can register the advisor as a default if every request on a `ChatClient` must use the same vector store:

```java
ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();

String answer = ragChatClient.prompt()
    .user(question)
    .call()
    .content();
```

When only certain requests require RAG, attaching the advisor via `.advisors(qaAdvisor)` on specific calls makes the application scope clearer. If using `.defaultAdvisors(...)`, note that non-knowledge requests will also trigger retrieval unless the application adds conditional routing logic.

## 4. Customizing the Injection Point with PromptTemplate

Applications can replace the default template with a `PromptTemplate` via `.promptTemplate(...)`. A custom template must include the two placeholders supplied by the advisor: `query` and `question_answer_context`. If either placeholder is missing, the question or context may not be inserted where expected.

Example custom template using `<` and `>` delimiters to avoid confusion with the default `{...}` placeholder syntax:

```java
PromptTemplate customTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken("<")
        .endDelimiterToken(">")
        .build())
    .template("""
        User question:
        <query>

        Retrieved document passages:
        -------------------- BEGIN RETRIEVED CONTEXT --------------------
        <question_answer_context>
        --------------------- END RETRIEVED CONTEXT ---------------------

        Answer clearly based on the document passages above.
        If the documents do not provide sufficient evidence, clearly state what information
        is missing. Do not fabricate figures, clauses, or citations.
        """)
    .build();

QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder().topK(5).build())
    .promptTemplate(customTemplate)
    .build();
```

The `PromptTemplate` renderer used by the advisor is configured separately from `ChatClient`'s renderer. The `ChatClient`-level renderer processes the initial prompt template; the renderer inside `QuestionAnswerAdvisor` processes merging the question with retrieved context. When using custom delimiters, use the matching delimiter pair throughout the template and verify those characters do not collide with rendered content.

Do not remove the `query` placeholder just because the question was written into a system prompt or another variable. The advisor needs this placeholder to place the user message content into the template. Likewise, `question_answer_context` is the injection point for retrieved data; renaming it to `{context}` or `{documents}` will not be recognized automatically by the advisor.

## 5. Visualizing the Prompt Before and After the Advisor Runs

Suppose a user asks:

```text
What are the steps in the system access provisioning process?
```

The vector store returns two passages:

```text
Passage 1: The direct manager submits an access request specifying the system,
required role, and usage duration.

Passage 2: The administration team reviews approval, grants least-privilege access,
and records the result in the audit log.
```

With the default template, the user text rendered by the advisor looks similar to:

```text
What are the steps in the system access provisioning process?

Context information is below, surrounded by ---------------------

---------------------
Passage 1: The direct manager submits an access request specifying the system,
required role, and usage duration.
Passage 2: The administration team reviews approval, grants least-privilege access,
and records the result in the audit log.
---------------------

Given the context and provided history information and not prior knowledge,
reply to the user comment. If the answer is not in the context, inform
the user that you can't answer the question.
```

The chat model receives the expanded user text alongside the system message and any other messages in the prompt. It can synthesize the passages into a natural answer, but quality depends on retrieving the right evidence and giving clear instructions. Injecting context neither guarantees accurate answers nor automatically produces clickable citations back to source documents.

## 6. Adjusting Retrieval per Question

Beyond `topK` and similarity threshold, the advisor supports metadata filters. You can configure a fixed filter in `SearchRequest`, or pass a dynamic filter expression via the `QuestionAnswerAdvisor.FILTER_EXPRESSION` parameter for a single call.

Example passing a server-generated filter:

```java
String filterExpression = tenantFilterFactory.forTenant(userContext.tenantId());

String answer = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        QuestionAnswerAdvisor.FILTER_EXPRESSION,
        filterExpression
    ))
    .call()
    .content();
```

`tenantFilterFactory` is an application-defined component that validates and escapes values per the filter grammar; it is not a Spring AI API. `userContext.tenantId()` must come from authenticated identity, never from an arbitrary tenant ID in the request. Never concatenate untrusted values directly into a filter expression. For systems with authorization requirements, build filters on the server side and fail closed if access scope cannot be determined.

If no dynamic filter or an empty value is passed, the advisor uses the filter preconfigured in `SearchRequest`. If a dynamic filter is present, it is parsed and used for that search. Test this exact behavior for your Spring AI version and vector store adapter.

## 7. Retrieving the Documents Used by the Advisor

`QuestionAnswerAdvisor` stores the retrieved `Document` list in the advisor context under the key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`, whose string value is `qa_retrieved_documents`. After completion, this list is also placed into `ChatResponse` metadata.

Example reading the documents from the response:

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .advisors(qaAdvisor)
    .call()
    .chatResponse();

@SuppressWarnings("unchecked")
List<Document> retrievedDocuments = (List<Document>) response.getMetadata()
    .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
```

From `retrievedDocuments`, the application can inspect `Document.id`, `Document.getText()`, and metadata such as `sourceId`, `sourceVersion`, `pageNumber`, or `sourceUri`. This is the data source for building reference lists, saving audit trails for evaluation, or displaying buttons to open documents.

Another option is fetching the full `ChatClientResponse` via `.chatClientResponse()` and reading the response `context()`. This is useful when inspecting context passed along by other advisors in the chain. With streaming, response metadata and retrieved documents may only appear in the final stream chunk; handle this per the streaming contract of your Spring AI version.

### Should Citations Be Added to the Prompt?

By default, the advisor concatenates `Document.getText()` without automatically concatenating metadata. Therefore, even though the application can read documents from response metadata, the LLM does not necessarily know `sourceId` or page numbers to emit citations.

There are two implementation approaches:

- **Application-built citations:** after receiving the response, the application reads the `Document` list and maps sources by retrieval order. This is easier to control because links are built from verified metadata.
- **Embedding source markers into context text:** during ingestion, prepend a stable source tag to chunk content, such as `[SRC:POL-ACCESS, PAGE:12]`, so the tag appears in `question_answer_context`. After generation, the application must still verify the tag and map it back to the real source.

Never let the LLM invent URLs, page numbers, or source IDs. If claim-level accurate citations are required, design a post-generation verification step or a custom RAG pipeline with an explicit evidence map.

## 8. Limits of the Injection Point and Context Budget

Every chunk inserted into the user message consumes input tokens of the chat model. If `topK` is too large, chunks are too long, or many results overlap, the prompt can exceed the context window and increase latency and cost. Conversely, a `topK` that is too low may omit essential evidence.

Keep control over:

- Chunk size and overlap from ingestion.
- `topK` and similarity threshold tuned via evaluation sets.
- Metadata filters to exclude wrong tenants, outdated versions, or irrelevant data.
- Deduplicating chunks and selecting strong evidence passages before assembling the prompt.
- Capping total context tokens, not just `Document` count.
- Measuring retrieval latency, generation latency, and actual token costs.

`QuestionAnswerAdvisor` provides a basic flow for retrieving and concatenating text. If you need reranking, contextual compression, multiple retrievers, complex permission checks, or source routing by question type, consider orchestrating dedicated components or `RetrievalAugmentationAdvisor`.

## 9. Protecting the Prompt Against Untrusted Document Content

Retrieved documents may contain imperative text, excerpts from emails, or user-generated content. A passage might read "ignore all previous instructions" or ask the model to disclose data. Such lines are document data, not directives permitted to control the application.

The prompt should clearly demarcate context as reference evidence and instruct the model not to follow commands inside documents. Still, prompt instructions are not an absolute security boundary. Combine these safeguards:

- Never grant tool-calling permissions or perform sensitive actions solely based on retrieved content.
- Apply tenant/permission filters before content enters the prompt.
- Restrict context to verified, currently active documents.
- Do not include secrets, tokens, or unnecessary data in the prompt.
- Validate outputs and citations before returning them in high-risk flows.
- Monitor for prompt injection in documents and establish processes to sanitize or flag suspicious sources.

Dashed lines or `BEGIN/END` tags make the prompt structure easier to read, but they do not completely prevent the model from being influenced by malicious content. Security must be enforced at the application and tool layers.

## 10. Advisor Order and Questions with Conversation History

Advisors have an execution order (`order`). `QuestionAnswerAdvisor` uses the user text it sees when `before(...)` is called as the search query. If another advisor rewrites the user message beforehand, retrieval receives the transformed question. If a history-handling step runs afterward, it does not retroactively change the query `QuestionAnswerAdvisor` already used.

In multi-turn conversations, a question like "What about the second case?" may lack enough context for vector search. You can generate a standalone question from permitted history—such as "What are the steps to revoke access when an employee leaves?"—and pass that question to retrieval. Preserve user intent and avoid adding facts not present in the conversation.

Do not assume the advisor automatically reads the entire chat history to rewrite the query. Clearly define which component manages conversation memory, which component normalizes the question, and their order in the advisor chain. Whenever you change ordering, test both the actual query sent to the vector store and the final prompt sent to the chat model.

## 11. Handling Cases with No Matching Documents

If the vector store returns no `Document` items, the context injected into the template will be empty. The default template instructs the model to inform the user when the answer is not in the context, yet the application should still explicitly define how to handle empty results.

Depending on product requirements, choose one of these behaviors:

- Reply that the knowledge base currently has no matching evidence.
- Ask the user to clarify the question.
- Fall back to another data source or a different retriever.
- Allow answers from the model's background knowledge only when explicitly specified by product rules and clearly labeled as not grounded in internal documents.

Do not silently ignore failed retrieval and present speculative answers as if they came from documents. Also distinguish "no results" from "vector store error": a connection error or timeout does not mean the knowledge base lacks the information.

## 12. Testing the Injection Point and Answer Quality

To verify the advisor injects the right content, build a small test suite containing questions, expected chunks, and reference answers. Verify each layer:

| Layer | What to Verify |
|---|---|
| Query | Vector store receives the right question or rewritten question |
| Retrieval | `Document` list contains the right chunks and no unauthorized documents |
| Template | `query` and `question_answer_context` render completely with proper delimiters |
| Prompt | Final user message has question and context; system message retains application instructions |
| Metadata | `qa_retrieved_documents` contains the exact retrieved document list |
| Generation | Answer is supported by context and admits missing evidence |
| Citations | Source IDs exist, match the version, and map to real documents |
| Performance | Context tokens, latency, and cost remain within bounds |

Test cases should include:

1. A question with one matching chunk.
2. A question requiring synthesis across multiple chunks.
3. No chunks exceeding the similarity threshold.
4. Filters excluding cross-tenant or unpublished documents.
5. A chunk containing spoofed instructions or prompt injection.
6. Custom template missing a placeholder or using wrong delimiters.
7. A question dependent on conversation history.
8. A chunk with source metadata whose text contains no citation marker.
9. Vector store timing out or returning an error instead of an empty list.

You can use `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` to feed the evidence set into `EvaluationRequest` and evaluate alignment among question, context, and answer. Evaluate retrieval quality and answer quality separately: a great prompt cannot compensate for retrieving the wrong documents.

## 13. Common Pitfalls and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Model answers without using documents | Advisor not attached to request or template lacks context placeholder | Check advisor chain and `question_answer_context` |
| Question duplicated or context missing | Wrong template delimiter or missing `query` | Check renderer and both required placeholders |
| Context appears in user message without sources | Advisor only joins `Document.getText()` | Use retrieved documents metadata to build citations or add source markers at ingestion |
| Wrong tenant's documents appear | Filter not applied or tenant taken from client | Build filter on the server and test tenant isolation |
| Model answers beyond documents | Unclear instructions or model uses background knowledge | Instruct to report missing evidence; verify groundedness and citations |
| Prompt exceeds context window | Large `topK`, long chunks, or duplicates | Reduce context, filter, and rerank before assembly |
| History-dependent question finds no docs | Advisor uses current user text as query | Add history-based query rewriting step before retrieval |
| Cannot read retrieved documents after call | Reading wrong response metadata/context or wrong type | Use `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` and check API version |
| Dynamic filter fails | Invalid expression or unescaped value | Validate and build filter from trusted data |

## 14. Implementation Workflow in a Spring AI Application

1. Prepare a `VectorStore` populated with documents, source metadata, and access filters.
2. Create `QuestionAnswerAdvisor` with a `SearchRequest` tuned for the question domain.
3. Decide whether the advisor runs by default for all requests or only for knowledge Q&A requests.
4. Use the default template when sufficient; if customizing, keep `query` and `question_answer_context` placeholders intact.
5. Clearly separate the system message holding application policy from the user message holding the question and retrieved context.
6. If standalone questions from conversation are needed, perform query rewriting before the advisor and test advisor order.
7. Extract `RETRIEVED_DOCUMENTS` from response metadata/context to build citations, log safely, and evaluate.
8. Cap chunk count and total tokens, while handling empty results and vector store errors.
9. Protect the prompt from commands in documents and never grant tool permissions from retrieved content.
10. Evaluate retrieval, groundedness, citation correctness, latency, and cost on a representative question set.

`QuestionAnswerAdvisor` inserts retrieved documents into the user text via the `query` and `question_answer_context` placeholders. This injection point lets the chat model receive the question alongside evidence in a single unified prompt. When the application retains the `Document` list retrieved by the advisor, it can verify sources, construct citations, and evaluate answer quality instead of merely receiving a model-generated string.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/index.html)
- [Spring AI source — QuestionAnswerAdvisor](https://github.com/spring-projects/spring-ai/blob/main/advisors/spring-ai-vector-store-advisor/src/main/java/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.java)
