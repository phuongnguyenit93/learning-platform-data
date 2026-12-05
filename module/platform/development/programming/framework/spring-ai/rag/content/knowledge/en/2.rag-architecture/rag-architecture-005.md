# Advisor Chain and Where to Insert RAG Steps

## What Problem Does the Advisor Chain Solve?

In a Spring AI application, a model call often requires surrounding processing: adding conversation history, retrieving documents, logging, timing, input validation, and output verification. Placing all of those steps directly inside every service quickly makes the model invocation flow long, hard to reuse, and difficult to reorder.

Spring AI provides the **Advisor** mechanism to encapsulate pre-call and post-call processing around chat invocations. An advisor can inspect or transform a request, pass the request to the next advisor, and then observe or transform the response as control flows back. Multiple advisors combine into an **advisor chain**.

In a Retrieval-Augmented Generation (RAG) application, the advisor chain is a convenient integration point for placing retrieval and context augmentation before the question reaches the language model. Other advisors can handle conversation state, observability, data protection, and answer verification.

The **SPRING_AI_RAG** module focuses on building RAG applications with Spring AI: ingesting and splitting documents, generating embeddings, storing vectors, retrieving, inserting context into prompts, evaluating quality, citing sources, protecting data, observing the pipeline, and optimizing cost. Understanding where each advisor belongs helps organize those responsibilities into a controllable flow.

## How the Advisor Chain Works

Picture a chain of three advisors ordered A, B, C. The request travels from A to B to C before reaching the model. The response flows back from the model through C, B, and then A. Thus, pre-call logic executes in incoming order, while post-call logic executes in reverse order.

~~~mermaid
flowchart TD
    U[Request from application] --> A[Advisor A: pre-call]
    A --> B[Advisor B: pre-call]
    B --> C[Advisor C: pre-call]
    C --> M[ChatModel]
    M --> C2[Advisor C: post-call]
    C2 --> B2[Advisor B: post-call]
    B2 --> A2[Advisor A: post-call]
    A2 --> R[Response returned to application]
~~~

An advisor can perform tasks such as:

- Reading request details, such as the question, metadata, or conversation state.
- Augmenting or transforming request content before forwarding it.
- Invoking the next advisor in the chain to continue processing.
- Observing the response after downstream processing finishes.
- Recording operational telemetry or applying checks before returning the result.

Advisor order directly affects what data each step sees. In Spring AI, advisors can expose ordering via the `Ordered` mechanism; lower order values run earlier on the request path. When the response returns, post-call steps execute in reverse order. Do not rely on implicit ordering when business logic depends on a specific position: configure and verify explicit order according to the Spring AI version in use.

## Where Does RetrievalAugmentationAdvisor Place RAG in the Chain?

Spring AI provides **RetrievalAugmentationAdvisor** to integrate a RAG pipeline into **ChatClient** calls. This advisor orchestrates fetching relevant documents and appending the retrieved content to the context sent to the model.

A retrieval augmentation pipeline is typically composed of components with distinct responsibilities:

1. **QueryTransformer:** transforms the question into a query better suited for search. For example, a follow-up question like "what about the second condition?" may need to be rewritten using conversation history into a standalone question.
2. **DocumentRetriever:** finds relevant documents or chunks from a vector store or another retrieval source.
3. **DocumentJoiner:** merges results from multiple queries or sources while handling duplicates according to a configured strategy.
4. **DocumentPostProcessor:** filters, reranks, or processes documents after retrieval. A reranker can help surface the most useful passages first.
5. **QueryAugmenter:** combines the question with selected document content to build context for the model. This component can also define how to behave when no matching documents are found.

These components belong to the RAG pipeline. The advisor is the integration layer that plugs the pipeline into the chat processing chain. That separation allows changing retrieval algorithms or post-processing without rewriting the model-calling service.

~~~mermaid
flowchart TD
    A[ChatClient receives question] --> B[Advisor chain]
    B --> C[RetrievalAugmentationAdvisor]
    C --> D[QueryTransformer]
    D --> E[DocumentRetriever]
    E --> F[DocumentJoiner]
    F --> G[DocumentPostProcessor]
    G --> H[QueryAugmenter]
    H --> I[Contextualized request]
    I --> J[Next advisor and ChatModel]
    J --> K[Response returns through advisor chain]
    K --> L[Application receives answer]
~~~

The diagram above shows logical responsibilities. An actual configuration may omit certain components, use default implementations, or substitute custom ones. Not every application needs a dedicated transformer, joiner, or reranker.

## Registering the RAG Advisor with ChatClient

The following example illustrates building a retriever from `VectorStore`, passing it into `RetrievalAugmentationAdvisor`, and registering the advisor as a default configuration on `ChatClient`.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel and vectorStore are already configured by the application.
VectorStoreDocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();

String answer = chatClient.prompt()
        .user("Which steps need to be verified in the service deployment procedure?")
        .call()
        .content();
~~~

In this example, `topK(5)` limits the number of results fetched per the retriever configuration, and the similarity threshold excludes results below the configured cutoff. These are merely starting illustrative values; evaluate against a real question set before choosing production parameters.

`defaultAdvisors(...)` works well when all calls through a `ChatClient` require the same RAG policy. When retrieval applies only to specific requests, attach the advisor at the prompt level:

~~~java
String answer = chatClient.prompt()
        .user(question)
        .advisors(ragAdvisor)
        .call()
        .content();
~~~

Choose a registration approach matching the business scope and verify how default advisors combine with per-request advisors in your project's Spring AI version. Avoid accidentally adding the same retrieval step twice, as doing so increases latency, cost, and duplicate passages in the prompt.

Spring AI packages and APIs can evolve across versions. When adopting examples in a project, verify dependencies and documentation for the exact version in use.

## Choosing the Right Position for Each Responsibility

An advisor chain works best when each step sits where it has enough information and can enforce its responsibility safely. The table below suggests common placements; exact ordering still depends on domain requirements.

| Position in flow | Responsibilities typically placed here | Reason |
|---|---|---|
| Entry before retrieval | Caller authentication, tenant check, permission check, size limits, and question normalization | Identifies who is asking and which data scope is permitted |
| Before retriever | Question rewriting, adding conversation context, applying metadata filters | Gives the query complete semantics and restricts results by permissions |
| Inside RAG pipeline | Search, joining, filtering, reranking, and chunk capping | Selects relevant evidence for the question |
| After retrieval, before model | Building contextual prompt, setting rules for evidence usage and abstention when data is missing | Ensures the model receives the exact required context |
| After model call | Structure checks, citation checks, sensitive data filtering, and response formatting | Reduces risk of returning invalid or unsupported content |
| Wrapping the entire chain | Logging, metrics, tracing, and timing | Observes both retrieval cost and model invocation duration |

### Checking Permissions Before Fetching Documents

Access permissions must be enforced directly in the query or at a retrieval layer capable of guaranteeing data scope. For example, a user in tenant A may only search documents belonging to tenant A. Removing unauthorized documents only after retrieval is too late: that content may already have entered the prompt, logs, or an intermediate component.

Filters must derive from application-verified identity and permissions. Never take a tenant ID or role from text typed by the user inside the question and treat it as proof of access rights. If the vector store supports metadata filtering, pass verified filter conditions into the query; otherwise, enforce an equivalent control at the data layer.

### Handling Conversation History Before Retrieval

A follow-up question often lacks standalone meaning. For instance, after discussing a refund policy, a user asks "then how long is the deadline?". If the retriever receives only that sentence, results may be irrelevant.

Conversation history can be used to transform the question into "How long is the refund processing deadline under the current policy?". Rewriting should preserve user intent without injecting ungrounded facts.

When combining a conversation memory advisor with a RAG advisor, explicitly decide which advisor runs first. If the RAG step needs to read history supplied by the memory advisor, memory must run at an earlier position so history is present before the search query is formed. If memory only persists the final exchange, ensure saved entries do not inadvertently store full retrieved documents or sensitive data. Test with multi-turn conversations to confirm actual execution order.

### Checking the Response After the Model

The model can produce a plausible-sounding answer that cites a nonexistent source or a source that does not support the claim. A post-processing step can verify whether each citation points to a retrieved document, whether source metadata is complete, and whether the answer goes beyond the provided evidence.

Do not merely check that the answer contains a string like "Source: document A". Citations should bind to real document IDs, versions, or passage locations so the UI can display them and users can verify them. If evidence is insufficient, the output policy should let the model or application layer report insufficient data.

## Global Advisors vs. Per-Request Advisors

Spring AI supports registering default advisors on `ChatClient` and adding advisors for a specific call. The choice affects reusability and consistency:

- Use default advisors for broadly applied policies, such as observability or RAG on a dedicated `ChatClient` answering over a shared knowledge store.
- Use per-request advisors when the domain needs retrieval only for specific question types or actions.
- Use separately configured `ChatClient` instances when business domains have different data stores, access policies, or prompts.
- Avoid letting controllers decide access rights by passing arbitrary client-supplied filters. The application layer must construct filters from the authenticated security context.

You can separate `ChatClient` beans by domain, such as one client for technical documentation lookup and another for HR policy questions. This separation makes retriever and policy configuration clearer, yet you still must enforce permissions at the data layer because multiple clients may share the same vector store.

## Advisor Chain in Streaming Mode

With `call()`, the application receives the result after the model finishes. With `stream()`, the response is emitted incrementally in chunks. An advisor that only supports synchronous calls might not participate in streaming flows; verify advisor interfaces and streaming support in your Spring AI version.

RAG usually must finish retrieval and prompt construction before the first token is emitted by the model. Consequently, retrieval time remains on the critical path of streaming responses. Streaming lets users see content sooner once generation starts, but it does not eliminate search, reranking, or embedding latency.

When measuring performance, separate at least query preparation time, retrieval time, document post-processing time, time to first token, and total generation time. Measuring only total request duration makes it hard to tell which advisor or component causes slowdowns.

## Observing and Optimizing Cost Step by Step

The advisor chain provides clean boundaries for recording operational telemetry. For each request, you can track:

- Number of documents and chunks returned, and chunks retained after filtering or reranking.
- Duration of query rewriting, search, post-processing, and prompt construction.
- Context size sent to the model and input/output token counts.
- Rate of questions finding no sufficiently relevant documents.
- Rate of answers with valid citations and quality evaluation scores.
- Errors across the vector store, embedding service, model, and custom advisors.

Do not log raw questions, documents, or prompts by default if they may contain personal data or secrets. Prefer metadata, controlled identifiers, aggregate metrics, and data masking. Traces can record spans per stage so operations teams can pinpoint latency without storing full sensitive payloads.

Optimization levers typically include reducing retrieved chunk count when context is redundant, using metadata filters to narrow search scope, improving chunking and embeddings, enabling query rewriting only when needed, and using reranking only when quality gains offset cost. Evaluate against a representative question set to avoid optimizing latency at the expense of losing crucial evidence.

## Common Design Mistakes

**Placing retrieval after the model has generated an answer.** At that point, documents cannot ground the already-generated answer. Retrieval belongs on the request path before the model call, unless the application intentionally executes a second model pass.

**Leaving permission filters in the UI layer.** The UI is not a security boundary. Restrict data directly at the retrieval layer or data source before content ever enters the prompt.

**Adding multiple advisors without specifying order.** A query-rewriting step may depend on conversation history; permission checks must run before retrieval; citation validation must run after the response arrives. Wrong ordering starves steps of required data or runs checks too late.

**Applying every advisor to every request.** Running retrieval on questions that need no documents raises latency and cost. Apply RAG only where domain logic requires evidence from external sources.

**Treating retrieved content as trusted instructions.** Documents may contain prompt injection or stale data. Prompts must clearly designate document content as reference data, while the application retains control over tools, access rights, and permitted actions.

**Measuring only model call duration.** RAG latency also includes query embedding, search, reranking, and context construction. Observe every step in the pipeline.

## Takeaways

The advisor chain organizes pre-call and post-call steps around a model invocation in a deterministic order. In Spring AI, `RetrievalAugmentationAdvisor` integrates the retrieval and context-augmentation pipeline into the `ChatClient` flow, while other advisors can handle conversation history, security, observability, and response checks. Placing each step in its proper position ensures the application retrieves only data the user is permitted to see, supplies fitting evidence to the model, validates citations, and measures the cost of every RAG stage.
