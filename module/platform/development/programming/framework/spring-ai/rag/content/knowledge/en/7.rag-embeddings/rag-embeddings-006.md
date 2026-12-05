# Impact of Text Normalization and Metadata Included in Embeddings

In a **SPRING_AI_RAG** application, the embedding model converts text into vectors so the system can find passages semantically close to a question. Search quality therefore depends directly on the text the model receives. If the content suffers from encoding corruption, missing headings, mixed-in footers, or missing scope information, the resulting vector may misrepresent the document passage. Conversely, stuffing every piece of metadata into the embedding text can add noise to the representation and inflate costs.

Text normalization is the process of cleaning and unifying how content is represented before generating embeddings. Metadata is information describing a document or passage, such as title, document type, version, source, page, and applicability scope. Some metadata is semantically helpful when included in the embedding text; other metadata should be kept separate for filtering, access control, version management, or source citation.

This lesson explains how both decisions affect retrieval, how to design embedding text in a controlled way, and how to validate changes through experiments.

## 1. Embeddings Reflect the Input Text

An embedding model takes a text string and produces a numeric vector. Vectors are used to compare proximity between a question and document passages. The model does not inherently know which document a passage came from, what its title is, which version it applies to, or whether the current user is authorized to read it, unless that information is provided appropriately.

The process can be illustrated simply as follows:

```text
Original document
    |
    v
Extract and normalize text
    |
    +----> Metadata kept separate for filtering and citation
    |
    v
Select semantic content to represent
    |
    v
Embedding model
    |
    v
Vector + metadata in vector store
```

When a user asks a question, the application normalizes the question using compatible rules, creates a query vector, and searches for the nearest vectors. The selected passages are only then assembled into context for the chat model.

A text transformation can alter the resulting vector. For example, removing the heading “Policy applicable to enterprise customers” can strip away cues about the target audience for the content underneath. Stripping Vietnamese diacritics can make two distinct terms hard to tell apart. Adding too many metadata fields such as record IDs, update dates, and system names can cause vectors to reflect repetitive boilerplate rather than content meaning.

Therefore, the goal is neither to make the text as short as possible nor to append the maximum amount of information. The goal is to supply clear, consistent input with enough context to accurately represent the meaning of each chunk.

## 2. Normalizing Text Before Generating Embeddings

Text collected from PDFs, Word files, HTML, emails, or business systems often has inconsistent formatting. Normalization reduces meaningless technical variation while preserving elements valuable for retrieval.

### 2.1. Encoding and Unicode Normalization

A Vietnamese character can be represented by a precomposed character code or a base character combined with diacritic sequences. Two strings that look identical on screen but use different Unicode forms can behave differently during comparison or text processing.

You can normalize Unicode to NFC form to bring equivalent representations into a consistent form. Apply this consistently to both documents and questions. Unicode normalization does not mean stripping Vietnamese diacritics.

For example:

- Preserve diacritics in “bảo hiểm”, “bảo mật”, and “bão”.
- Normalize equivalent Unicode forms to a single representation.
- Do not convert all Vietnamese text to ASCII unless experiments prove that approach benefits your model and domain data.

For multilingual data, preserve characters from other scripts and test edge cases involving proper names, technical symbols, or mixed-language text.

### 2.2. Whitespace and Line Structure Normalization

You can standardize line endings, trim leading/trailing whitespace, and collapse redundant spaces. However, do not merge all lines into a single continuous paragraph.

Headings, lists, tables, and paragraph breaks often carry structural information. For instance, lines such as “Conditions”, “Exceptions”, and “Handling Procedure” should remain separated or be converted into a clear readable structure. Merging them into one long sentence can blur the relationship between labels and values.

For tables, keep column names together with their corresponding values. Instead of embedding isolated numeric cells, convert each row into labeled text:

```text
Customer Type: Enterprise
Shipping Fee: 0 VND
Condition: Orders from 2,000,000 VND
```

The conversion must preserve units, conditions, and relationships across columns accurately.

### 2.3. Cleaning Extracted and OCR Content

PDFs or scanned images can introduce errors such as misrecognized characters, mid-line hyphenated word breaks, headers repeated on every page, or scrambled reading order. These errors degrade embedding quality because the model sees text that differs from the original content.

Common helpful operations:

- Rejoin line-broken words when confirmed to be a layout artifact.
- Remove repeated headers/footers that carry no search value.
- Fix OCR errors using verifiable rules while preserving the original for reference.
- Restore proper reading order across columns and tables.
- Preserve headings, captions, units of measurement, and meaningful warning notices.

Do not automatically strip all short lines, symbols, or numbers. An error code, clause number, version number, or standard reference code may be the exact information users search for.

### 2.4. Handling Case and Punctuation

Lowercasing can reduce unnecessary variation in general prose. However, some domains contain acronyms, identifiers, Java class names, environment variables, and product codes that are case-sensitive.

For example, strings like ``JWT``, ``HTTP``, ``spring.ai.vectorstore``, or ``RAG-API-401`` may need to remain intact. Hyphens, dots, underscores, and colons can also be part of identifiers.

Do not strip all punctuation under a blanket rule. Punctuation separates sentences, conditions, lists, and technical expressions. Normalize only formatting differences that truly do not alter meaning.

### 2.5. Removing Boilerplate and Unhelpful Content

A document may contain banners, copyright notices, navigation menus, or identical footers on every page. These repeated blocks can occupy substantial space in embeddings and make distinct chunks appear artificially similar.

Repeated sections can be removed once clearly identified as layout chrome. Be cautious with passages that repeat yet carry business meaning, such as security warnings, general applicability clauses, or intentionally restated definitions. Removing them can leave a chunk without necessary context.

### 2.6. Content-Type-Specific Normalization

Do not apply the exact same rule set to every document. Some examples:

| Content Type | Keep or Process | Risk of Over-Cleaning |
|---|---|---|
| Policy documents | Titles, clauses, scope, effective dates, exceptions | Losing conditions or confusing versions |
| Technical documentation | API names, error codes, versions, code snippets, and configs | Corrupting identifiers or syntax |
| Data tables | Column names, units, row-column relationships | Numbers losing meaning |
| OCR documents | Reading order, headings, captions, line-broken words | Corrupted or missing content |
| FAQs | Question-answer pairs and topics | Answers detached from questions |
| Emails or meeting notes | Speaker roles, timestamps, and necessary topics | Losing conversational context or exposing personal data |

## 3. Metadata Can Affect Embeddings in Two Ways

Distinguish clearly between two mechanisms:

1. **Metadata kept separate:** stored alongside the document for filtering, authorization, version control, displaying sources, or linking back to the original location. These fields are not necessarily converted into text for embedding.
2. **Metadata included in embedding text:** selecting fields with semantic value and prepending or combining them with chunk content before generating vectors. This enables vectors to capture topic, document type, or business scope.

In Spring AI, ``Document`` separates text content and metadata into distinct parts. How a vector store or integration generates embeddings from a ``Document`` depends on the implementation and version. Do not assume all entries in the metadata map are automatically appended to the embedding text. If you want a metadata field to influence the vector, explicitly construct input text containing that field and verify the data path in your specific version.

### 3.1. Semantic Metadata Worth Considering

Fields that help the model understand what a chunk is about:

- Document title or topic name.
- Chapter, section name, or nearest heading above the chunk.
- Content type, such as guide, policy, FAQ, or API reference.
- Product, service, component, or business domain name.
- Target audience, when the audience is part of the content's meaning.
- Workflow name or domain terminology necessary to understand the excerpt.

For example, a chunk containing only “The default retention period is 30 days” lacks context. When title and section are added, the embedding content can become:

```text
Document: Data Retention Policy
Section: Application Logs
Content Type: Operational Policy

Content:
The default retention period for application logs is 30 days to support incident investigation.
```

The “Application Logs” detail distinguishes this passage from policies covering customer records, backups, or transaction data. The selected metadata adds meaningful context instead of mere technical IDs.

### 3.2. Metadata Typically Kept Separate for Filtering or Management

Some fields primarily serve conditional queries, identification, or operations:

| Metadata Field | Common Purpose | Include in Embedding? |
|---|---|---|
| ``tenant_id`` | Isolate data by customer/organization | Keep separate and filter server-side |
| ``access_roles`` | Read access control | Keep separate; never substitute vectors for authorization checks |
| ``document_id`` | Document identification and updates | Usually keep separate |
| ``source_uri`` | Open original source or cite | Keep separate; meaningful source names may go in text |
| ``page_number`` | Locate citation position | Keep separate for accurate display |
| ``version`` | Filter document version | Keep separate for filtering; include version labels in text only if relevant to queries |
| ``effective_from``, ``effective_to`` | Check validity period | Keep separate for time-based filtering |
| ``ingested_at`` | Track ingestion timestamp | Usually keep separate |
| ``checksum`` | Detect content changes | Keep separate |
| ``embedding_profile`` | Track rules and model that generated vectors | Keep separate for index management |

Do not put tenant IDs, permission lists, tokens, secrets, or personal data into embedding text simply because they exist in metadata. These fields rarely help semantic search and can leak information if content is sent to an external embedding service.

More importantly, embedding tenant or permission information inside a vector does not create a security boundary. The application must enforce filters based on authenticated identity server-side or use appropriate data isolation. Do not rely on similarity scores or prompts to block unauthorized access.

## 4. Designing Structured Embedding Text

When selecting metadata to include in embeddings, define a consistent text template. Field labels help the model distinguish which value is the title, section, product, or main content. Do not concatenate unlabelled values into a confusing string.

A simple template:

```text
Title: {title}
Section: {section}
Document Type: {document_type}
Product: {product_name}

Content:
{normalized_chunk}
```

Not every field needs to appear in every document. If a field is empty, omit that label instead of generating “Product: null” or “Section: unknown” lines repeated across thousands of chunks. Normalized values should be concise and meaningful to a human reader.

For example, consider two chunks:

**Chunk A**

```text
Title: Payment Integration Guide
Section: Webhook Verification
Document Type: Technical Guide

Content:
The server must verify the webhook signature before processing payment events.
```

**Chunk B**

```text
Title: Payment Integration Guide
Section: Refund Processing
Document Type: Technical Guide

Content:
Only issue refunds after verifying the transaction status and requester permissions.
```

If only the short body text were embedded, both chunks could lack distinguishing context when a query merely asks about “verifying before processing.” Title and section clarify each chunk's scope. However, adding metadata also increases token count and can make chunks from the same document look more similar to one another. Measure the impact instead of assuming more fields are always better.

### 4.1. Keeping Metadata Consistent at the Chunk Level

When splitting a document into multiple chunks, each chunk usually needs to inherit document-level metadata such as source ID, version, document type, tenant, and validity status. Chunk-level metadata can add page, section, or start-end offsets.

Avoid bugs where a chunk extracted from a page of document A receives metadata from document B due to misaligned joins. Define clear rules for inherited metadata, chunk-specific metadata, and how to handle chunks that span section or page boundaries.

If a chunk spans multiple distinct sections, consider re-splitting or listing multiple section labels explicitly. Do not assign a single heading when it no longer represents the entire content.

### 4.2. Retaining Originals Alongside Normalized Versions

Do not overwrite original documents with cleaned text. You should store or be able to reproduce:

- Source file and raw content.
- Post-extraction text.
- Normalized text.
- Final text used for embedding.
- Source metadata and normalized metadata.
- Normalization pipeline version and embedding profile.

This helps investigate bad retrieval results, compare behavior before and after changes, and rebuild indexes when needed.

## 5. Applying This in a Spring AI Pipeline

Spring AI provides ``Document`` to represent content with metadata and ``VectorStore`` to store and search documents. When integrating, determine precisely which string is used to generate embeddings.

The illustrative example below constructs embedding text from selected semantic fields while keeping operational metadata separate:

```java
String normalizedChunk = normalizer.normalize(extractedChunk);

String embeddingText = """
        Title: %s
        Section: %s
        Document Type: %s

        Content:
        %s
        """.formatted(title, section, documentType, normalizedChunk);

Map<String, Object> metadata = Map.of(
        "document_id", documentId,
        "source_uri", sourceUri,
        "page_number", pageNumber,
        "tenant_id", tenantId,
        "version", documentVersion,
        "normalization_profile", "vi-text-v2",
        "embedding_profile", "rag-embedding-v1"
);

Document document = new Document(embeddingText, metadata);
vectorStore.add(List.of(document));
```

This is a conceptual example; constructors and bean wiring depend on the Spring AI version. In a typical setup, the vector store reads the ``Document`` content to generate embeddings and persists the attached metadata. Check your specific implementation to confirm whether it uses the metadata map during embedding. Explicitly building ``embeddingText`` ensures selected semantic fields clearly appear in the embedding input.

At query time, normalize the question with matching rules and construct a vector store query:

```java
String normalizedQuestion = normalizer.normalizeQuery(question);

SearchRequest request = SearchRequest.builder()
        .query(normalizedQuestion)
        .topK(5)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Search and metadata filter syntax may vary across versions. When filtering by tenant, validity status, or access permissions, build filter conditions from server-side authenticated identity. Never accept tenant or permission values directly from user question text.

In production applications, separate responsibilities into testable components:

1. **Text extractor:** reads PDFs, HTML, Word, or other sources and retains needed structure.
2. **Normalizer:** standardizes Unicode, whitespace, layout, and extraction artifacts per profile.
3. **Metadata mapper:** produces document-level and chunk-level metadata from trusted sources.
4. **Embedding text builder:** selects and formats semantic fields into embedding content.
5. **Indexer:** generates embeddings and writes vectors and metadata to the vector store.
6. **Retriever:** normalizes queries, applies permission filters, and retrieves candidate chunks.
7. **Citation resolver:** uses source and location metadata to build verifiable citations.

These components make text observable before and after normalization and pinpoint which change affected retrieval results.

## 6. Common Design Mistakes

| Mistake | Impact | How to Handle |
|---|---|---|
| Stripping Vietnamese diacritics in bulk | Blurs distinctions between words and degrades semantic quality | Preserve diacritics; only test removal when an evaluation set proves benefit |
| Stripping titles and headings | Chunks lose topic and scope | Inherit the nearest heading or prepend section labels to embedding text |
| Removing all numbers and punctuation | Loses error codes, versions, conditions, and units | Keep meaningful identifiers, figures, and punctuation |
| Concatenating all metadata into content | Adds vector noise, inflates tokens, and risks putting sensitive data into embeddings | Select semantically useful fields; keep operational metadata separate |
| Assuming the metadata map is automatically embedded | Missing semantic context even though metadata is stored | Check the implementation and build embedding text explicitly when needed |
| Using metadata instead of permission filters | Risks returning out-of-scope documents | Filter server-side or isolate data before passing results to the model |
| Inconsistent document and query normalization | Vector distances can shift unexpectedly | Use compatible profiles and test both paths |
| Changing profile while keeping old vectors | Index holds vectors generated under conflicting rules | Version profiles and re-index whenever embedding inputs change |
| Removing repeated content without checking | Loses warnings or shared applicability clauses | Only strip layout elements confirmed to be redundant |

An especially hard-to-spot mistake is normalization that makes text look cleaner while stripping away information decisive for the answer. For instance, removing the phrase “applies only to test environments” can cause a chunk to be mistaken for a production rule. Post-normalization quality checks therefore require both human review and representative evaluation queries.

## 7. Measuring Impact Through Controlled Experiments

You cannot conclude one normalization profile is better just by inspecting vectors or a handful of search results. Use the same document set, question set, and embedding model to compare variants.

### 7.1. Creating Controlled Variants

You can start with four configurations:

| Variant | Content Sent to Embedding | Purpose |
|---|---|---|
| A — Baseline | Near-raw extracted text | Comparison baseline |
| B — Normalized | Text with normalized Unicode, whitespace, and layout fixes | Measure normalization impact |
| C — Contextual | Normalized text plus title and section | Measure structural context impact |
| D — Selected metadata | Configuration C plus selected semantic fields such as document type or product | Measure benefit of selected metadata |

Hold chunk size, overlap, embedding model, metric, top-k, and the question set constant within a comparison run. Changing multiple factors simultaneously makes it hard to identify which change caused the difference.

### 7.2. Evaluating Retrieval Quality

Prepare questions and ground-truth evidence chunks verified by domain experts. Measure at least:

- **Recall@k:** proportion of questions where needed evidence chunks appear in the top-k.
- **Precision@k:** proportion of top-k results that are truly relevant.
- **MRR or nDCG:** priority ranking of important results.
- **Scope accuracy:** whether results match the right audience, product, version, and applicability scope.
- **Filter correctness:** whether results respect tenant and access permissions.

A profile may raise Recall@k while lowering Precision@k if many chunks sharing the same heading cluster together. Examine both result quality and ordering, not just the count of retrieved documents.

### 7.3. Evaluating the Final Answer

After selecting a retrieval configuration, test its effect on the chat model's answers:

- Correctness and completeness of the answer.
- Degree to which each claim is supported by evidence.
- Accuracy of citations and source locations.
- Ability to recognize missing evidence and abstain appropriately.
- Latency, token counts, and cost of embedding/retrieval/generation.

Metadata included in embeddings can help retrieve the right topic, but it does not automatically guarantee the chat model cites sources accurately. Citations must still be constructed from stored source metadata and verified against actual content.

### 7.4. Testing Challenging Query Cases

The evaluation set should include:

- Questions using synonyms or wording different from headings.
- Questions containing codes, API names, version numbers, and symbols.
- Vietnamese questions searching English documents, or vice versa.
- Documents containing adjacent sections with different applicability scopes.
- Old and new documents with similar content.
- Questions with no answer in the store.
- Users authorized to access only a subset of documents.

Split the dataset into a development set and a held-out test set. Use the development set to tune profiles; use the test set to confirm final results and avoid overfitting to known questions.

## 8. Managing Normalization Versions and Re-Indexing

Text normalization and metadata formatting are part of the embedding generation process. When these rules change, new vectors may no longer be semantically compatible with old vectors, even if the embedding model stays the same.

Record the following for every indexing run:

- Parser or extractor version.
- Normalization profile version.
- Metadata selection rules and embedding text template version.
- Embedding model name, version, and dimensions.
- Chunking configuration, overlap, and data filters.
- Source document version and indexing timestamp.

When changes only affect operational metadata kept separate, updating metadata alone may suffice if the vector store supports it and embedding content did not change. When normalized content, semantic fields concatenated into embedding text, chunking, or the embedding model change, regenerate vectors for affected chunks. Never mix old and new vectors without a compatibility plan and version control.

The update workflow must ensure there is no window where the application accidentally queries a partially built index. You can create a new index under the new profile, verify record counts and retrieval quality, and then switch the application to the new index. Deleting the old index should follow system retention and recovery policies.

## 9. Practical Selection Guidelines

When deciding whether to normalize or include metadata in embeddings, ask yourself:

1. Does this information help distinguish a chunk's meaning relative to user questions?
2. Is the information stable and reliable in the source data?
3. Can it be handled better via metadata filters instead of similarity search?
4. Would including it in embeddings expose sensitive data or inflate costs?
5. Can its benefit be measured using a benchmark query and evidence set?
6. Can vectors be regenerated whenever normalization rules or metadata templates change?

Good normalization removes unnecessary technical variation while preserving meaning. Good metadata adds helpful context to embeddings while supporting filtering, authorization, and source tracking in the right place. When both are cleanly separated, versioned, and evaluated in controlled experiments, a RAG pipeline retrieves more accurate scope, produces more trustworthy citations, and preserves experimental reproducibility.
