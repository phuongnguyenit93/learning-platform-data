# When RAG Fits and When Structured Data Queries Work Better

In an application powered by a Large Language Model (LLM), a common question is whether to retrieve information using Retrieval-Augmented Generation (RAG) or directly query databases and business APIs. Choosing the right approach keeps answers grounded, up to date, controllable, and cost-effective. Choosing poorly can slow down search, produce inaccurate answers, or force the LLM to perform calculations that a database handles far better.

Within the scope of **SPRING_AI_RAG**, we build RAG applications with Spring AI: ingesting and splitting documents, generating embeddings, storing vectors, retrieving relevant passages, and injecting them into the LLM's context. This workflow is particularly effective when knowledge resides in documents and users phrase questions in varied ways. However, RAG is only one way of supplying context. For structured data, SQL queries or business API calls are usually the more direct and reliable path.

## 1. Distinguishing the Two Data Retrieval Approaches

### RAG: Finding Semantically Relevant Content Passages

RAG typically starts with a collection of documents such as policies, user guides, contracts, technical specifications, meeting notes, or internal articles. During the data preparation stage, the application reads documents, normalizes content, splits them into chunks, generates vector embeddings, and stores vectors alongside metadata in a vector store.

When a question arrives, the application converts the question into an embedding, searches for semantically close passages, applies metadata filters, and selects appropriate chunks. Those retrieved chunks become context for the LLM to draft an answer. The flow can be visualized as follows:

```mermaid
flowchart TD
    A[Document repository] --> B[Read and normalize]
    B --> C[Split into chunks and attach metadata]
    C --> D[Generate embeddings]
    D --> E[(Vector store)]
    Q[User question] --> QE[Embed question]
    QE --> R[Retrieve and filter results]
    E --> R
    R --> X[Inject context into prompt]
    Q --> X
    X --> L[LLM generates answer]
    L --> O[Answer and reference sources]
```

RAG does not look up a record by primary key, nor does it automatically guarantee that retrieved content is the most recent. It finds passages ranked by semantic representation similarity, then relies on the LLM to synthesize them. Quality depends on source documents, chunking strategy, embeddings, retrieval strategy, metadata, prompts, and the model's adherence to sources.

### Structured Data Queries: Fetching Exact Values by Condition

Structured data is typically organized into tables, columns, relationships, keys, and explicit data types—for example: orders, customers, inventory, transactions, scores, processing statuses, or metrics. Applications can use SQL, repositories, domain services, or APIs to filter, join, sort, paginate, and aggregate.

For instance, the question “How many orders remain unshipped this month?” requires a count over order data. An explicit conditional query is far better suited than embedding order descriptions into vectors and searching for semantically close passages:

```sql
SELECT COUNT(*) AS pending_orders
FROM orders
WHERE status IN ('CONFIRMED', 'PROCESSING')
  AND created_at >= :month_start
  AND created_at < :next_month_start;
```

The application can pass the `pending_orders` result into a natural-language answer. The LLM can explain the result, while the database performs the count. This preserves data-type semantics, filter conditions, access permissions, and business rules.

## 2. When Should You Choose RAG?

RAG fits when a question requires understanding or synthesizing document content, especially when users do not know exact field names, record IDs, or keywords used in the documents.

- **Knowledge resides primarily in text:** policies, procedures, user guides, technical specs, FAQs, contracts, or reports.
- **Flexible phrasing:** users may ask “What should I do when my account is locked?” even if the document is titled “Access Recovery Procedure.” Semantic search bridges these different phrasings.
- **Answers require synthesizing multiple sources:** comparing sections across several documents, explaining a procedure, or summarizing related points.
- **Answers require supporting evidence:** the system can return excerpts, document names, versions, pages, or links for reader verification.
- **Data lacks a stable relational model:** content varies in format, is semi-structured, or is stored across multiple file types.

For example, an employee asks: “What steps should I take if I lose my authentication device while on a business trip?”. The answer may combine lost-device reporting procedures, authentication policies, and support-contact instructions. This is a search-and-synthesis task well suited to RAG—provided the document repository is current and the user is authorized to read those sources.

RAG is also valuable when building a Q&A interface over a large knowledge base without pre-designing a dedicated query for every possible phrasing. Even so, keep source info and metadata attached to each chunk so the system can filter by scope, version, owning unit, or data classification level.

## 3. When Are Structured Data Queries More Effective?

Favor SQL queries, repositories, or business APIs when a question requires exact values from data with an explicit schema and clear rules.

- **Looking up a specific entity:** finding an order by code, a profile by ID, or the status of a request.
- **Filtering and pagination:** fetching records matching date, status, region, or assignee conditions.
- **Calculation and aggregation:** counting, summing, averaging, grouping by month, comparing ratios, or ranking.
- **Requiring live data:** balances, prices, inventory, transaction statuses, or appointments that must reflect real-time state at query time.
- **Ensuring business consistency:** validating ownership, state transitions, transaction limits, or preconditions before executing an action.
- **Requiring exact condition control:** “from date A to before date B,” “quantity greater than 10,” or “status equals APPROVED” have unambiguous semantics in structured queries.

For example, the question “How many units of Product A are left in the Hanoi warehouse?” should be handled via an inventory query or a warehouse management system API. A vector store may hold product descriptions, yet should never serve as the source of truth for live stock counts.

Similarly, if a user requests “list the top 20 overdue invoices with the largest amounts,” the database should filter, sort, and limit the results. The LLM only needs to turn those results into a readable explanation if needed.

## 4. Comparison Table for Choosing an Approach

| Criterion | RAG | Structured Data Query |
|---|---|---|
| Suitable source | Documents, prose, semi-structured content | Tables, relations, APIs, and schema-defined data |
| Search mechanism | Semantic similarity, keywords, metadata filters | Conditions, joins, keys, indexes, and query expressions |
| Typical question | “What steps are in the incident-handling procedure?” | “How many incidents are currently open?” |
| Expected accuracy | Depends on retrieval and synthesis quality | Deterministic according to query logic and source data |
| Data freshness | Depends on sync, re-indexing, or vector updates | Can read live state from transactional sources |
| Numerical calculations | Not a strength; prone to omissions or guessing | Well suited for math, aggregation, and sorting |
| Evidence | Document passages and source metadata | Records, identifiers, query outputs, and read timestamp |
| Primary costs | Embeddings, vector storage, retrieval, and LLM tokens | Query execution, indexes, database resources, and business logic |

Neither method wins in every scenario. The most important criterion is the nature of the information needed: content requiring interpretation versus values requiring computation and verification.

## 5. Combining RAG and Structured Queries

Many real-world applications require both. For example, a sales support assistant may need to look up live stock and current pricing while also explaining the return policy. A product API provides prices and quantities; RAG retrieves policy clauses; the LLM combines both sources into a single answer.

```mermaid
flowchart TD
    U[Question] --> I[Analyze intent and entities]
    I --> D{Type of info needed?}
    D -->|Metrics or status| S[SQL or business API]
    D -->|Document content| R[RAG: retrieve documents]
    D -->|Both needed| H[Run query and RAG]
    S --> C[Check permissions and normalize results]
    R --> C
    H --> C
    C --> G[LLM synthesizes from context]
    G --> A[Answer with sources]
```

A controllable implementation pattern is to predefine intent groups and allowed tools:

1. Questions about policies, guides, or document explanations route to the RAG pipeline.
2. Questions about counts, statuses, timestamps, or specific records route to predefined queries or business APIs.
3. Questions needing both explanations and numbers invoke both sources, then clearly label the origin of each piece of data.
4. If intent cannot be determined or no sufficiently reliable source exists, the system asks for clarification or states clearly that matching data is unavailable.

In a Spring AI application, components can be organized by responsibility: `ChatClient` orchestrates model interactions; `EmbeddingModel` generates vectors; `VectorStore` stores and searches documents; readers and splitters prepare documents; and Spring repositories or services manage business data queries. An advisor or retrieval orchestrator can inject RAG results into model requests. Business queries should pass through services with explicit contracts and permission checks before returning results.

Never allow the model to freely generate and execute arbitrary SQL statements against a live database. If using a model to translate questions into queries, restrict allowed schemas and operations, validate syntax and parameters, enforce user-level permissions, cap execution time and row counts, and log queries for auditing. For critical business operations, parameterized template queries or strongly typed APIs are far easier to govern.

## 6. Example: Choosing the Method by Question

| Question | Suitable Approach | Reason |
|---|---|---|
| “Under what conditions does the refund policy apply?” | RAG | Requires finding and interpreting policy clauses in documents |
| “What is the status of order DH1024?” | API or SQL | Looks up a single record by exact identifier |
| “What was the monthly total revenue last quarter?” | SQL or analytics service | Requires date filtering and numeric aggregation |
| “Compare the incident-handling process across two guide versions” | RAG | Requires locating and comparing content across multiple documents |
| “Can I exchange this product, and has the order shipped yet?” | Combined | Exchange policy sits in documents; shipping status sits in the order system |
| “Why did inventory stock just drop?” | Combined, possibly needing business audit | API provides quantities and movement history; documents explain rules if needed |

A single question may contain multiple intents. For example, “Am I eligible for a refund on this order?” requires checking the policy via RAG, while also querying the status, delivery timestamp, and payment history of that specific order via an API. The final answer should only draw a conclusion once all required facts have been gathered.

## 7. Factors to Check Before Deciding

### Source Quality and Freshness

For RAG, identify who owns each document, which documents remain in effect, how versions are distinguished, and how expired content is removed. Syncing new documents without retiring old versions can cause the system to retrieve contradictory policies. For structured data, identify authoritative sources, read latency, and when a result is considered valid.

### Access Permissions and Data Protection

Permissions must be enforced before data enters the model's context. For RAG, metadata can support filtering by tenant, group, document, or classification; however, filters must be constructed from server-authenticated identity and permissions. Never let users pass arbitrary filter criteria and treat that as access control. For SQL and APIs, services must check permissions per resource and per action. Never use RAG results to bypass source-system access controls.

### Citations and Verifiability

When answering from RAG, preserve document IDs, versions, titles, and passage locations to support citations. When answering from business queries, record the source system name, query timestamp, and data scope. The LLM should distinguish retrieved facts from inferred explanations; if evidence is not strong enough, state the limitation clearly rather than filling in details.

### Latency and Cost

RAG typically involves question embedding, retrieval, optional reranking, and calling the LLM with selected chunks. Overly long chunks inflate token counts; overly short chunks lose context. Structured queries can be faster and cheaper for quantitative data, though unindexed or unbounded queries can also create heavy load. Measure end-to-end latency, token counts, embedding and LLM costs, query durations, and follow-up clarification rates.

### Observability and Evaluation

For the RAG pipeline, log ingestion steps, chunk counts, embedding failures, retrieval duration, selected source IDs, relevance scores, and answer-generation outcomes. Avoid logging verbatim sensitive content unnecessarily. Separately evaluate retrieval quality (whether the right sources were found) and answer quality (faithfulness to sources, completeness, accuracy, and citations).

For structured queries, track query types, execution time, returned row counts, errors, and data sources. Build a test question set spanning quantitative questions, document questions, and hybrid questions to confirm the router selects the right approach. Compare outputs against ground-truth data or expert-verified answers.

## 8. Decision Workflow in a Project

When taking on a new Q&A requirement, work through these steps in order:

1. **Identify what the user needs to know:** does the user need an explanation, a record, a number, a status, or a combination?
2. **Identify the authoritative source:** does the content live in documents, a database, an API, or multiple sources? Which source takes precedence if information conflicts?
3. **Determine freshness and precision requirements:** are real-time state, exact calculations, or change history required?
4. **Choose the retrieval method:** RAG for semantically searchable content; structured queries for schema-defined data; a combination when the question requires both.
5. **Enforce permissions and bounds:** authenticate users, filter data scope, cap results, and protect sensitive info before calling the LLM.
6. **Include evidence in the answer:** preserve sources, timestamps, and sufficient context for verification; never ask the model to guess missing data.
7. **Measure and refine:** evaluate quality, latency, cost, and routing errors on realistic question sets.

A useful rule of thumb: if the answer can be determined by a clear query over structured data, let the data system execute that query. If the answer requires discovering and synthesizing content in documents, use RAG. If the user needs both, fetch each piece from its proper source first, and only then use the LLM to articulate the combined result.

## 9. Self-Check

1. Why should questions about current inventory levels normally call an API or query a database instead of using vector search?
2. Which sources must be combined for a question asking both for a policy explanation and an order status check?
3. Why can metadata filtering in RAG never replace server-side authentication and authorization?
4. When evaluating a RAG application, why must retrieval quality be measured separately from final answer quality?

If you can answer the questions above, you have a solid foundation for choosing the right data-retrieval method for each requirement and designing a Spring AI RAG application that integrates safely with business data services.
