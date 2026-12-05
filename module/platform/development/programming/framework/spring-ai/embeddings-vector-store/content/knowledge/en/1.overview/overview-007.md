# Role of Vector Retrieval in RAG and Its Boundary with Answer Generation

In a RAG (Retrieval-Augmented Generation) application, vector retrieval is responsible for finding document passages relevant to the current question. The retrieval output is placed into the context of a large language model (LLM), which then generates the answer. These two steps work together but solve two distinct problems: **retrieval finds evidence**, while **generation interprets evidence to answer**.

In Spring AI, `EmbeddingModel` and `VectorStore` support representing and searching data semantically. They do not decide the final answer on their own. Understanding this boundary clearly makes a RAG pipeline easier to test, observe, and optimize.

## 1. Why Does RAG Need a Retrieval Step?

An LLM possesses knowledge learned during training, yet that knowledge may lack an enterprise's internal data, recently updated documents, or business state at the moment the user asks a question. Simply sending the question directly to the LLM asks the model to answer from its pre-existing knowledge.

RAG injects external data at query time. The application finds potentially relevant document passages, assembles them into the prompt, and instructs the LLM to use that context to answer. Thus, answers can be grounded in documents managed by the application rather than relying solely on the model's parametric knowledge.

A RAG pipeline typically has two separate flows:

- **Data preparation flow (ingestion):** obtain documents, extract content, split into chunks, generate embeddings, and store vectors along with metadata in a vector store.
- **Question handling flow (query-time):** receive the question, search for relevant chunks, build context, invoke the LLM, and return the answer.

```mermaid
flowchart TB
    subgraph INGEST[Data preparation]
        A[Source documents] --> B[Extract and clean]
        B --> C[Split into chunks]
        C --> D[EmbeddingModel generates vectors]
        D --> E[(VectorStore persists vectors, content, and metadata)]
    end

    subgraph QUERY[Querying and answer generation]
        Q[User question] --> QE[Embed question]
        QE --> S[VectorStore performs similarity search]
        E -. Indexed data .-> S
        S --> R[List of relevant chunks]
        R --> P[Combine context into prompt]
        Q --> P
        P --> L[LLM generates answer]
        L --> O[Answer]
    end
```

The diagram shows that vector retrieval sits between the question and the prompt-preparation step. It supplies input data to generation; it is not the generation step itself.

## 2. Where Does Vector Retrieval Sit in the RAG Lifecycle?

### 2.1. During Document Indexing

Applications usually do not store an entire long document as a single vector. Content is split into smaller passages (chunks) so each vector represents a portion of content with a relatively focused topic. Each chunk may be accompanied by metadata such as:

- Source document path or identifier.
- Page, heading, or position of the passage within the document.
- Document type, owning department, or update timestamp.
- Tenant ID, data scope, or attributes used for access-control filtering.

`EmbeddingModel` converts the text content of each chunk into a numerical vector. `VectorStore` stores the vector along with the content and metadata needed to retrieve the chunk again. When source content changes, the application needs a strategy to update or delete old vectors so search results do not mix in outdated data.

### 2.2. When a User Asks a Question

The application converts the question into a vector in the same embedding space as the indexed chunks. VectorStore compares the query vector against stored vectors and returns a number of chunks with matching similarity.

For example, a user asks: "Under what circumstances can employees request a refund?". A vector query can locate passages in the refund policy even if the document uses phrasing like "eligibility for reimbursement". Semantic search can recognize closeness in meaning even when words do not match exactly.

The output at this stage is **candidate documents**. The application still needs to inspect metadata, filter out unauthorized results, potentially rerank or combine with keyword search, and only then decide which content goes into the prompt.

### 2.3. During Answer Generation

Once relevant chunks are obtained, the application constructs context from the content and source information. The context along with the question is sent to the LLM. The LLM uses that input to synthesize, explain, or present an answer according to the prompt instructions.

The LLM does not automatically know if a document passage was missed by search results. If retrieval returns wrong, incomplete, or outdated documents, generation may produce poor answers even though the language model itself works properly. Conversely, good retrieval does not guarantee a correct answer if the prompt is ambiguous or the LLM misinterprets the evidence.

## 3. Responsibility Boundaries Across Spring AI Components

| Component | Primary Responsibility | Output or Role | Not Responsible For |
|---|---|---|---|
| `EmbeddingModel` | Convert text into embedding vectors | Vector representing a question or chunk | Storage, search, fact verification, or answer generation |
| `VectorStore` | Store and retrieve vectors with related data | List of `Document`s matching the query | Interpreting documents or generating natural-language answers |
| `Document` | Encapsulate content and metadata of a data unit | Content eligible for context and source details | Ranking knowledge quality or authenticating access permissions |
| `ChatClient` / LLM | Accept prompt and generate response content | Answer following instructions and provided context | Guaranteeing on its own that context is complete or accurately retrieved |

These roles can be wired together through Spring AI abstractions, yet should still be observed and evaluated separately.

### `EmbeddingModel`: Representing Meaning as Vectors

An embedding is a sequence of numbers describing semantic features of text in a vector space. Texts with similar meanings generally have nearby vectors under the metric used by the system. An embedding is not a directly readable summary, answer, or classification label.

Spring AI provides the `EmbeddingModel` abstraction so applications can work with embedding models without tying all logic to a specific provider. In a custom workflow, an application can call `embed` to generate vectors directly. In workflows using `VectorStore`, embedding generation for documents and questions is typically performed by the vector store adapter using the configured `EmbeddingModel`.

Chunk vectors and question vectors must be compatible in representation space. Therefore, use an appropriate and consistent embedding model during both indexing and querying. Changing the embedding model usually entails re-evaluating and re-indexing data; never mix vectors generated from incompatible models within the same index.

### `VectorStore`: Storage and Search

`VectorStore` provides an abstraction to add documents, delete documents, and perform similarity search. An application can switch to another vector storage backend while keeping most business logic at the abstraction level.

A search result is typically represented by `Document` objects. Depending on the backend and integration, the system may also attach a similarity score or distance information. This score reflects closeness according to the index's calculation; it is neither the probability that the document is correct nor the confidence of the final answer.

### `ChatClient` and LLM: Generating Answers from Context

`ChatClient` is the application-side API for sending prompts to a chat model. At the RAG step, the application passes the question along with retrieved document passages into the prompt, accompanied by instructions on how to use sources, how to handle missing evidence, and response formatting.

An LLM can synthesize multiple passages, explain terminology, or phrase a user-friendly response. However, the LLM only sees the data the application places into the context and other prompt instructions. It cannot reliably compensate for a flawed retrieval step or an unindexed source document.

## 4. Illustrating the Workflow with Spring AI

The following example illustrates how to add chunks to a vector store and retrieve documents when a question arrives. The `VectorStore` in the example is assumed to be configured with a suitable backend and corresponding `EmbeddingModel`.

### 4.1. Adding Chunks and Metadata to VectorStore

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexRefundPolicy() {
        Document chunk = new Document(
            "Customers can request a refund within 30 days "
                + "from the payment date if policy conditions are met.",
            Map.of(
                "source", "policies/refund-policy.md",
                "section", "Refund Eligibility",
                "tenantId", "acme"
            )
        );

        vectorStore.add(List.of(chunk));
    }
}
```

Here, `Document` holds the chunk content and metadata. When calling `add`, the VectorStore integration uses its embedding configuration to turn content into vectors and persist them in the backend. Implementation details can vary across adapters, but the goal of this step is to build an index that can be retrieved later.

In real applications, chunks are usually produced by parsers and splitters before calling `add`. Metadata should retain enough information to trace sources and apply filters. Client-supplied metadata should never be treated as the sole basis for granting access permissions.

### 4.2. Finding Chunks Relevant to a Question

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression("tenantId == 'acme'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`topK(5)` bounds the maximum number of results requested by the application. The metadata filter in the example restricts the search to tenant `acme`. Filter syntax and supported operators depend on the abstraction and backend in use. In multi-tenant systems, the application must construct filters from the tenant obtained from the authenticated context, use representation/escaping supported by the backend, and never concatenate arbitrary user input directly into filter expressions.

You can add `similarityThreshold(...)` to discard results below a threshold. An appropriate threshold must be determined using your application's evaluation data. There is no single fixed value that works well across all embedding models, metrics, backends, and question types.

### 4.3. Passing Retrieval Results into Answer Generation

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;

public class RagAnswerService {

    private final KnowledgeRetriever retriever;
    private final ChatClient chatClient;

    public RagAnswerService(
        KnowledgeRetriever retriever,
        ChatClient chatClient
    ) {
        this.retriever = retriever;
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        List<Document> documents = retriever.retrieve(question);

        if (documents.isEmpty()) {
            return "I have not found any relevant documents to answer this question.";
        }

        String context = documents.stream()
            .map(Document::getText)
            .collect(Collectors.joining("\n\n---\n\n"));

        String prompt = """
            Please answer the question based on the provided documents.
            If the documents do not contain sufficient evidence, clearly state what is missing.
            Do not invent policies, figures, or facts not present in the documents.

            Reference documents:
            %s

            Question:
            %s
            """.formatted(context, question);

        return chatClient.prompt()
            .user(prompt)
            .call()
            .content();
    }
}
```

The code clearly shows the handoff point between the two stages: `retriever.retrieve(...)` returns the documents, while `chatClient` receives the assembled context to generate the answer. The example handles the no-results case; a production system might return an "insufficient evidence" status, ask for clarification, or fall back to another search strategy.

Packages and configuration details may vary by Spring AI version and chosen adapter. When integrating into a project, cross-check the API with the version of the dependency in use.

## 5. Interpreting Retrieval Results Correctly

Vector retrieval answers the question: "Which passages appear related to this question given the current embedding representation and search settings?". It does not directly answer the following questions:

- Is the document passage still in effect or has it been superseded?
- Is the content accurate with respect to actual business operations?
- Is the current user authorized to view that document?
- Do the retrieved passages cover all conditions needed to answer?
- Does the LLM's generated answer reason accurately from those passages?

These questions must be addressed through document lifecycle management, authorization checks, metadata filters, business rules, reranking, prompts, and output evaluation. Never interpret similarity scores as "certainty" of an answer. A high-scoring passage can still be out of context, outdated, or insufficient to draw a conclusion.

For example, a question about the "current refund policy" might retrieve a semantically very similar chunk from an old policy version. If the index does not store or filter by effective status, the LLM may mistakenly use the outdated content to answer. The root cause lies in data and retrieval policy; merely instructing the LLM to "answer more accurately" cannot fix a flawed index.

## 6. How Do Retrieval Parameters Affect Generation?

| Retrieval Decision | Impact on Context | Possible Effect on Generation |
|---|---|---|
| Chunk size | Overly large chunks carry extraneous content; overly small chunks can lose context | LLM receives noisy context or misses details needed to connect ideas |
| `topK` | Number of chunks forwarded to downstream processing | Too low may miss evidence; too high can lengthen the prompt and add noise |
| Similarity threshold | Filters out results scoring below the threshold | Too high may produce empty context; too low may include weakly relevant documents |
| Metadata filter | Restricts documents by tenant, type, status, or scope | Incorrect filtering can drop evidence; missing filters can leak out-of-scope data into prompts |
| Reranking or hybrid search | Changes ordering and final result set | Places key evidence in better positions, though quality still needs evaluation |

These choices must be tuned against real data. Increasing `topK` does not always improve answers: adding many irrelevant chunks can make it harder for the LLM to focus on the primary evidence. Likewise, setting a high threshold does not automatically make the system more trustworthy if that threshold leaves many valid questions with zero results.

## 7. Evaluating Retrieval and Generation Separately

Because retrieval and generation have different inputs, outputs, and goals, each step requires its own evaluation suite.

**For retrieval**, you can create a reference question set paired with chunks or documents considered valid evidence. Commonly used metrics include:

- **Recall@K:** out of the top K results, how much of the known relevant evidence the system finds.
- **Precision@K:** the proportion of results in the top K positions that are actually relevant.
- **MRR or nDCG:** evaluates the ranking order of relevant results.
- **Empty-result rate:** proportion of queries returning no documents.
- **Latency and filter correctness:** search latency and accuracy in restricting data scope.

**For generation**, evaluate whether answers accurately address the question, adhere to the documents, cite sources properly, and decline to conclude when evidence is insufficient. You can inspect manually against a rubric, use an evaluation dataset, or combine automated evaluators with human review.

**For the overall RAG application**, also monitor end-to-end resolution rate, end-to-end latency, context token count, and per-query cost. When an answer is wrong, retain enough traces to determine whether the error came from chunking, embedding, filtering, retrieval ranking, prompt assembly, or generation. If you only measure final answer quality, the development team will struggle to identify which component needs fixing.

## 8. Common Design Mistakes

1. **Using different embedding models between indexing and querying.** The two sides can produce incompatible vectors, degrading search results or making them unusable. Manage embedding model versions and plan re-indexing when changing models.
2. **Treating a long document as a single retrieval unit.** A vector for the entire document can blur smaller topics. Choose a suitable chunking strategy and retain metadata to trace back to the source document.
3. **Feeding all search results straight into the prompt.** Results may be duplicated, outdated, or out of scope. Filter, deduplicate, bound context, and consider reranking before generation.
4. **Using similarity scores as correctness probabilities.** Scores depend on model, metric, and backend. Calibrate with an evaluation set instead of interpreting them directly as confidence.
5. **Skipping access control at the retrieval layer.** Searching first and applying loose filtering only at the UI layer can put data into the context that the user is not allowed to see. Tenant scope and permissions must be enforced server-side during retrieval.
6. **Not synchronizing the index with source data.** Modified or revoked documents whose old vectors persist can lead to answers based on invalid information. Define how updates, deletions, and index consistency checks are handled.
7. **Testing only sample answers without testing retrieval.** Some questions may happen to be answered correctly by the LLM even when retrieved documents are wrong. Evaluation suites must verify both the retrieved evidence and the generated answer.

When designing a Spring AI application, treat `EmbeddingModel` as the text representation layer, `VectorStore` as the evidence storage and retrieval layer, and `ChatClient`/LLM as the context-based response generation layer. Clear boundaries allow the development team to swap vector backends, improve search strategies, or change chat models while accurately isolating the impact of each change.
