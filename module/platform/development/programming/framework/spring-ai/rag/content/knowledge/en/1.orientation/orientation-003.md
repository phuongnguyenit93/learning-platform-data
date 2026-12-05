# Core Concepts: Document, Chunk, Embedding, Retriever, and Context

In a Retrieval-Augmented Generation (RAG) application, a language model answers questions based on information retrieved from a knowledge base. Spring AI provides components to connect document reading, text splitting, embedding generation, vector storage, and injecting retrieved results into prompts sent to the model.

In the **SPRING_AI_RAG** module, five concepts—document, chunk, embedding, retriever, and context—form the foundation for building that pipeline. They connect to one another while serving distinct responsibilities. Understanding each component's role helps pinpoint whether an error occurs during ingestion, search, or answer generation.

## 1. Looking at the End-to-End RAG Flow

RAG typically consists of two interconnected processing flows:

- **Knowledge ingestion:** fetching data from sources, normalizing it into documents, splitting documents into chunks, generating embeddings, and storing chunks with metadata in a vector store.
- **Question answering (retrieval and generation):** receiving a question, finding relevant chunks, filtering and ordering them, constructing context, and sending the question along with the context to the language model.

The overall flow can be visualized as follows:

~~~text
DATA INGESTION FLOW
Files / databases / internal sources
        |
        v
Read and normalize into Document
        |
        v
Split Document into Chunks
        |
        v
Generate embedding for each Chunk
        |
        v
Vector Store: vector + content + metadata


QUERY ANSWERING FLOW
User question
        |
        v
Search via Retriever
        |
        v
Matching Chunks retrieved
        |
        v
Filter, rank, and assemble into Context
        |
        v
Question + Context + instructions
        |
        v
Language model generates answer
~~~

The ingestion flow usually runs before questions are asked and can be re-run when knowledge changes. The answering flow runs each time a user asks a question. Separating these two flows prevents the system from having to re-read and re-embed all documents on every request.

## 2. Document

A **Document** is the unit representing content fed into a RAG pipeline. Original sources may be PDFs, DOCX files, web pages, database records, wiki content, or data from a business system. Each source has its own structure and extraction method, yet the pipeline must normalize them into a uniform, processable representation.

In Spring AI, **Document** is a data structure holding text content and accompanying metadata. Think of it as a normalized knowledge record, not necessarily the entire original file. A Document typically needs three groups of information:

- **Identifier:** an ID to distinguish and manage the record.
- **Content:** extracted and normalized text.
- **Metadata:** information describing the content's origin and context, such as filename, page, heading, update timestamp, access group, or customer ID.

Example of a document extracted from an employee handbook:

~~~yaml
id: handbook-leave-page-12
text: >
  Employees must submit a leave request to their direct manager
  and wait for approval before the leave date.
metadata:
  source: employee-handbook.pdf
  page: 12
  section: Leave
  documentVersion: "2026-03"
  accessGroup: employees
~~~

The content is used to generate embeddings and serve as evidence when answering. Metadata supports result filtering, source identification, version checking, and access-control enforcement. For instance, when a user may only view documents belonging to their group, the system can use metadata to restrict the result set before placing it into context.

You must distinguish between a **source document** and a **Document in the pipeline**. A PDF file may contain multiple pages, tables, and images; after reading it, the system may create one or more Documents from that file. The mapping depends on the reader and source structure. What matters is preserving source information so used content can be traced back.

## 3. Chunk

A **Chunk** is a smaller segment split out of a document so the system can index and retrieve at finer granularity. Searching an entire long document as a single unit can produce overly broad results: a question might need just one clause, yet the system returns a multi-page file.

Chunking helps the system locate the right relevant section, reduces the volume of text placed into the prompt, and keeps answers focused. Each chunk is typically represented by a new Document with its own content, inheriting necessary metadata from the source document.

For example, a leave policy could be split into:

| Chunk | Main Content | Metadata to Preserve |
|---|---|---|
| Chunk 1 | Eligibility conditions for leave days | Source file, section 2 |
| Chunk 2 | How to submit requests and approval workflow | Source file, section 3 |
| Chunk 3 | Handling unused leave days | Source file, section 4 |

When a user asks “How far in advance must I submit a leave request?”, the system has the opportunity to retrieve Chunk 2 instead of returning the entire policy.

### Choosing Chunk Size and Splitting Strategy

Chunk size directly impacts retrieval quality:

- **Chunk too large:** spans multiple topics, making embeddings unfocused and injecting excessive irrelevant text into context.
- **Chunk too small:** can sever conditions, exceptions, or explanations required to understand a rule.
- **Overlapping chunks (overlap):** retains a portion of content at the boundary between adjacent chunks to reduce meaning loss when sentences or paragraphs are cut. Excessive overlap, however, increases duplicate data and embedding costs.

There is no single size suitable for all data types. User guides with clear headings and paragraphs should prioritize splitting along that structure. Tables, lists, source code, and legal clauses require handling that preserves relationships across rows or items. When choosing size, consider token limits of the embedding and generative models, expected answer length, and retrieval quality on a sample question set.

Token length is usually more useful than character count because models process text in tokens. A chunk that is short by character count may still vary in token count depending on language and content.

### Chunk Metadata

Each chunk should keep enough metadata to trace back to its source and support filtering. For example:

~~~yaml
source: employee-handbook.pdf
page: 12
section: Leave Process
chunkIndex: 4
documentVersion: "2026-03"
accessGroup: employees
~~~

If metadata is dropped during splitting, the system might find the right text yet fail to identify which page, version, or authorized user group it belongs to. For evolving documents, establish a strategy to identify versions and remove or replace stale chunks so outdated knowledge is not retrieved.

## 4. Embedding

An **Embedding** is a representation of a text passage as a numeric vector in a multi-dimensional space. An embedding model transforms text into a sequence of numbers such that passages with similar meanings tend to sit close together under a specific similarity metric.

For example, the two phrases “How to apply for leave” and “Process for submitting a time-off request” use different words yet carry similar meanings. Embeddings allow the system to capture this semantic relationship even when the question does not repeat the exact wording in the document.

~~~text
Text
  "Employees submit a leave request to their manager"
                 |
                 v
           Embedding model
                 |
                 v
Vector
  [0.12, -0.08, 0.31, ..., 0.04]
~~~

The numbers in the example merely illustrate vector structure, not the output of a specific model. Dimensionality, value distribution, and representation quality depend on the chosen embedding model.

### Embeddings Are Used on Both Sides

In vector-search RAG, the system generates an embedding for each chunk during data ingestion and generates an embedding for the question at query time. Both vectors must reside in the same representation space for comparison to be meaningful. Therefore, you must use compatible models and manage model versions consistently between indexing and querying.

A vector store typically stores the vector alongside the chunk's content and metadata. When a question arrives, the system compares the query vector against stored vectors and returns records with matching similarity.

An embedding is **not** a summary of the document and does not replace the original content. Vectors assist search; the chunk's text is what typically enters the context for the language model to read and use as grounding for its answer.

Several limitations to keep in mind:

- Two passages that appear similar in wording do not necessarily share the same business meaning.
- Embeddings may poorly represent identifiers, contract numbers, exact strings, or complex logical conditions. These cases may require supplementary keyword search or metadata filters.
- Changing the embedding model can alter the vector space. When that happens, evaluate compatibility and typically re-embed already indexed data.
- Vectors incur storage and compute costs. Vector dimensions, chunk count, and update frequency all affect operational cost.

## 5. Retriever

A **Retriever** is the component that takes a question or query and finds potentially relevant knowledge passages to supply to the answer-generation step. The retriever is responsible for fetching evidence from the data store; it is not the model that produces the final answer.

With vector search, a retriever typically executes these steps:

1. Receives the question and generates a query embedding.
2. Searches for vectors close to the query vector in the vector store.
3. Applies filtering conditions, such as document type, version, or access-control group.
4. Returns a set of matching chunks along with their content and metadata.

In Spring AI, **VectorStore** provides document ingestion and similarity search capabilities. Application architecture may invoke VectorStore's search functionality directly or place it behind a retrieval orchestration component. Depending on the version and integration approach, Spring AI also lets you connect retrieval into conversation flows through advisors or retrieval augmentation mechanisms.

### Choices That Affect Retrieval Results

- **Top K:** limits the number of results returned. Too low a K can miss evidence; too high a K increases irrelevant content and token cost.
- **Similarity threshold:** filters out results with low match scores. Thresholds must be calibrated with evaluation data, because similarity scores are not probabilities of correctness.
- **Metadata filter:** restricts search scope by tenant, access permissions, document type, or version. This is a critical part of access control.
- **Hybrid search:** combines semantic search with keyword search to better handle queries containing codes, proper names, or exact terminology.
- **Reranking:** re-scores the initial result set using another model or scorer to promote the most useful passages to the top.

A good retriever balances recall and precision. If too little is fetched, the model lacks sufficient evidence. If too much is fetched, the context becomes noisy and may draw the model's attention to irrelevant material.

## 6. Context

**Context** is the information prepared and sent alongside the question to the language model at answer-generation time. In RAG, context typically consists of the chunks selected by the retriever, their source metadata, and instructions on how to use the evidence.

Context can be assembled from several elements:

- System instructions defining role, scope, and response rules.
- The user's current question.
- Retrieved chunks, accompanied by source name, page, or reference path.
- Conversation history needed to resolve pronouns or follow-up requests.

Distinguish **retrieved context** from **conversation history**. Conversation history records what the user and system have exchanged. Retrieved context supplies evidence from the knowledge base. An application may use both, but should not assume everything in conversation history is verified fact.

For example, given the question “How do I submit a leave request?”, the retriever finds two chunks: one describing where to submit the request and another describing the approval step. The context builder can format content and source info into the prompt using this structure:

~~~text
QUESTION
How do I submit a leave request?

REFERENCE DOCUMENTS
[Source 1: employee-handbook.pdf, page 12, section Process]
Employees submit leave requests to their direct manager.

[Source 2: employee-handbook.pdf, page 13, section Approval]
Requests must be approved by the manager prior to the leave date.

RESPONSE INSTRUCTIONS
Answer based on the reference documents.
If the documents do not provide enough information, clearly state what lacks evidence.
Cite the corresponding sources so the reader can verify them.
~~~

The model can rely on context to formulate the answer. However, putting documents into a prompt does not automatically guarantee an accurate response. Chunks may be irrelevant, content may be outdated, or the model may misinterpret them. Thus, the system must evaluate retrieval quality and answer quality separately.

### Context Limits

Every model has an input token limit. Packing too many chunks can exceed the limit or consume most of the token budget, increasing latency and cost. A context builder should:

- Deduplicate identical or near-duplicate results.
- Prioritize relevant passages from authoritative sources.
- Retain necessary conditions, exceptions, and definitions so meaning is not distorted.
- Enforce a chunk count cap or token budget.
- Preserve source metadata to support citations and subsequent auditing.

If retrieved documents do not contain the answer, the application should instruct the model to clearly report insufficient evidence or ask the user for additional details. Do not force the model to speculate to fill gaps.

## 7. Connecting Concepts in Spring AI

These concepts map to common roles in Spring AI as follows:

| Concept | Role in Pipeline | Related Spring AI Component or Data |
|---|---|---|
| Document | Represents read content and metadata | Document; document readers |
| Chunk | Smaller content unit for indexing and retrieval | Document after splitting; text splitters |
| Embedding | Converts text to vector | EmbeddingModel |
| Vector storage | Stores vectors, content, and metadata; performs similarity search | VectorStore |
| Retriever | Orchestrates finding relevant passages | VectorStore search capabilities and retrieval components in application architecture |
| Context | Supplies evidence to the generative model | Prompt, advisors, or retrieval augmentation mechanisms |

The example below illustrates the flow conceptually. This is pseudocode to clarify relationships between components; verify exact initialization and API names against the Spring AI version your project uses.

~~~java
// Data ingestion
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = textSplitter.split(sourceDocuments);
vectorStore.add(chunks);

// Retrieval when a question arrives
SearchRequest request = SearchRequest.builder()
    .query(userQuestion)
    .topK(5)
    .build();

List<Document> relevantChunks = vectorStore.similaritySearch(request);

// Prepare context from chunk content and metadata.
// Then send the question along with context to ChatModel.
String context = contextBuilder.build(relevantChunks);
String answer = answerGenerator.generate(userQuestion, context);
~~~

In a real integration, VectorStore typically coordinates with a configured EmbeddingModel to generate and search vectors. The prompt-building component must decide how to format content, embed sources into answers, and handle cases where no evidence is found. Clear separation of responsibilities lets you swap out readers, embedding models, or vector stores without rewriting the entire Q&A logic.

## 8. End-to-End Example: Q&A from Internal Regulations

Suppose an application stores an enterprise's leave policy and a user asks: “Does a leave request need to be approved before the leave date?”

1. **Document:** the reader extracts content from the policy file and creates a Document holding text alongside metadata for filename, version, and page number.
2. **Chunk:** the splitter divides the clauses on request submission and approval into one or more chunks. Each chunk retains source metadata.
3. **Embedding:** the embedding model converts each chunk's text into a vector, and the vector store saves them along with associated data.
4. **Retriever:** the question is converted into a query vector. The retriever searches for semantically close chunks, potentially applying filters to search only within the currently effective policy version and documents the user is permitted to view.
5. **Context:** the application selects matching chunks, pairs content with page numbers and source names, and places the question and response instructions into the prompt.
6. **Language model:** the model generates an answer grounded in the provided evidence. The application displays sources for user verification.

If an answer is wrong, you must determine where the discrepancy arose. The document may have been partially extracted; a chunk may have cut off a conditional sentence; the embedding may suit the query poorly; the retriever may have selected the wrong version; or the prompt may have omitted an exception clause. Looking solely at the final answer makes root-cause analysis difficult.

## 9. Design Checkpoints

| Observed Symptom | Component to Inspect | Remediation Direction |
|---|---|---|
| Found passages on roughly the right topic but missing required clauses | Chunk and retriever | Check chunk boundaries, overlap, top K, and ranking strategy |
| Queries with exact codes or names perform poorly | Embedding and retriever | Add keyword search or hybrid search |
| Results come from outdated documents | Document, metadata, and filters | Manage versioning, effective status, and index update workflows |
| Answers cannot be traced back to source documents | Metadata and context builder | Preserve source IDs, pages, titles, or URLs throughout the pipeline |
| Users receive content outside their access permissions | Retriever and metadata filters | Enforce access control on the retrieval side before building context |
| Prompts are too long or costs are rising | Chunk and context builder | Tune chunk size, result count, deduplicate, and enforce token budgets |

When evaluating the system, log the question, retrieved chunks, search scores if available, source metadata, embedding model version, and final context content. This data enables reproducing a query, diagnosing wrong answers, and measuring changes after pipeline adjustments. Avoid logging sensitive data or full document contents if data protection policies prohibit it.

Once you understand these five concepts and their relationships, you can read a Spring AI RAG pipeline and trace the data path: from source documents, through chunks and vectors, to the evidence placed in context for the model to generate an answer.
