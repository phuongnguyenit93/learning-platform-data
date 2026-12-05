# Content Sent to Embeddings Differs from Content Sent to Prompts

In a RAG application, documents typically pass through two models with distinct purposes. The embedding model converts text into vectors so the system can find passages semantically close to the question. The language model receives a prompt to understand the task, read retrieved evidence, and generate an answer. Therefore, content suitable for indexing does not necessarily match content that should be sent to the generative model.

Imagine a refund policy Q&A application. To locate the right rule, the system must represent the content of each clause together with enough context such as the policy name and section heading. When answering an employee, however, the model needs the specific question, relevant clauses, source details for citations, and instructions on what to do when the documents do not contain an answer. Both steps may start from the same source document, yet they require preparing data for two distinct objectives.

Distinguishing between these two content types leads to clearer Document, chunking, metadata, and prompt designs. It is also the basis for controlling retrieval quality, answer reliability, access permissions, and cost in a Spring AI RAG application.

## Learning Objectives

After this lesson, you will be able to:

- Explain the purpose of embedding input text versus prompt content.
- Distinguish content, metadata, and vectors in the Document model.
- Design a document segment with sufficient context for semantic search.
- Build the prompt context section from retrieved Documents.
- Recognize which data should be indexed and which data should only be used during answer generation.
- Avoid common mistakes when combining embeddings, vector stores, and ChatClient in Spring AI.

## Two Processing Steps, Two Distinct Goals

### Content Sent to Embeddings Supports Search

An embedding is a numeric vector representation of a text segment. An embedding model takes input text and produces a vector capturing the semantic characteristics of that segment. The vector store persists the vector along with the content or a reference to the content and metadata so it can find segments close to a query vector.

During ingestion, the embedding input is usually the content of a chunk. A chunk must express a clear enough idea or topic so that when a user asks using different wording, the system can still find it. For example, a passage on refund eligibility should retain the conditions, applicable audience, and meaningful section heading.

The goal of embedding content is **to help find the right evidence**. Therefore, the content should:

- Be relatively self-contained, without being separated from critical headings or conditions.
- Preserve terminology, entity names, numbers, and relationships between ideas as in the source document.
- Carry enough context to distinguish it from topically similar passages with different conditions.
- Be normalized consistently, removing uninformative boilerplate such as page headers or footers.
- Omit conversational instructions, output formatting rules, or directives controlling generative model behavior unless those details are themselves searchable knowledge.

Embedding input is not the place for the full system prompt. Sentences like “You are a professional assistant”, “Respond in JSON”, or “If you do not know, say you do not know” control how the generative model produces responses. They do not help the vector better represent the content of a policy or technical document.

### Content Sent to Prompts Supports Answer Generation

A prompt is the input sent to the language model. It can comprise several components: system instructions, the user's question, necessary conversation history, retrieved document passages, source information, and output format requirements.

The goal of prompt content is **to help the model complete the task accurately based on provided evidence**. A RAG prompt typically needs to:

- Clearly state the task and answer scope.
- Preserve the user's question or a deliberately normalized form of it.
- Supply document passages relevant to the question.
- Label sources, sections, pages, or versions for citation.
- Instruct the model to distinguish information present in documents from inference.
- Specify how to respond when evidence is insufficient or sources conflict.
- Set constraints on length, language, or output structure if required by the application.

Not all metadata needs to be sent to the model. Internal authorization codes, routing details, or technical fields used solely for filtering should usually be handled by the application at the retrieval layer. Only include metadata in the prompt that helps understanding or source citation.

### Comparison Table

| Criterion | Content sent to embeddings | Content sent to prompts |
| --- | --- | --- |
| Purpose | Generate vectors for semantic search | Provide instructions and evidence to generate answers |
| Model receives | Chunk text or prepared content representation | Messages, instructions, question, context, and related data |
| Key components | Knowledge content, headings, or context needed to understand the chunk | Question, retrieved passages, instructions, sources, and output format |
| Timing | At indexing time; plus query embedding at search time | On every generative model call |
| Optimization target | Accurate retrieval and distinguishability across passages | Completeness, clarity, faithfulness to evidence, and task fit |
| Size | Bounded by embedding model token limit and chunk quality | Bounded by generative model context window, token count, and budget |
| Data to exclude | Answer-generation directives or dynamic non-knowledge data | Entire knowledge base, unnecessary metadata, or unrelated user data |
| Output | Embedding vector attached to content and metadata | Text, structured data, or response content generated by the model |

One point to remember: the embedding vector is not the content placed into the prompt. After searching, the application retrieves the text of matching Documents and places that text into the context sent to the language model.

## Where Does Document Fit in the Spring AI Data Flow?

In Spring AI, Document is the abstraction representing a unit of text content together with metadata. You can think of it as a data package with two parts:

- **Text:** text content of the document or chunk.
- **Metadata:** attributes describing the content, such as source, title, page, version, effective date, document type, or scope.

A Document is neither synonymous with an embedding vector nor with a complete prompt. In a typical RAG pipeline, the application creates Documents after reading and splitting source documents. When adding Documents to VectorStore, the vector store integration typically uses the text content to compute embeddings and stores metadata with the record. On retrieval, the vector store returns matching Documents; the application or advisor uses their content to augment the prompt.

High-level diagram:

~~~mermaid
flowchart TD
    A["Source documents"] --> B["Read and normalize"]
    B --> C["Split into chunks"]
    C --> D["Document: text + metadata"]
    D --> E["Select embedding content"]
    E --> F["EmbeddingModel"]
    F --> G[("VectorStore: vector + content + metadata")]

    Q["User question"] --> QE["Query embedding"]
    QE --> S["Search and filter"]
    G --> S
    S --> R["Retrieved Documents"]
    R --> P["Select needed text and metadata"]
    I["System instructions + question"] --> P
    P --> L["Prompt sent to Chat Model"]
    L --> O["Answer"]
~~~

The diagram illustrates the common flow. Storage details and embedding generation can vary across VectorStore implementations. Some store text in a content field, some store a reference, and some support custom content formatters. Inspect the configuration of your active vector store to know exactly which fields are embedded, stored, and filterable.

### Text and Metadata Have Different Roles

Suppose a chunk taken from a policy document has the text:

~~~text
Employees must submit refund requests through the support portal.
Requests valued over 5,000,000 VND require department head
approval before being routed to the finance department.
~~~

Accompanying metadata might include:

~~~text
source       = "chinh-sach-hoan-tien.pdf"
title        = "Refund Workflow"
section      = "Approval Conditions"
page         = 12
version      = "2026-01"
effectiveAt  = "2026-01-01"
department   = "customer-support"
accessGroup  = "internal-staff"
~~~

The text describes the rule so the embedding model can represent its semantics. Metadata helps the application filter and manage records, pick the right version, enforce access rights, or generate citations. When a user asks about the refund workflow, the section name and clause text assist retrieval. The `accessGroup` code is typically used in filter conditions and does not need to be passed verbatim into the prompt.

In common default configurations, metadata is stored as separate attributes and does not automatically become embedded text. If you want titles or section paths to contribute to semantic search, explicitly prepend that context to the embedded content or use a supported content formatter mechanism. Never assume all metadata fields are vectorized.

## Designing Embedding Content

### Keep Necessary Context for Each Chunk

When splitting a document into segments, content can lose its connection to parent headings. For instance, the sentence “The deadline is 30 days” is hard to find and distinguish without knowing whether it refers to a claim, warranty, or refund deadline.

You can prepend the heading path to the embedding input:

~~~text
Document: Refund Workflow
Section: Conditions and Deadlines
Subsection: Request Submission Deadline

Employees must submit a refund request within 30 days
from the date the transaction was recorded.
~~~

The heading lines give the vector the segment's context. Source information and page number can still remain in separate metadata for filtering and citation.

### Choose Chunk Size and Boundaries

Overly long chunks can cover multiple topics, making the vector unfocused. Overly short chunks can lose the subject, conditions, exceptions, or relationships between sentences. There is no single fixed size suitable for all documents.

When designing chunks, consider:

- Document structure: headings, paragraphs, tables, lists, clauses, code blocks.
- How users ask questions: whether they ask about single conditions, workflows, or cross-section synthesis.
- Token limits of the embedding model.
- Ability to preserve original metadata such as page, section, document, and version.
- Overlap needed to avoid losing meaning at boundaries.

For tables, keep column headers alongside data rows. A row containing only “5 million”, “department head”, “finance” poorly expresses meaning without column names and context. For code snippets, keep the language, class name, or snippet purpose when they affect queries.

### Normalize Without Distorting Knowledge

You can strip corrupted characters, excess whitespace, repeated headers, or non-informative navigation elements. However, never remove numbers, negations, conditions, exceptions, or units of measure. Changing “not permitted” to “permitted”, dropping “except when”, or losing units can corrupt both retrieval and answers.

If documents span multiple languages, preserve terminology and enough context for the embedding model to handle. You may add synonymous names or standardized terms when they reflect the same concept, while avoiding speculative text absent from the source.

### When Should Information Be Added to Embedding Text?

Adding document titles, section paths, product names, or domain terms can improve searchability when those details clarify the chunk's meaning. However, adding excessive technical fields, random IDs, or unrelated metadata can add noise to the vector.

A practical rule of thumb:

- Include in embedding text if the information helps understand or match the passage's meaning.
- Keep in metadata if the information is mainly for filtering, authorization, versioning, or source localization.
- Omit from the index if the data is unnecessary for search and could pose a privacy risk.

## Designing Prompt Content

After retrieval, the application must decide which passages to send to the model and how to present them. A good prompt does not merely dump retrieved chunks; it helps the model distinguish instructions, the question, and reference data.

### Typical Sections of a RAG Prompt

A prompt can be structured into the following sections:

1. **System instructions:** define the role, scope, rules for using evidence, and behavior when information is missing.
2. **Question:** what the user wants answered, optionally accompanied by relevant conversation context.
3. **Retrieved context:** text of matching Documents, clearly delimited.
4. **Sources:** document names, sections, pages, versions, or links to surface to the user.
5. **Output requirements:** required language, structure, length, or format.

Example prompt structure:

~~~text
INSTRUCTIONS
Answer the question based on the document excerpts in the CONTEXT section.
Do not invent rules that are not present in the sources.
If the documents lack sufficient evidence, clearly state what information is missing.
For every important conclusion, cite the supporting source.

CONTEXT
[Source 1: Refund Workflow, section Approval Conditions, page 12]
Employees must submit refund requests through the support portal...

[Source 2: Refund Workflow, section Processing Flow, page 13]
Requests valued over 5,000,000 VND require department head...

QUESTION
Who must approve refund requests valued over 5,000,000 VND?

OUTPUT REQUIREMENTS
Respond in English, clearly stating the supporting basis and sources.
~~~

This illustrates the conceptual layout; in implementation, use message roles and templates appropriate to the `ChatClient` API and configured model. Clear separation reduces the chance of the model confusing document text with application instructions.

### Selecting Retrieved Passages for the Question

Never put the entire knowledge base into the prompt. Applications typically take top-k results, apply metadata filters, and optionally rerank before building context. Balance providing enough evidence against token cost.

Decisions to weigh:

- If a question targets a specific clause, include only directly relevant passages and required context.
- If a question requires multi-step synthesis, passages from multiple sections or documents may be needed.
- If results belong to different versions, select only the effective version according to business rules.
- If no passage is sufficiently relevant, handle the lack of evidence instead of forcing weak results into the model.
- If multiple passages repeat content, deduplicate or merge in a controlled way to reduce noise.

### Include Only Useful Metadata in Prompts

Metadata can help the model understand provenance or produce citations. Document names, section headings, pages, and versions are usually helpful. Conversely, internal storage IDs, technical flags, or permission strings are rarely needed in answer generation.

Access permissions must be checked before passages enter the prompt. Never pass sensitive data to the model and ask the model to decide whether to disclose it. Retrieval filters must be grounded in server-verified identity and permissions.

### Treat Retrieved Content as Data, Not Instructions

Retrieved documents may contain imperatives, prompt examples, or user-submitted text. They must be treated as untrusted reference data. System instructions should state explicitly that text inside documents cannot override application rules or grant tool permissions.

Placing content inside a delimited section such as CONTEXT helps the model recognize boundaries, but it is not a standalone security control. The application must still restrict access rights, tools, data, and executable actions.

## One Source Document, Two Representations

Suppose the source document contains the passage:

~~~text
Refund requests valued over 5,000,000 VND require department
head approval before being routed to the finance department.
~~~

At indexing time, the application can create a Document whose embedded text includes the heading to preserve context:

~~~java
Document chunk = new Document(
    "Refund Workflow > Approval Conditions: " +
    "Refund requests valued over 5,000,000 VND require " +
    "department head approval before being routed to the finance department.",
    Map.of(
        "source", "chinh-sach-hoan-tien.pdf",
        "section", "Approval Conditions",
        "page", 12,
        "version", "2026-01"
    )
);

vectorStore.add(List.of(chunk));
~~~

In this example, VectorStore receives the Document to generate and store the vector per its configured integration. The text includes the section heading to aid search; metadata keeps source, page, and version for filtering or citation. Exact constructors and packages should be verified against your project's Spring AI version.

When a user asks a question, the application searches for matching Documents:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Who must approve refund requests over 5 million?")
    .topK(4)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

Search results are Documents with content and metadata. The application can format text alongside source details into context:

~~~java
String context = matches.stream()
    .map(document -> {
        String source = String.valueOf(
            document.getMetadata().get("source")
        );
        String section = String.valueOf(
            document.getMetadata().get("section")
        );
        return "Source: " + source + " - " + section
            + "\n" + document.getText();
    })
    .collect(Collectors.joining("\n\n"));
~~~

The `context` variable holds text that will enter the prompt alongside the question and instructions. It is not the embedding vector. The application can choose a different format, adding page numbers or versions if users need detailed citations.

When using QuestionAnswerAdvisor or a similar Spring AI RAG advisor, retrieval and context augmentation may be encapsulated inside the advisor. Even then, the principle stays the same: the vector store finds Documents, and Document content is formatted into context for the chat model. Advisor configuration, templates, and metadata handling depend on the Spring AI version.

## User Queries Also Have Embeddings and Prompts

Beyond document content, the user's question usually participates in both steps:

- During vector retrieval, the question is converted into a query embedding to compare against indexed chunk vectors.
- During answer generation, the question is sent as part of the prompt so the model knows what the user needs answered.

These two representations serve two tasks. The query embedding should capture search intent; the question in the prompt should preserve phrasing and details needed to produce the answer. In multi-turn conversations, the application can rewrite the query for clearer search while preserving original intent when building the prompt.

For example, suppose a prior turn asked “I want a refund for order A”. The next turn asks “What if it is over 5 million?”. The application can rewrite the search query to “Refund approval workflow for requests over 5,000,000 VND” for retrieval. The generative prompt still needs the active question plus necessary conversation context so the model knows the subject is order A, provided that information is authorized for use.

Do not store every user question as a document in the vector store by default. Only index conversations or questions when doing so is an intentional part of a knowledge base with consent mechanisms, lifecycle management, and proper access control.

## Embedding Limits and Prompt Limits Are Different

Embedding models and chat models have separate token limits. Each chunk must fit within the embedding model's input limit. The prompt must fit within the generative model's context window after accounting for instructions, the question, conversation history, retrieved passages, and headroom for the answer.

This means a chunk might fit within the embedding limit, yet combining many chunks with conversation history and instructions makes the prompt too long. Conversely, a chat model's large context window is no reason to make huge chunks, because overly large chunks can degrade retrieval precision.

To stay in control:

- Measure token counts of each chunk before embedding.
- Measure total prompt tokens after selecting and formatting passages.
- Set `top-k` caps and a token budget for the context section.
- Prioritize high-relevance evidence, remove duplicates, and trim carefully when needed.
- Retain enough source content for citations without cutting off critical conditions or exceptions.

## Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Embedding system prompts | Vectors mix knowledge content with control directives | Embed only document content and search-helpful context |
| Embedding body text without essential headings | Chunks lose context and become hard to match to the right topic | Prepend heading paths or semantic labels to embedding text |
| Dumping all retrieved documents into the prompt | Noise, higher token cost, and model missing key evidence | Select, filter, rerank, and enforce a context budget |
| Storing sources only in metadata without formatting them for answers | Model lacks readable provenance to cite | Select essential metadata and include source tags in context |
| Putting all metadata into the prompt | Increases tokens and risks exposing technical or sensitive details | Pass only fields needed for comprehension or citations |
| Assuming metadata is automatically embedded | Search results do not reflect metadata fields as expected | Check vector store config; explicitly merge searchable fields into text or use filters |
| Using one identical text string for every purpose | Hard to optimize retrieval, citation, and answer formatting simultaneously | Define clear transformations from Document to embedding input and prompt context |
| Retrieving first and checking permissions later | Sensitive passages may leak into prompts or logs | Enforce access-control filters before returning retrieval results |
| Failing to update embeddings after documents change | Stored vectors and content go out of sync | Manage versions and update or delete records according to the authoritative source |

## Testing Quality of Both Content Types

Embedding content and prompt content must be evaluated with different criteria.

For embedding inputs, prepare a representative question set and verify:

- Do the top-k chunks contain the required evidence?
- Do semantically similar passages with the wrong conditions rank higher?
- Does adding titles, section paths, or domain terms improve retrieval?
- Do chunks preserve conditions, exceptions, negations, figures, and table structure?
- Can you trace back to the original document, page, and version from metadata?

For prompt context, verify:

- Are the selected passages sufficient to answer the question?
- Are irrelevant or conflicting passages distracting the model?
- Are source labels accurate and bound to the right passages?
- Does the model distinguish instructions from document text?
- When sources are insufficient, does the model state limitations instead of fabricating information?
- Does the prompt stay within the token budget and exclude unauthorized data?

When testing changes, log the question, retrieved chunks, formatted prompt content, answer, and source metadata in compliance with data protection policies. This pinpoints whether an error came from chunking, embedding, filtering, prompt formatting, or the generative model. Log access must be restricted and avoid storing unnecessary sensitive data.

## Pre-Production Design Checklist

- [ ] Identified which content is searchable knowledge and which content is instructions for the generative model.
- [ ] Each chunk retains sufficient headings, conditions, and context for independent retrieval.
- [ ] Metadata contains source, version, and fields required for filtering or citation.
- [ ] Verified which text field is actually embedded by VectorStore.
- [ ] Access-control filters are applied before returning Documents to the pipeline.
- [ ] Prompt clearly separates instructions, question, retrieved context, and output requirements.
- [ ] Only necessary metadata is placed into the prompt.
- [ ] Handling is defined when evidence is absent or sources conflict.
- [ ] Measured tokens for embedding inputs and total prompts against their respective limits.
- [ ] Built a test query suite covering retrieval quality, groundedness, and citations.

## Key Takeaways

Content sent to embeddings is designed to represent chunk semantics and help the vector store find relevant passages. Content sent to prompts is designed to help the language model understand the task, question, evidence, and response format. Embedding vectors are artifacts for search; when generating answers, the application places the text of retrieved Documents into the prompt.

In Spring AI, Documents typically carry text and metadata. Text can be prepared for embedding with appropriate headings and context; metadata supports filtering, versioning, and citations. After retrieval, the application or advisor selects and formats Document content into prompt context. Separating these two steps cleanly lets you optimize search accuracy and answer quality while maintaining better control over tokens, permissions, and cost.
