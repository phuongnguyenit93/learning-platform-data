# Comparing RAG with Long Prompts, Fine-Tuning, Conversation Memory, and Tool Calling

In an application powered by a Large Language Model (LLM), supplying additional information to inform answers can be done in several ways. You can insert documents into the prompt, train the model further, store conversation history, call external APIs, or build a Retrieval-Augmented Generation (RAG) pipeline.

These approaches address different needs. RAG focuses on finding relevant evidence from external data sources and placing that evidence into context so the LLM can generate an answer. In Spring AI, an application can combine abstractions such as `Document`, `EmbeddingModel`, `VectorStore`, and `ChatClient` to build document ingestion, retrieval, and answer generation flows.

This lesson belongs to the **Orientation** chapter of the **SPRING_AI_RAG** module. This module teaches how to build Retrieval-Augmented Generation applications with Spring AI, from ingesting and splitting documents, embeddings, vector stores, retrieval, and context augmentation for models to evaluating answer quality, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish the purpose and mechanics of RAG, long prompts, fine-tuning, conversation memory, and tool calling.
- Choose an approach suited to the data type, update frequency, and behavior the application requires.
- Recognize when to combine multiple approaches within the same Spring AI application.
- Evaluate trade-offs in accuracy, data freshness, cost, latency, security, and verifiability.

## 1. Starting from the Application's Needs

A pre-trained LLM can understand language and generate responses, yet real-world applications typically need specific additional capabilities:

| Need | Example Question | What the Application Needs |
|---|---|---|
| Supplying knowledge outside the model | “What does the current refund process require?” | Find authoritative documents and inject relevant passages into context |
| Holding instructions or small data in a single call | “Respond in English, following this JSON template” | Place necessary instructions and content directly into the prompt |
| Changing how the model behaves | “Always classify requests using this domain label taxonomy” | Shape behavior or output formatting consistently |
| Maintaining continuity across chat turns | “Let's continue with the plan we just agreed on” | Store and retrieve conversation state or prior details |
| Fetching live data or executing actions | “Check this order” or “Create a leave request” | Call APIs or tools authorized to access business systems |

These five needs are often lumped together as “adding context for AI.” However, their data sources, data-fetch timing, and system impacts differ. Identifying the exact need before selecting a technique prevents building a complex pipeline for a problem that only needs a short prompt, or using a prompt to handle large, constantly changing data.

## 2. How Does RAG Work?

RAG combines two stages. The data preparation stage runs when documents are ingested or updated. The query stage runs when a user asks a question.

**Data preparation stage (indexing):**

1. Read data from PDFs, Word files, HTML, databases, or other appropriate sources.
2. Normalize content and convert it into `Document` objects.
3. Split documents into smaller chunks with appropriate size and overlap.
4. Generate an embedding for each chunk to represent its semantics as a vector.
5. Store the vectors, content, and metadata in a vector store.

**Query stage (retrieval and generation):**

1. Receive the question; optionally normalize or rewrite it if needed.
2. Search for relevant chunks in the vector store, often combining metadata filters or keyword search.
3. Optionally rerank results to select stronger evidence.
4. Assemble selected chunks into the prompt alongside the question and response instructions.
5. Invoke the LLM and return the result; the application may attach citations pointing to source documents, pages, or passages.

```mermaid
flowchart TD
    A[PDF, HTML, business data] --> B[Read and normalize]
    B --> C[Split into Document chunks]
    C --> D[Generate embeddings]
    D --> E[(Vector store)]
    Q[User question] --> R[Normalize question]
    R --> S[Retrieve and enforce access filters]
    E --> S
    S --> T[Select or rerank chunks]
    T --> P[Assemble prompt and evidence]
    Q --> P
    P --> L[LLM]
    L --> O[Answer and reference sources]
```

RAG does not automatically make answers correct. Quality depends on source documents, chunking strategy, embeddings, search strategy, access-control filters, number of retrieved chunks, and how the LLM uses evidence. If retrieval is wrong or incomplete, the model can still produce a wrong answer despite a well-written prompt.

In Spring AI, `Document` typically carries content and metadata; `EmbeddingModel` generates vector representations; `VectorStore` provides storage and search operations; and `ChatClient` orchestrates model calls. You can connect retrieval to the chat step using a RAG advisor appropriate for your Spring AI version, or orchestrate search and context assembly explicitly. Configuration details depend on the version and vector store implementation.

## 3. Quick Comparison of the Five Approaches

| Approach | Core Mechanism | Data or Signal Used | Best Suited When | Limitations to Keep in Mind |
|---|---|---|---|---|
| **RAG** | Retrieves evidence at runtime and injects it into the prompt | Indexed documents, records, or external knowledge | Large knowledge bases, frequent updates, and citation requirements | Depends on retrieval quality; requires operating a pipeline and data store |
| **Long prompt** | Inserts instructions and content directly into the context window | Content provided by the application or user for the current call | Small, stable, rarely changing context or explicit instructions | Costs tokens on every call; context limit; hard to locate exact sections in large documents |
| **Fine-tuning** | Performs additional training to adjust model parameters | Input/output example pairs, curated training datasets | Shaping specialized style, structure, or behavioral patterns | Costly to prepare and evaluate; inflexible for updating factual knowledge |
| **Conversation memory** | Stores and re-injects information from previous interactions | History, summaries, preferences, or session state | Maintaining context and continuity across multiple chat turns | May store stale or sensitive data; requires lifecycle and access-control policies |
| **Tool calling** | LLM asks the application to invoke a declared function or API | Live data from systems or tool execution outputs | Querying current state or executing actions | Requires controls over permissions, parameters, errors, side effects, and confirmations |

You can remember the differences by the question each technique answers:

- **RAG:** Within the application's knowledge sources, what evidence is relevant to this question?
- **Long prompt:** What instructions or content do I need to supply directly in this specific call?
- **Fine-tuning:** What response pattern do I want the model to learn consistently?
- **Conversation memory:** Which details from earlier interactions need to be retained?
- **Tool calling:** Which data must an external system supply or which action must it execute?

## 4. RAG and Long Prompts

With a long prompt, the application sends documents or large blocks of content directly into the model's context window. This approach is simple because no indexing or retrieval step is needed. It fits when content is short, known upfront, and acceptable to send on every request.

For example, a feedback classification application might send a one-page guideline and ask the model to return one of five labels. That content is stable, small enough, and acts like instructions. Using a vector store in that case would add complexity without clear benefit.

As document volume grows, stuffing all content into the prompt introduces problems:

- **Token cost:** Content is re-sent across many calls, including parts irrelevant to the question.
- **Context limits:** Combined instructions, history, documents, and question can exceed input limits.
- **Attention focus:** Large volumes of content make isolating the right evidence harder; the model may overlook details buried in the middle of the context.
- **Updates and authorization:** The application must manually select the latest content and ensure each user only receives documents they are permitted to view.
- **Source traceability:** Sending a single merged text block makes pinpointing which passage supports an answer harder.

RAG handles scale by retrieving a relevant subset rather than sending the entire data store. Even so, RAG incurs costs for indexing, vector storage, querying, and potentially reranking. For very small content sets, direct prompting can be cheaper and simpler to operate.

**Selection rule:** Use prompts for instructions and small, strictly bounded content. Use RAG when searching across a large knowledge base, frequently changing data, or when answers must link to specific sources.

## 5. RAG and Fine-Tuning

Fine-tuning is the process of additional training on a curated dataset to adjust a model's parameters. The goal is typically to make the model respond more consistently in a particular style, structure, classification scheme, or task pattern.

For example, an enterprise may need a model to classify support tickets according to an internal taxonomy and return JSON adhering to a consistent schema. If plenty of high-quality examples are available, fine-tuning can help the model learn that behavioral pattern.

RAG and fine-tuning differ in where information enters the system:

- RAG fetches relevant content from external sources at query time. When documents are updated and re-indexed, answers can incorporate the new content without retraining the model.
- Fine-tuning alters how the model responds through training. It is not a reliable mechanism for looking up a newly changed policy, current product pricing, or a specific transaction status.

Do not treat fine-tuning as a database. Knowledge absorbed through training carries no guarantee that the model will recall exact figures, clauses, or document versions. When an answer must be proven against an authoritative document, RAG paired with citations is far more suitable.

The two techniques can complement each other. Fine-tuning helps the model adhere to organizational classification or formatting conventions; RAG supplies the latest policies, procedures, and facts for answering. When combining them, evaluate formatting compliance and evidence faithfulness separately, since improving one does not automatically improve the other.

**Selection rule:** Use RAG to supply changeable, retrievable knowledge. Consider fine-tuning when you have sufficient representative training data and need consistent recurring behavior that standard prompting does not reliably achieve.

## 6. RAG and Conversation Memory

Conversation memory stores information needed for an application to continue an interaction across multiple turns or sessions. Data can include chat history, summaries, stated user goals, prior selections, or the state of an ongoing workflow.

For example, a user says: “I am preparing to deploy the service to the staging environment.” On the next turn, they ask: “What is the next step?”. Memory can preserve the deployment goal and completed steps so the next answer continues in the right context.

RAG typically retrieves knowledge managed by the application, such as technical docs or policies. Conversation memory retrieves details about a specific interaction. A system may share underlying storage technology—even using embeddings and a vector store for both—but must keep them distinct by data source, access scope, retention period, and intended purpose.

| Criterion | RAG over Knowledge Base | Conversation Memory |
|---|---|---|
| Source | Documents or business data managed by the organization | User or session interactions and state |
| Purpose | Answer based on relevant knowledge | Maintain continuity and personalization |
| Scope | By tenant, group, role, or document access permissions | By user, session, or conversation |
| Lifecycle | Governed by document versions and content management policies | Governed by session expiration, history retention, and privacy requirements |
| Citations | Can cite original documents, pages, or records | Typically references earlier interaction content |

Never assume all conversational content should be stored long term. Memory can contain sensitive, outdated, or user-misstated details. Applications must define what gets stored, retention duration, editing or deletion paths, and isolation across users. When pulling memory into a prompt, treat it as data with a defined origin and reliability—not as system instructions.

RAG and memory can work together: memory provides the user's goal or conversational context to interpret the question; RAG searches the document store for evidence. For example, “Does this policy apply to my plan?” can use memory to resolve what “my plan” refers to, then use RAG to look up the effective policy.

**Selection rule:** Use memory when maintaining interaction state. Use RAG when finding evidence in a knowledge base. When combining them, keep access boundaries and data sources strictly separated.

## 7. RAG and Tool Calling

Tool calling allows the model to request that the application execute a declared function with specific arguments. The application validates the request, invokes the corresponding tool or API, and feeds the result back so the model can produce a response.

For example, for “Where is order A123 right now?”, the system can call an order management API to fetch live status. For “Create a leave request from tomorrow through Friday,” the system can call a request-creation API after checking identity, permissions, and business rules.

Both RAG and tool calling can fetch external data, yet their roles generally differ:

- RAG searches for relevant content in an indexed data store, usually returning text passages or records as evidence.
- Tool calling invokes a specific function or API, usually to retrieve structured live state, perform calculations, or execute actions.
- Tool outputs can be placed into the prompt as part of context. Similarly, a system may wrap a retrieval operation as a tool; in that case, distinguish the tool-invocation mechanism from the search strategy executed inside it.

Do not use RAG to simulate a transaction requiring live data. An order record indexed yesterday may not reflect current state. Conversely, you do not necessarily need a custom API for every question spanning thousands of guide pages; RAG is better suited for semantic search across document collections.

Tools can cause side effects. Applications must authenticate callers, check per-resource authorization, validate argument types and value ranges, handle timeouts and failures, guard against repeated calls, and require confirmation for high-impact actions. Never treat a model-proposed tool call as already authorized by the user.

**Selection rule:** Use tool calling to read live state or execute business operations. Use RAG to search and cite knowledge. Combine both when users need both to understand a policy and to carry out an action governed by that policy.

## 8. Selection Example in an Internal Policy Assistant

Suppose you are building an employee assistant for leave policy questions. The system has the following sources and requirements:

1. HR handbooks and leave policies updated across versions.
2. Employees may ask follow-up questions referencing leave plans discussed on an earlier turn.
3. Employees want to know their remaining leave balance based on current data.
4. Employees may request to submit a leave application.
5. Answers must follow a consistent format and cite policy sources.

A sound design can allocate responsibilities as follows:

| Component | How It Is Used |
|---|---|
| RAG | Index handbooks and policies; retrieve relevant clauses; return document IDs, versions, and source locations |
| Prompt | Set assistant role, require evidence-based answers, state clearly when info is missing, and specify output format |
| Conversation memory | Retain the leave plan discussed by the employee if retention policy permits |
| Tool calling | Call HR systems to read remaining leave balance or create a leave request after checking permissions and required confirmation |
| Fine-tuning (if needed) | Shape classification or response formatting when high-quality examples exist and prompting is not consistently sufficient |

When an employee asks “How many leave days do I have left and what is the maximum consecutive leave allowed by policy?”, the system can call a tool to fetch the live balance, use RAG to retrieve the leave-limit clause, and combine both results in the answer. Memory is needed only if the question depends on a plan discussed earlier.

This example shows that an application need not pick only a single technique. Each technique handles its proper share of work; the application orchestrates data and enforces permissions before passing results to the model.

## 9. Organizing the RAG Flow in Spring AI

At the architectural level, implementation can be split into two independent flows.

**Document ingestion flow:**

```text
Document sources
    -> Document reader / parser
    -> Normalize and split content
    -> Attach source and access-control metadata
    -> EmbeddingModel
    -> VectorStore
```

**Question-answering flow:**

```text
Question and conversation context
    -> Authenticate user and data scope
    -> Retrieve from VectorStore (with appropriate filters)
    -> Select / rerank evidence
    -> Assemble prompt with passages and source metadata
    -> ChatClient / LLM
    -> Validate and format answer and citations
```

The example below specifically illustrates the search step using Spring AI abstractions. Configuring `VectorStore`, embeddings, metadata filters, and wiring results into `ChatClient` must be completed according to your application's version and infrastructure:

```java
List<Document> passages = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
```

`topK(5)` is purely illustrative. Selecting too few passages risks missing evidence; selecting too many lengthens the prompt, increases cost, and may introduce noise. Measure on a representative question set to choose an appropriate configuration. For permission-scoped data, apply filters based on server-authenticated identity and permissions before using results; never delegate authorization decisions to the LLM.

When storing each chunk, preserve enough metadata to verify provenance and enforce policy—such as `documentId`, `source`, `page`, `version`, `updatedAt`, `tenantId`, or classification labels. Store only genuinely necessary metadata and avoid writing sensitive information into unprotected logs.

## 10. Evaluating Quality and Operations

Comparing techniques must rely on the same question set and criteria. With RAG, evaluate the retrieval step and the answer-generation step separately, because failures in the two steps have different root causes.

**Retrieval evaluation:**

- `Recall@k`: whether the required evidence appears among the top-k retrieved chunks.
- `Precision@k`: the proportion of top-k chunks that are genuinely relevant.
- `MRR` or `nDCG`: rank position and ordering quality of relevant evidence.
- Coverage across sources, document versions, user groups, and question categories.

**Answer evaluation:**

- Correctness relative to evidence and ground-truth data.
- Faithfulness to retrieved context and relevance in answering the question.
- Completeness, ability to abstain when evidence is lacking, and rate of answers with valid citations.
- Accuracy in citing the exact document, version, and passage supporting each claim.

**System-wide evaluation:**

- Per-step and end-to-end latency, particularly in retrieval, reranking, and model calls.
- Input/output token counts, retrieved chunk counts, and cost per request category.
- Error rates across document readers, embeddings, vector stores, tool APIs, and models.
- Test outcomes for tenant isolation, access permissions, sensitive-data protection, and prompt injection in documents.

For pipeline observability, attach a trace or request ID across every step. Record retrieval settings, document IDs and versions, chunk counts, ranking scores where applicable, processing durations, token counts, and step outcomes. Logs must follow data protection policies; avoid logging full prompts, history, or sensitive document contents without proper justification and safeguards.

Ways to optimize cost and latency include deduplicating documents, re-embedding only changed content, tuning chunk size and `topK` empirically, caching results within proper permission scopes, and applying reranking only when measured gains outweigh cost. Never optimize by slashing chunk counts or dropping access filters without first measuring the impact on quality and security.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Having a vector store means having good RAG | A vector store is just one component. You also need clean data, proper chunking, good retrieval, prompt assembly, and output evaluation |
| RAG guarantees the LLM will not hallucinate | RAG supplies evidence; the model can still misinterpret, overlook, or extrapolate beyond the evidence |
| Fine-tuning enables rapid policy updates | Changing knowledge via training requires data prep, training, and re-evaluation; RAG is generally better for frequently updated documents |
| Conversation memory and the knowledge base are the same | They may share storage technology, yet differ in source, access scope, lifecycle, and purpose |
| Tool calling and RAG are completely interchangeable | Tools invoke operations or APIs; RAG finds evidence in knowledge bases. An application may need both |
| Measuring quality by the final answer alone is enough | Measure retrieval, answer generation, citations, latency, cost, and access controls separately |

## 12. How to Decide

When designing a feature, answer these questions in order:

1. **Is the required information small and known upfront?** If yes, placing it in the prompt may be sufficient.
2. **Must the application search a large or frequently updated knowledge base?** If yes, consider RAG.
3. **Is the primary challenge how the model classifies, writes, or adheres to a consistent format?** Try prompting and evaluation first; consider fine-tuning when quality training data and clear benefits exist.
4. **Does the answer depend on what the user said in earlier turns?** Use conversation memory with controlled scope and retention periods.
5. **Do you need live data or actions in business systems?** Use tool calling with authentication, authorization, and parameter validation.
6. **Does the feature have multiple simultaneous needs?** Combine approaches, but clearly define data sources, orchestration order, and verification per component.

RAG is the right choice when an application must answer from changeable external knowledge, locate exact relevant sections, and trace sources. Prompts, fine-tuning, conversation memory, and tool calling solve different pieces of the puzzle; they can complement RAG inside a unified Spring AI architecture. Final decisions should rest on measured quality, update requirements, access permissions, verifiability, latency, and total operating cost.
