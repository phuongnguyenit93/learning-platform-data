# Choosing Chunk Size Based on Content Structure and Retrieval Needs

In a Retrieval-Augmented Generation (RAG) application, chunk size directly determines which evidence the system finds and how much information the language model receives to answer. Chunks that are too large often contain irrelevant content; chunks that are too small can lose definitions, conditions, or relationships between ideas. Therefore, you should not choose chunk size based solely on a single fixed number.

In the **SPRING_AI_RAG** module, document splitting must be designed alongside source data structure, the embedding model, retrieval strategy, and context budget. The goal is to produce units independent enough for search while preserving the meaning needed for the model to use the evidence accurately.

## 1. What Does Chunk Size Determine?

A chunk is the unit of content passed into embedding and indexing. When a user asks a question, the retriever finds relevant chunks and places their content into the context. Chunk size impacts both stages:

- **Searchability:** the more focused a chunk is on a single topic, the better chance the embedding has of representing that topic accurately. Chunks containing multiple topics can produce vectors that are not distinctive enough for specific questions.
- **Evidence completeness:** a chunk needs to preserve enough explanatory sentences, conditions, exceptions, and references for a reader to understand the content.
- **Result count:** for the same document, smaller chunks create more searchable units; larger chunks create fewer units.
- **Context length:** each chunk placed into the prompt consumes part of the token budget. Chunk size and result count together determine how much text the model must process.
- **Cost and latency:** more chunks increase the number of embeddings to generate, vectors to store, and search workload; larger chunks increase input tokens sent to the generative model.

You can picture the trade-off as follows:

~~~text
SMALL CHUNKS
+ Focused content, granular retrieval
+ Easy to filter out irrelevant parts
- Easy to separate definitions, conditions, or exceptions
- Increases chunk, vector, and metadata counts

LARGE CHUNKS
+ Preserves contiguous surrounding context
+ Reduces the number of units to index
- Likely to contain multiple unrelated topics
- Consumes context tokens and can dilute evidence
~~~

There is no single optimal size for all documents. An operational guide, a contract, a pricing table, and a source code repository all have different structures. The same size may work well for paragraph-based prose while breaking relationships between table rows or between a function and its declaration.

## 2. Choose Structural Units Before Choosing Token Counts

A good starting point is identifying the natural units of information in the document. This structure typically appears through headings, sections, paragraphs, workflow steps, clauses, table rows, or code blocks.

| Content Type | Preferred Unit | What Must Stay Together |
|---|---|---|
| Guides and articles | Headings, sections, and related paragraphs | Topic, explanation, examples, and notes |
| Operational procedures | One step or a group of dependent steps | Entry conditions, actions, and outcomes |
| Policies and contracts | One clause or group of related clauses | Definitions, conditions, exceptions, and cross-references |
| Q&A / FAQ | One question with its complete answer | Question, answer, and applicability conditions |
| Data tables | One row or group of rows sharing column headers | Column names, units, values, and footnotes |
| Source code | One class, method, or self-contained logic block | Class name, signature, body, data types, and related comments |
| API technical docs | One endpoint or API operation | HTTP method, path, parameters, schema, and responses |

For example, consider a structured document:

~~~text
3. Expense Approval Procedure
   3.1. Conditions
        Only valid requests may be submitted for approval.
   3.2. Steps
        Step 1: Employee creates the request.
        Step 2: Manager reviews.
        Step 3: Finance department confirms.
   3.3. Exceptions
        Expenses exceeding the limit require approval from an authorized executive.
~~~

If you slice strictly by a character limit without respecting structure, the system could produce a chunk containing only the sentence "Expenses exceeding the limit require approval from an authorized executive" without knowing which limit or procedure is being discussed. Splitting by section keeps headings and related content together.

### Structure Is the Primary Boundary, Size Is the Guardrail

Split by semantic boundaries first, then apply token limits to prevent overly long chunks. If a section is smaller than the limit, keep the section intact. If the section is too long, split further by paragraphs, lists, or sentences. Only if a single paragraph is still too long should you fall back to controlled token or character splitting.

A hierarchical strategy is often effective:

1. Split the document by chapters or top-level headings.
2. Within each section, split by paragraphs, lists, or business units.
3. If a unit exceeds the limit, split further by sentences or tokens.
4. Retain the heading, section path, and source metadata on every chunk.
5. Inspect boundary chunks to verify that no conditions or meanings were lost.

Do not isolate a heading into a separate chunk if the heading is needed to understand its child chunks. You can repeat the heading or section path inside the chunk content, or store it in metadata so context can be reconstructed at retrieval time.

## 3. Measuring Size in Tokens and Understanding Limits

A token is the unit a model uses to process text. Token counts do not map at a fixed ratio to word counts or character counts. Vietnamese text, source code, URLs, tables, and identifier strings can all tokenize differently.

Therefore, when configuring chunk size, distinguish between:

- **Character count:** easy to compute and used by some splitters, but only a rough approximation of model input length.
- **Token count:** more accurately reflects the amount of text an embedding or generative model has to process.
- **Semantic length:** the amount of information required to understand a complete idea. This is a structural factor that cannot be replaced entirely by a token number.

Two token limits must also be distinguished. The embedding model has its own input limit; the generative model has its own context limit. A chunk valid for the embedding model can still occupy too much context when the retriever fetches multiple chunks at once.

The prompt budget can be expressed conceptually as:

~~~text
Available context tokens
  = Generative model input limit
  - System instruction tokens
  - Question and conversation history tokens
  - Answer reservation tokens
  - Buffer for formatting and overhead
~~~

### Budget Calculation Example

Suppose the generative model's input limit is 16,000 tokens. The system prompt and conversation history use 2,000 tokens, the question uses 300 tokens, 2,000 tokens are reserved for the answer, and 700 tokens are reserved for formatting and padding. The remaining budget for retrieved content is:

\[
16,000 - 2,000 - 300 - 2,000 - 700 = 11,000 \text{ tokens}
\]

If the retriever fetches 5 chunks averaging 1,500 tokens each, the total retrieved content is roughly 7,500 tokens and fits within the assumed budget. If it fetches 10 chunks of the same length, the total reaches 15,000 tokens and exceeds the budget. This is only an illustrative example; in production, measure actual tokens with the tokenizer matching the active model.

## 4. Size, Overlap, and Continuity of Meaning

**Overlap** is content repeated between two adjacent chunks. Its purpose is to reduce the risk of key information being split right at a boundary, leaving both chunks missing essential pieces.

For example, consider a three-sentence passage:

~~~text
Chunk A:
The employee creates a request on the internal portal.
The direct manager reviews the details and budget.

Chunk B:
The direct manager reviews the details and budget.
The finance department confirms amounts exceeding the limit.
~~~

The second sentence is repeated to preserve the link between the review step and the confirmation step. However, excessive overlap inflates repeated tokens, vector counts, storage size, and the chance of the retriever returning near-duplicate passages.

Determine overlap based on how the document is split:

- For text with clear paragraph boundaries, prioritize keeping paragraphs or sections whole; overlap can be low or unnecessary if units are already self-contained.
- For long content split across sentences, repeat a few sentences or a portion of tokens to preserve the line of reasoning.
- For tables and source code, preserve column headers, function signatures, or relevant declarations; pure token overlap is often insufficient.
- For clause-based chunks, prioritize copying required headings and definitions rather than repeating arbitrary prose.

Overlap cannot fix a structurally flawed splitting strategy. If an exception applies across multiple clauses, repeating a few boundary tokens is not enough; preserve reference links or include the relevant definition in the chunk.

## 5. Tuning Size by Question Type and Retrieval Needs

User queries determine which units of information the system needs to find. Examine real query patterns rather than relying solely on generic examples.

| Question Type | Retrieval Need | Chunking Guidance |
|---|---|---|
| Factoid lookup | Locate the sentence or passage containing the fact | Relatively small chunks with heading and source |
| Concept explanation | Need the definition plus its explanation | Keep the full section or related paragraph group intact |
| Multi-step procedure | Need sequence and relationships between steps | Keep the entire procedure or a group of dependent steps |
| Comparison | Need compared items alongside criteria | Keep comparison sections and criteria headings together |
| Conditions and exceptions | Need the rule together with applicability limits | Keep clauses, definitions, and related exceptions together |
| Multi-source synthesis | Need multiple pieces of evidence from different locations | Chunks can be smaller, combined with multi-hit retrieval and synthesis |

For example, the question "What is a department head's approval limit?" might only need a short passage containing the exact amount and role. The question "Describe the entire expense approval workflow and its exceptions" requires multiple connected passages. If all chunks are tiny, the retriever may grab a number while missing its applicability condition. If all chunks are huge, search results will contain lots of extraneous text.

For synthesis queries, you do not necessarily have to enlarge chunks to cram an entire topic into one unit. You can retrieve multiple related smaller chunks, then sort and merge the context. The key is retaining metadata that identifies chunks belonging to the same document, section, or version.

## 6. Choosing Size by Document Type

### Guides and Articles

Prefer splitting by headings and paragraphs. Each chunk should generally hold one main idea along with its necessary explanation or example. If a section covers multiple independent topics, split by subsections. If a section is short yet depends on an earlier definition, include the heading path or definition in the chunk content.

### Policies, Regulations, and Contracts

Prioritize clauses and sub-clauses. Keep article numbers, titles, definitions, and exceptions together. When a clause cross-references another section, retain reference metadata or fetch the linked passage during context assembly. Never split a sentence containing a condition and an exception into two chunks such that retrieval returns only half the rule.

### Tables and Structured Data

A table row without column headers is hard to interpret on its own. When splitting tables, repeat column headers and retain units of measurement, filters, or footnotes applying to the rows. If a row spans multiple columns describing a relationship, do not arbitrarily split individual cells into independent chunks.

Example:

~~~text
Table: Approval Limits by Role
Unit: million VND

| Role | Max Limit | Next Approval Level |
| Team Lead | 20 | Department Head |
| Department Head | 100 | Director |
~~~

A chunk containing the row `Department Head | 100 | Director` must retain the table name and the unit "million VND." Without those two pieces of context, the number 100 can be misinterpreted.

### Source Code and API Docs

Prefer splitting by class, method, or endpoint. Keep declarations together with the required body, package name, or parent class if needed to understand meaning. For APIs, one unit should contain the method, path, parameters, schema, and corresponding responses. Avoid splitting a method between its signature and body whenever possible.

### Questions and Answers

Keep the question together with its answer, applicability conditions, and source. If an answer is very long, split along logical parts of the answer while repeating the question or heading so every chunk remains self-explanatory.

## 7. Combining Structure and Token Limits in a Spring AI Pipeline

Spring AI provides Document processing components and splitters to prepare data before storing it in a `VectorStore`. Depending on the version and splitter type, configuration details can vary. A token-based splitter helps cap length, while a structure-aware preprocessor preserves headings, paragraphs, or clauses.

Treat the splitting pipeline as a sequence of steps with distinct responsibilities:

~~~text
Document Source
     |
     v
Read and normalize content
     |
     v
Detect structure
(headings, paragraphs, tables, clauses, code)
     |
     v
Split by semantic units
     |
     v
Check token limits
     |
     +---- If too long: split further in a controlled way
     |
     v
Attach headings and source metadata
     |
     v
Validate chunk quality
     |
     v
Embed and save to VectorStore
~~~

The configuration example below merely illustrates decisions the application needs to manage. These are not official Spring AI property names or standard configuration APIs:

~~~yaml
chunking:
  strategy: structure_then_token_limit
  target_tokens: 700
  max_tokens: 900
  overlap_tokens: 80
  preserve_headings: true
  repeat_table_headers: true
  preserve_code_blocks: true
  attach_source_metadata: true
~~~

The numbers in this example are neither defaults nor universal recommendations. Tune them according to your tokenizer, embedding model, source documents, query types, and evaluation results. For documents with short semantic units, the splitter can produce chunks shorter than the target. For overly long sections, it must split further so the maximum limit is not exceeded.

A processing workflow can be expressed in Java pseudocode:

~~~java
// Pseudocode describing processing order, not a specific Spring AI API.
List<Document> documents = documentReader.read();

List<Document> normalized = normalizeAndPreserveSource(documents);

List<ContentUnit> units = structureParser.extractUnits(normalized);

List<Document> chunks = new ArrayList<>();
for (ContentUnit unit : units) {
    List<String> parts = tokenAwareSplitter.split(
        unit.text(),
        targetTokens,
        maxTokens,
        overlapTokens
    );

    for (String part : parts) {
        chunks.add(createChunk(
            part,
            unit.headingPath(),
            unit.sourceMetadata()
        ));
    }
}

validateChunks(chunks);
vectorStore.add(chunks);
~~~

In real implementations, verify how the splitter preserves metadata and handles empty content, tables, special characters, and oversized documents. If the splitter returns new `Document` instances, confirm that source and access-control fields remain intact. This check is especially critical when metadata restricts retrieval by tenant or permission group.

## 8. Evaluating Chunk Size With Real Query Data

Do not settle on a chunk size based on gut feeling from reading a few examples. Prepare a representative question set reflecting how users actually search, paired with source passages marked as valid evidence. The evaluation set should cover fact lookups, explanations, procedures, conditions, exceptions, comparisons, and unanswerable questions outside the knowledge base.

You can compare multiple configurations on the same dataset:

| Test Configuration | Target Size | Overlap | Purpose |
|---|---:|---:|---|
| A | 350 tokens | 0 | Test fine-grained retrieval |
| B | 700 tokens | 70 tokens | Test balance between detail and context |
| C | 1,000 tokens | 100 tokens | Test long-context retention |
| D | Structure-based, max 900 tokens | At boundaries | Evaluate semantics-first strategy |

These are illustrative test configurations, not a conclusion that one config outperforms another. Keep the embedding model, vector store, retrieval parameters, generative model, and question set identical across comparison runs so results reflect changes in the splitting strategy.

### Metrics to Track

- **Recall@K:** whether chunks containing required evidence appear within the top K results.
- **Precision@K:** proportion of the top K results that are genuinely relevant to the question.
- **MRR or nDCG:** evaluates the ranking position of relevant results.
- **Context precision:** proportion of content in the context that is useful for the question.
- **Context recall:** extent to which the context covers all evidence needed to answer.
- **Faithfulness:** whether the answer stays grounded in provided evidence or introduces unsupported claims.
- **Citation correctness:** whether citations point to the right source and passage supporting the statement.
- **Latency and cost:** retrieval time, prompt tokens, output tokens, and embedding or generation costs.

Do not optimize a single metric in isolation. Small chunks can improve locating a specific sentence while hurting context completeness. Large chunks can boost context recall while dragging in extraneous content. Evaluate retrieval quality, answer quality, and cost together.

### Reading Results to Tune

| Symptom | Possible Cause | Adjustment |
|---|---|---|
| Found the right topic, missing conditions | Chunks sliced too tightly to sentences or sub-items | Expand semantic unit; keep conditions and exceptions together |
| Results contain lots of irrelevant text | Chunks span multiple topics | Split by headings or smaller paragraphs |
| Found only part of a procedure | Procedure split into isolated steps | Keep dependent step groups together or fetch multiple chunks from the same section |
| Table returns numbers without units | Chunks lack headers or footnotes | Repeat column headers, table titles, and units |
| Heavy duplicate results | Large overlap or near-identical chunks | Reduce overlap, deduplicate, or group results by source |
| Context exceeds budget | Long chunks or retrieving too many hits | Cap total tokens, lower K, or rerank and filter |
| Answers lack citations | Source metadata lost during splitting | Preserve document ID, page, section, and source path |

## 9. Optimizing Cost and Performance

Chunk count affects indexing cost. For a fixed document, shrinking chunk size usually increases chunk count, embedding calls, and stored vectors. Overlap also increases repeated content. Conversely, overly large chunks inflate context tokens per query and degrade answer quality, leading to retries or extra model calls.

Key factors include:

- **Embedding cost:** number of new chunks and how often embeddings must be regenerated when documents change.
- **Vector store capacity:** vector count, vector dimensions, metadata, and stored text.
- **Retrieval cost:** candidate count, filter evaluations, merging, and reranking.
- **Generative model cost:** total context tokens and output tokens.
- **Latency:** time spent reading, splitting, embedding, retrieving, reranking, and generating answers.

Optimize around the document lifecycle. When a minor section changes, the system can update only the chunks belonging to that section if proper identifiers and sync mechanisms exist. Re-splitting and re-embedding the entire repository on every minor edit drives costs up dramatically. Conversely, updating a chunk without removing its stale vector creates duplicates or serves outdated versions.

You can reduce costs by:

1. Indexing only content with retrieval value, stripping repeated headers/footers and empty sections.
2. Splitting by structure to avoid creating meaningless tiny chunks.
3. Picking just enough overlap for the document type.
4. Using hashes or versions to detect unchanged content and skip unnecessary re-embedding.
5. Capping total context tokens rather than capping chunk count alone.
6. Applying reranking on a moderate candidate pool after enforcing permission filters.
7. Tracking cost per successful answer, not just cost per model call.

Never shrink chunk size or count purely to cut costs if it drops essential evidence. A wrong business answer can cost far more in remediation than the tokens saved.

## 10. Common Splitting Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one size for all document types | Tables, contracts, and source code get cut across structural boundaries | Choose strategies per content type |
| Splitting by characters without checking tokens | Chunks may exceed model limits or be too short | Measure with the corresponding tokenizer whenever possible |
| Cutting between conditions and exceptions | Model receives incomplete evidence | Keep clauses and exceptions in the same unit |
| Dropping headings when splitting sections | Chunks lose topic context and are harder to retrieve | Repeat headings or store heading paths |
| Excessive overlap | Inflates vectors, tokens, and duplicate hits | Evaluate overlap using a query set |
| Losing source metadata | Unable to cite sources or update exact chunks | Inherit document ID, version, page, and section |
| Losing permission metadata | Risk of retrieving out-of-scope data | Enforce tenant and ACL checks on every chunk |
| Evaluating only the final answer | Cannot tell whether an error lies in chunking or retrieval | Save and evaluate retrieved chunks separately |

A good chunk has enough context to be understood, enough focus to be searchable, and enough provenance to be verifiable. Size is only part of quality; splitting logic, metadata, the embedding model, and retrieval strategy all shape the final result.

## 11. Workflow for Choosing Chunk Size on a New Data Source

When onboarding a new document type into RAG, follow this sequence:

1. **Survey the source:** identify formats, languages, structure, lengths, tables, images, and repeated sections.
2. **Identify semantic units:** choose headings, paragraphs, clauses, table rows, methods, or endpoints as initial boundaries.
3. **Check model limits:** verify the embedding model's input limit and the generative model's context budget.
4. **Create candidate configurations:** vary target size, max limit, and controlled overlap.
5. **Inspect chunks manually:** check the shortest chunks, longest chunks, boundary chunks, and chunks with conditions or tables.
6. **Evaluate retrieval:** run the sample question set and inspect evidence in top K along with relevant metrics.
7. **Evaluate answers and cost:** check groundedness, citations, latency, tokens, and cost.
8. **Finalize config per source type:** record the configuration, splitter version, and embedding model for reproducibility.
9. **Monitor post-deployment:** watch failed queries, data drift, and user feedback to tune further.

Persist fields such as **chunk_id**, **document_id**, **document_version**, **chunk_index**, heading path, estimated token count, splitter version, and embedding model. These fields allow comparing results across configuration changes and tracing any answer back to the exact source passage.

## 12. Example Selection for an Expense Approval Policy

Suppose an enterprise has an expense approval policy containing definitions, role-based limits, processing steps, exceptions, and forms. Users commonly ask three groups of questions: specific limits, how to execute the workflow, and exception handling.

You might structure splitting as follows:

| Document Section | Splitting Approach | Rationale |
|---|---|---|
| Definitions | One definition or group of related definitions | Keeps terminology clear for interpretation |
| Role-based limits | One row with table title and unit | Accurately retrieves role and figure |
| Workflow | A group of related steps, split further if too long | Preserves sequence and responsibilities |
| Exceptions | A condition with its outcome and approval level | Avoids separating exceptions from rules |
| Forms | A group of fields with descriptions and required rules | Preserves relationships between data fields |

After indexing, test the question "What is the maximum expense a department head can approve?" and verify that the returned chunk includes the table title, role, amount, and unit. Next, test "How are expenses exceeding the limit handled?" and confirm the context contains both the over-limit condition and the next approval tier. Finally, test a synthesis question about the entire workflow and verify the retriever gathers all necessary steps without pulling in excessive noise.

If limit questions repeatedly return a long passage mixing multiple policies, split the table into smaller units while retaining titles and units. If exception questions lack applicability conditions, expand the chunk unit to keep conditions and outcomes together. If synthesis questions require multiple chunks, adjust the retrieval strategy and context budget rather than enlarging every chunk globally.

Choosing chunk size is a decision grounded in source structure and required evidence. When you prioritize semantic units, enforce token limits, and evaluate with real questions, a Spring AI RAG pipeline produces chunks that are easier to retrieve, retain sufficient context, and use both embedding and context budgets more effectively.
