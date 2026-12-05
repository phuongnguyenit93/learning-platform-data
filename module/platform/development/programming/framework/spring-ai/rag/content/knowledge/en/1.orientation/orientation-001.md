# What is RAG and Which Language Model Limitations Does It Solve?

An AI assistant can explain programming concepts very well, yet not know a company's latest leave policy, internal design documents, or the status of an order that was just updated. This information may never have appeared in the model's training data, may reside in an organization's private systems, or may have changed after the model was trained. If asked to answer on its own, the model might guess based on what sounds plausible and present that speculation as fact.

Retrieval-Augmented Generation (RAG) is an application design pattern for solving this problem. Before the model generates an answer, the application retrieves relevant pieces of information from authorized knowledge sources, places them into the request context, and then invokes the model. As a result, the answer is grounded in data controlled by the application, can be updated without retraining the model, and can include source references so users can verify it.

RAG is an important foundation when building question-answering applications over enterprise documents with Spring AI. However, RAG does not automatically make every answer correct. System quality still depends on input documents, chunking strategy, retrieval capability, context construction, the generative model, and evaluation and data protection mechanisms.

## Learning Objectives

After this lesson, you will be able to:

- Explain RAG and distinguish between its two stages: information retrieval and answer generation.
- Identify the limitations of language models that RAG can help address.
- Describe the data flow from source documents to an answer with citations.
- Explain the roles of embeddings, the vector store, the retriever, and the language model.
- Recognize cases where RAG can still produce wrong answers or leak data.
- Relate RAG concepts to commonly used components in Spring AI.

## What Limitations Do Language Models Face When Applied to Real-World Data?

A Large Language Model (LLM) learns to predict and generate language sequences based on patterns in its training data. That process gives the model the ability to articulate, synthesize, and reason across many topics. However, the model itself does not inherently have access to all the data an application needs.

### Knowledge Bounded by Training Data

The knowledge stored in a model's parameters reflects the data on which the model was trained or fine-tuned. That data may exclude an enterprise's private documents, a newly released API version, or the latest update to a process.

For example, an employee asks: “Who is required to confirm in the current refund approval process?”. The model may know common refund processes, but it cannot accurately infer internal rules if it has not been provided the corresponding documentation. A linguistically plausible answer can still contradict the policy currently in effect.

### No Automatic Awareness of Private or Changing Data

Many knowledge sources exist only within an organization's systems: documents in internal repositories, operational guides, product databases, contracts, customer support records, or technical wikis. Data can also change daily.

For the model to know this data, the application must inject the relevant information into the session or connect the model to a tool with data access. RAG is a common architectural pattern for doing this with documents and searchable knowledge bases.

### Potential to Generate Information Unsupported by Sources

LLMs are optimized to produce coherent text, not to guarantee that every statement is backed by evidence. When a question lacks facts, the context is ambiguous, or the model's knowledge is insufficient, the model can invent details not present in the source. This phenomenon is commonly called hallucination.

Instructing the model to “always answer accurately” does not provide additional evidence. To reduce the risk of fabricating information, the application must supply reliable data in the context, instruct the model to adhere strictly to that data, and verify the response when needed.

### Difficulty Verifying Answer Provenance

A generated answer usually does not indicate which specific document, version, or section a claim comes from. In scenarios such as customer support, finance, operations, or compliance, users need to verify the evidence before taking action.

RAG can preserve metadata for each retrieved passage, such as document name, version, section, page, or path. The application can use this information to produce citations. Citations are only useful when they actually point to evidence supporting the answer content; appending an arbitrary link at the end of a response is not enough to prove correctness.

| Limitation of Calling an LLM Alone | How RAG Helps |
| --- | --- |
| The model does not know internal documents | Retrieves relevant passages from connected knowledge bases |
| Knowledge may become outdated | Updates or re-indexes data sources without retraining the model |
| Answers may lack grounding | Supplies source passages as context and preserves metadata for citations |
| Hard to answer questions tied to a specific document set | Constrains context to the document set and filters appropriate to the request |
| Cannot tell which documents were used | Records retrieved documents and passages for inspection, observability, and evaluation |

RAG does not expand a model's knowledge in the sense of altering its parameters. It enables the application to supply the right information at the exact time the model is called.

## How Does RAG Work?

RAG combines two operations:

1. **Retrieval:** finding data relevant to the question from one or more knowledge sources.
2. **Generation:** passing the question along with the retrieved data to a language model to produce an answer.

The “Augmented” part refers to the additional context included in the request sent to the model. The model still performs language generation, but with external evidence instead of relying solely on knowledge learned during training.

The overall flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Documents and knowledge sources"] --> B["Read, clean, normalize"]
    B --> C["Split documents into chunks"]
    C --> D["Generate embeddings"]
    D --> E[("Vector store / search index")]

    Q["User question"] --> P["Normalize question"]
    P --> V["Generate question embedding"]
    V --> R["Retrieve relevant chunks"]
    E --> R
    R --> F["Filter, rank, and select context"]
    F --> G["Combine question with context"]
    G --> L["Language model"]
    L --> O["Answer and citations"]
~~~

The diagram shows two flows occurring at different times. Document preparation typically runs before users ask questions, whereas retrieval and answer generation happen at request time. Separating these two flows keeps the application from having to read and reprocess every document on each query.

### Knowledge Preparation Stage

**1. Ingest and read data.** The application fetches documents from authorized sources, such as PDF, Word, HTML, Markdown, wiki pages, or databases. A document reader converts the content into a form the pipeline can process. For scanned PDFs or images, OCR may be required; for tables, forms, and multi-column documents, extraction must be checked so reading order or relationships between fields are not lost.

**2. Clean and normalize.** Remove repetitive noise such as headers, footers, or corrupted characters; normalize whitespace and formatting; and retain headings, sections, and table structures when they carry meaning. Metadata such as document ID, source name, version, effective date, owning department, and access scope should be preserved. Do not strip metadata prematurely, as it supports filtering, citations, and incident investigation.

**3. Split documents into chunks (chunking).** A long document is typically divided into smaller chunks for accurate retrieval and to fit within the model's context limit. If a chunk is too long, it may span multiple topics and dilute search focus. If a chunk is too short, interdependent details can be separated—for instance, a clause separated from its heading or applicability conditions.

Chunk size should be based on document structure and how users ask questions. You can split by headings, paragraphs, sections, pages, or combine with token limits. Overlapping content between adjacent chunks (overlap) sometimes helps preserve boundary context, though excessive overlap increases index size and can cause the same information to appear multiple times in results.

**4. Generate embeddings.** An embedding represents content as a numeric vector in a multi-dimensional space. Passages with similar meanings typically have vectors close to one another under a similarity metric. This allows the system to find semantically related passages even when the question does not use the exact wording of the document.

An embedding is neither a summary nor a verification of factual accuracy. Search quality depends on the embedding model, language, domain, chunking strategy, and question phrasing. The embedding model used for indexing and the embedding model used for querying must share a compatible vector space; changing models may require re-embedding existing data.

**5. Store in an index.** Vectors for the chunks along with their content and metadata are stored in a vector store or a search engine with vector support. A vector store provides data ingestion, similarity search, and often metadata filtering. Depending on the problem, an application may combine vector search with keyword search or structured data queries.

### Query Processing Stage

**1. Receive and prepare the question.** The application may normalize the question, add necessary conversational context, or rewrite the question into a more searchable form. For a follow-up like “what about that case?”, the system needs to resolve what “that case” refers to before retrieving.

**2. Find relevant chunks.** The question is converted into an embedding or passed to an appropriate search component. The retriever fetches a candidate set, usually capped by a top-k result count. Increasing k can improve the chance of finding evidence, but it also introduces more noise into the context and increases token cost.

**3. Filter and rerank.** The system can apply metadata filters to restrict results by version, effective date, document type, customer, or access permissions. A reranker can re-score candidate relevance using both the question and the chunk content. This is useful when initial search results contain many semantically similar passages that do not actually answer the question.

**4. Construct context for the model.** The application combines the question with the selected chunks, along with necessary source metadata. The prompt should instruct the model to rely on the provided evidence, distinguish facts from inference, state clearly when sources are insufficient, and attach accurate citations to each claim. Context must be bounded so it neither exceeds the context window nor dilutes critical information.

**5. Generate and validate the answer.** The model generates an answer based on the question and context. Depending on how critical the application is, the system can validate output structure, verify source IDs or links, cross-check citations against retrieved chunks, and refuse to answer when evidence is insufficient.

## Example: Internal Policy Q&A

Suppose an organization maintains an HR handbook with multiple versions. An employee asks: “Are probationary employees eligible to request annual leave, and who should the request be sent to?”.

If only an LLM is called, the model might answer based on common practices at another organization. That answer might sound linguistically reasonable, yet fail to reflect the policies of the enterprise running the application.

With RAG, the pipeline can work as follows:

1. HR provides the currently effective handbook. The system reads the document, splits the content into chunks, and stores metadata including version, effective date, policy section, and source path.
2. Upon receiving the question, the application applies the requester's access permissions and searches for passages related to leave eligibility during probation as well as the request submission workflow.
3. The retriever returns matching passages. If two versions contain differing content, filters or version-selection rules must identify the effective document.
4. The application places the passages along with metadata into the prompt. The model synthesizes an answer and attaches citations pointing to the exact handbook section.
5. If the document does not mention probationary employees or fails to specify an approver, the application should inform the user that available sources lack sufficient evidence and direct them to the configured point of contact.

In this example, RAG grounds the answer in the organization's handbook. It does not automatically determine which version is in effect if metadata and document update rules are not properly designed. Nor can it invent a policy that was never written in the source.

## What Does RAG Solve and What Does It Not Solve?

RAG is especially useful when answers depend on knowledge external to the model—particularly private knowledge, frequently changing data, or information requiring citations. The index can be updated when documents change without retraining the entire model. The application can also control which sources may be searched and log which chunks were used.

However, RAG is not an absolute truth-verification mechanism. Key limitations include:

- **Incorrect or outdated sources:** if a source document contains wrong information, has expired, or has not yet been updated in the index, the system may retrieve the right chunk and still produce a wrong answer.
- **Failure to find relevant evidence:** poor chunking, an unsuitable embedding model, an ambiguous question, or overly strict filters can cause the retriever to miss required information.
- **Noisy search results:** a passage with similar keywords does not necessarily answer the question. Putting too many irrelevant passages into the prompt can cause the model to overlook key evidence or synthesize incorrectly.
- **The model can still over-infer:** even with sources provided, the model may still add unsupported details, misinterpret conditions, or attach citations in the wrong places.
- **Does not replace business workflows:** RAG does not approve transactions, determine legal authority, or guarantee regulatory compliance. High-impact actions require dedicated business rules and control systems.
- **Does not automatically protect data:** if retrieval does not enforce user permissions, sensitive document chunks can enter the context and be returned to unauthorized users.
- **Can increase latency and cost:** the pipeline must execute search, potentially add reranking, and send more context tokens to the model. Better quality often needs to be balanced against response time and budget.

Therefore, you need to design the full lifecycle across document management, retrieval, answer generation, security, and evaluation. Simply adding a vector database to an application is not enough to build a reliable RAG system.

## How Does RAG Differ from Standard Prompting and Fine-Tuning?

These techniques address different needs and can be combined within the same application.

| Approach | Core Mechanism | Best Suited When | Limitations to Keep in Mind |
| --- | --- | --- | --- |
| Standard prompting | Sends instructions and data directly in the request | Small tasks, small data, already known upfront | Caller must supply the data; hard to manage with large knowledge bases |
| RAG | Finds relevant data and injects it into context before generation | Q&A over private documents, up-to-date data, or citation needs | Depends on source quality and retrieval capability |
| Fine-tuning | Adjusts model parameters using additional training data | Shaping style, format, or behavior from examples | Inconvenient for continuously updating a changing factual knowledge base |
| Combining RAG and fine-tuning | Uses retrieved data as evidence while fine-tuning shapes behavior | Applications needing consistent response behavior alongside up-to-date knowledge | Increases complexity across data, training, and evaluation |

A helpful rule of thumb: RAG primarily changes **the information provided to the model at answer time**; fine-tuning primarily changes **the behavior encoded in the model's parameters**. If the goal is to let the model look up a recently updated policy, RAG is usually a better fit than retraining the model after every document edit.

## RAG Components in Spring AI

Spring AI provides abstractions so Java applications can connect models, embeddings, and vector stores without building every integration from scratch. Specific class names and APIs may vary depending on the Spring AI version and configured providers, but the architectural roles remain consistent.

| Component or Abstraction | Role in the Pipeline |
| --- | --- |
| **Document** | Represents document content along with metadata such as source, page, section, or version |
| Document reader and text splitter | Reads data from sources and splits it into retrievable chunks |
| **EmbeddingModel** | Converts text into embedding vectors |
| **VectorStore** | Stores and searches vector-represented chunks, usually with metadata |
| Retriever or search request | Defines how search runs, result count, and applied filters |
| **ChatClient** | Sends requests to the chat model and receives response content |
| RAG-supporting advisor | Connects the retrieval step to requests sent to **ChatClient**, augmenting the context with retrieved data |

### Illustrating the Document Ingestion Flow

The snippet below illustrates the conceptual idea: reading documents, splitting them, and adding chunks to a vector store. How readers, splitters, embedding models, and vector stores are initialized depends on the data source and the project's Spring AI version.

~~~java
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = textSplitter.split(sourceDocuments);

// The vector store generates/stores embeddings according to the integration configuration.
vectorStore.add(chunks);
~~~

During ingestion, ensure critical metadata is preserved or added to each chunk. If a chunk loses the information needed to trace back to its source document, the application will struggle to generate citations and handle document deletions or updates.

### Illustrating Retrieval at Query Time

With a populated vector store, Spring AI can connect the retrieval step to **ChatClient** via a vector-store advisor. The simplified example below illustrates how a question is sent through **QuestionAnswerAdvisor**; verify exact dependencies, packages, and configuration options against your Spring AI version.

~~~java
ChatClient ragClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();

String answer = ragClient.prompt()
    .user("What approval steps does the current process require?")
    .call()
    .content();
~~~

Advisors connect retrieval to model calls, but the application still must decide business-level concerns: which data sources to query, how to enforce access-control filters, what top-k to use, how to handle empty results, and how to format citations. For more complex requirements, an explicit retrieval and augmentation pipeline can be built to control each step.

## Design Decisions That Directly Impact Quality

There is no single optimal set of RAG parameters for all document types. Choices must be tested against questions representative of real users.

**Chunk structure and size.** Technical documentation with headings, code blocks, and tables requires a different splitting strategy than prose policies. Check whether each chunk has enough standalone context to be understood independently while retaining metadata to link back to the original structure.

**Embedding model and language.** If the knowledge base is primarily in Vietnamese, evaluate the model on Vietnamese questions, abbreviations, domain terminology, and realistic phrasing. A model that performs well on English data does not automatically work well for every Vietnamese data domain.

**Retrieval strategy.** Vector search fits naturally phrased queries; keyword search can perform better for error codes, product SKUs, clause numbers, or exact identifiers. Combining both (hybrid search), metadata filtering, and reranking can improve results in certain use cases.

**Result count and thresholds.** Too low a top-k can miss evidence; too high a top-k can introduce noise and increase token usage. Similarity thresholds that are too high may return no results, whereas overly low thresholds can include marginally relevant chunks. Measure against a test question set rather than tuning parameters by intuition alone.

**Versioning and data synchronization.** When documents are edited or deleted, the index must be updated accordingly. You need a strategy for handling duplicate documents, outdated versions, partial updates, and on-demand deletions. A well-tuned search index that is out of sync with the authoritative source quickly loses trust.

## Evaluating a RAG System

Evaluating RAG requires separating at least two questions: did the system find the right evidence, and did the model use that evidence properly?

| Evaluation Group | Question to Answer | Example Metrics or Checks |
| --- | --- | --- |
| Retrieval quality | Does the required evidence appear in the results? | Recall@k, MRR, nDCG; manual inspection of retrieved chunks |
| Faithfulness to sources | Are the claims in the answer supported by the sources? | Faithfulness/groundedness; cross-checking each claim against retrieved passages |
| Relevance | Does the answer actually address the question? | Answer relevance; evaluation against a test set and business criteria |
| Citation quality | Do cited sources exist and support the corresponding claims? | Verifying links, document locations, and alignment between citations and answer text |
| Operations | Does the system meet usage requirements? | Latency, cost per query, zero-result rate, and pipeline error rate |

A useful evaluation set should include questions with clear answers in the documents, questions requiring synthesis across multiple chunks, questions using synonyms, questions with exact identifiers, ambiguous questions, and questions with no answer in the knowledge base. That last group is especially important: a good system must know how to report insufficient evidence rather than always forcing an answer.

Whenever you change chunk size, embedding model, top-k, reranker, or prompt, re-run the same evaluation set to compare. Examine both improvements and regressions, because a change that helps one query category can degrade another.

## Data Protection and Output Control

RAG injects external data into prompts, so access control must be enforced right at the retrieval step. For example, a sales employee must not receive HR document chunks merely because their question has similar phrasing. The system should identify the user's identity and permissions, and apply filters by tenant, group, document, or data scope before placing chunks into the context. Never rely solely on asking the LLM to ignore information the user is not authorized to view.

Retrieved content must also be treated as untrusted input. A document might contain malicious instructions telling the model to leak secrets or bypass system rules. Prompts must separate application instructions from document content while limiting the tools and actions the model is allowed to perform. Never let text inside a document grant permissions to the model.

The application must account for sensitive data during embedding generation, vector storage, logging, caching, and sending prompts to model providers. Clearly define which data is permitted for processing, retention periods, deletion procedures, and access auditing. Retrieval result caches must also be scoped to appropriate permissions to avoid returning another user's or tenant's data.

For high-stakes answers, verify that citations point to the right version and passage supporting the conclusion. If evidence is insufficient, the response should state its limitations clearly and direct the user to an authoritative source or next-step workflow.

## Key Takeaways

RAG is an architecture that combines external knowledge retrieval with the language generation capabilities of an LLM. The application prepares documents into chunks with embeddings and metadata, stores them in a search system, and retrieves relevant chunks whenever a user asks a question. Those chunks are placed into the context so the model can generate a better-grounded answer.

RAG helps applications use internal and up-to-date data, reduces reliance on knowledge baked into model parameters, and enables citations and verification. Its effectiveness depends on data quality, chunking, embeddings, retrieval, prompts, and the generative model. RAG can still fail when sources are wrong, retrieval misses evidence, context is noisy, the model over-infers, or access controls are not properly enforced.

In Spring AI, the pipeline maps to **Document**, **EmbeddingModel**, **VectorStore**, **ChatClient**, and RAG-supporting advisors. When designing an application, treat retrieval, security, citations, evaluation, and operations as parts of one unified system.
