# Limitations of Embeddings with Identifiers, Numbers, Negation, and Context

Embeddings help Spring AI find passages whose meaning is close to a query, even when both sides use different wording. However, an embedding is a lossy numeric representation. It is optimized to capture semantic relationships in training data, not to preserve every character verbatim, perform arithmetic calculations, or execute logical reasoning over individual sentences.

This matters especially when the knowledge base contains product SKUs, account numbers, software versions, IP addresses, operational metrics, negation conditions, or context-dependent conversational questions. Two passages can be close in topic yet differ by a single character, a minus sign, a unit, or a negation word. If a system relies solely on vector similarity, it may return a document that looks highly relevant while being wrong on the decisive detail.

This lesson analyzes four common groups of limitations and how to design controlled retrieval using `EmbeddingModel`, `VectorStore`, metadata, keyword search, and quality evaluation in Spring AI.

## 1. Embeddings represent meaning, not every exact detail

An embedding model takes text and converts it into a fixed-dimensional vector. This process lets the model place semantically related texts in regions with specific geometric relationships. It also compresses a great deal of textual detail into a sequence of numbers, so a vector cannot be treated as a copy from which the original text can be recovered verbatim.

```text
Original text
    │
    ▼
Tokenizer and EmbeddingModel
    │
    ▼
Fixed-dimensional numeric vector
    │
    ▼
Compare with query vector
    │
    ▼
Chunks ranked by metric
```

Embeddings can capture that "sign in", "user authentication", and "đăng nhập" are topically related. That does not mean they will always cleanly distinguish `SRV-02` from `SRV-20`, `30 seconds` from `300 seconds`, or "permitted" from "not permitted".

Representational capability also depends on the tokenizer, model architecture and training data, language, phrasing, text length, and surrounding context. Rare details or meanings tied to internal enterprise conventions generally require complementary search mechanisms.

Therefore, ask: which parts of a query need semantic understanding, which need exact matching, which need structured comparison, and which need contextual relationship resolution? Each type of signal should be handled by the right mechanism.

## 2. Limitations with identifiers and exact character strings

### 2.1. Identifiers rarely carry natural semantics

Identifiers are designed to uniquely identify an entity according to system rules. Examples:

- Product code: `SKU-AX19-0042`.
- Device code: `GW-HCM-02`.
- Ticket ID: `INC-2026-01873`.
- Customer ID: `CUS-009184`.
- Version: `2.10.3`.
- Commit hash: `8f3a91c2`.
- IP address: `10.24.8.17`.
- UUID: `550e8400-e29b-41d4-a716-446655440000`.

To humans, each character can carry decisive meaning. `GW-HCM-02` and `GW-HCM-20` can be two completely different gateways. To an embedding model, both strings share nearly identical structure and context, so their vectors may lie close together. If approximate search returns a look-alike code, the application risks opening the wrong device or displaying the wrong record.

### 2.2. Tokenizers may split codes into fragments

Tokenizers typically split text into tokens according to model rules. A code containing hyphens, prefixes, suffixes, digits, or rare character sequences may be split into multiple tokens. The model may learn partial character patterns, yet there is no guarantee that the vector preserves every character position or the distinguishing boundary between two similar codes.

Common edge cases include:

- Two codes differing by a single digit or trailing character.
- Codes with leading zeros, such as `00047` and `47`.
- Case-sensitive codes.
- Hyphens, underscores, or dots carrying structural meaning in code conventions.
- Internal codes appearing only a few times in training data.
- Long strings such as UUIDs, hashes, or transaction IDs.

Do not assume an embedding model treats these differences like an exact string match.

### 2.3. How to handle identifiers

When a query contains an identifier, extract the code into a structured signal and use exact lookup whenever business logic requires the exact entity:

1. Recognize codes via domain rules, such as `INC-`, `SKU-` prefixes, or UUID patterns.
2. Normalize according to agreed conventions. Only normalize casing, separators, or whitespace if the system defines them as non-distinguishing.
3. Look up using a keyword index, indexed column, or exact database query.
4. Use vector search to find semantic descriptions related to that code.
5. Cross-check the code in retrieved results against the user-requested code before returning content.

For example, suppose a user asks "What is the status of incident `INC-2026-01873`?". The application should fetch the record by exact `incident_id`, and can then use embeddings to find runbooks or troubleshooting guides relevant to that incident category. Relying solely on vector search could surface a different incident with a similar description.

An illustrative SQL query for exact lookup:

```sql
SELECT incident_id, status, updated_at
FROM incidents
WHERE incident_id = :incident_id;
```

This is a business-data layer example. Table and column names should match your actual schema. The key takeaway is that identifiers belong in structured fields for lookup rather than expecting vectors to reconstruct uniqueness.

## 3. Limitations with numbers, units, and arithmetic relationships

### 3.1. Textual proximity does not mean numerical proximity

Embeddings may place the sentences "timeout 30 seconds" and "timeout 300 seconds" close together because they discuss the same concept. Operationally, those two values differ by a factor of ten.

Numerical distinctions that must be preserved include:

- Magnitude: `10`, `100`, `1000`.
- Sign: `-5` and `5`.
- Decimals: `0.05` and `0.5`.
- Percentages: `0.5%` and `50%`.
- Units: `5 MB` and `5 GB`.
- Ranges: `10–20` and `20–30`.
- Dates and durations: `01/02/2026`, `2026-02-01`, `1 hour`, and `1 day`.
- Precision: `1.0` and `1.00` may be numerically equal yet carry different significance in certain measurement contexts.

An embedding model is not an arithmetic calculator. It does not guarantee evaluating comparisons like `x > 100`, converting units, computing time intervals, or identifying the latest value from vector similarity alone.

### 3.2. Numbers must stay tied to units and entities

A standalone number usually lacks meaning. `95` could mean 95%, 95 milliseconds, 95 records, or a status code. Even when a sentence includes a unit, retrieval still needs to maintain the link between the number, metric name, entity, timestamp, and measurement conditions.

For example, the following two passages may produce nearby embeddings:

> Service A error rate was 0.5% in week 42.

> Service A error rate was 5% in week 42.

Topically, they are nearly identical. Operationally, a tenfold difference can alter incident decisions. Likewise, "p95 latency is 250 ms" differs from "p99 latency is 250 ms" because the percentiles differ.

When storing numerical metrics, preserve structured attributes such as metric name, value, unit, observation time, target entity, and source. When filtering or comparing, execute on properly typed data fields rather than inferring from embeddings.

Illustrative metadata structure:

```json
{
  "service": "checkout",
  "metric": "p95_latency",
  "value": 250,
  "unit": "ms",
  "observed_at": "2026-11-28T10:00:00Z",
  "environment": "production"
}
```

This is illustrative data; actual storage types must match your schema. Metadata can support filtering by `service`, `environment`, or time. Numeric comparisons like `value > 200` should be executed via typed queries in the appropriate datastore.

### 3.3. Numerical normalization must preserve meaning

Normalization reduces formatting variation, but can corrupt data if units or conventions are dropped. Examples:

- Converting `1 GB` to bytes requires agreeing on decimal GB versus binary GiB.
- Converting `1,5` to `1.5` requires knowing whether the comma is a decimal separator or a thousands separator under the locale.
- Parsing date `03/04/2026` requires knowing whether the format is day/month or month/day.
- Converting `500 ms` to `0.5 s` requires preserving precision and rounding rules.

Do not discard the raw string when normalizing. Store the original value for display alongside a normalized field for filtering and comparison. For critical data, record canonical units and time zones explicitly.

### 3.4. Separating semantic questions from numerical computation

Consider the question: "Which deployments had p95 latency greater than 500 ms in the past 24 hours?". It has two parts:

- Understanding the meaning of `p95 latency` and finding documentation explaining the deployment process.
- Filtering metric data by numeric conditions and a time window.

Vector search can locate runbooks or term definitions. A structured data query should evaluate `value > 500`, `unit = 'ms'`, and `observed_at` within the relevant time window. Never expect similarity scores to replace numeric filtering.

## 4. Limitations with negation and statement polarity

### 4.1. Opposite sentences can lie very close together

Embeddings are trained to capture semantic relatedness. Sentences sharing the same topic and structure often lie close together, even when a single negation word completely reverses the meaning:

- "The system allows access from external networks."
- "The system does not allow access from external networks."

Both sentences discuss the same system, same action, and same target. The "not" difference is tiny in character count yet decisive for policy. If retrieval returns the first sentence for a question about a prohibited action, the outcome can cause serious misunderstanding.

Not every embedding model ignores negation. Some models learn negation nuances better than others. However, you cannot assume vector similarity reliably distinguishes polarity in every sentence—especially in long, multi-clause sentences or specialized technical language.

### 4.2. Negation has scope and exceptions

Negation is not just the single word "not". Meaning often depends on scope:

- "Do not enable two-factor authentication for service accounts."
- "Only enable two-factor authentication for administrator accounts."
- "Not every account requires two-factor authentication."
- "Two-factor authentication must not be bypassed, except for approved emergency accounts."

These sentences may share the same core phrases while expressing distinct rules. You must distinguish target, action, condition, exception, and scope of applicability. Embedding retrieval does not replace policy parsing or conditional logic verification.

### 4.3. Safeguards for preserving negation

- Retain negation words, conditions, and exceptions in indexed content; do not strip them as stop words in your text processing pipeline.
- During chunking, avoid splitting a negated clause away from the subject or condition it modifies.
- Keep headings, policy names, status, and applicability scope within the same chunk or metadata.
- For compliance, access control, or security configuration requirements, verify polarity using structured rules or status fields.
- Use a reranker or specialized classifier to evaluate fine-grained relationships after candidate retrieval, provided the evaluator has been validated on matching data.
- Test using sentence pairs that differ only by a negation word or an exception clause.

For example, if the question is "Is SSH access allowed from the Internet?", the system should retrieve policies covering SSH and Internet scope, then verify exact `allowed`, `source_network`, and exception fields if policies are stored in structured form. Relying merely on the proximity score of a sentence reading "SSH is supported" is insufficient to conclude access is permitted.

## 5. Limitations with context and cross-chunk relationships

### 5.1. Polysemy and domain-specific terminology

A single word can carry multiple meanings. "Vector", "index", "port", "token", "model", or "cluster" have different meanings across domains. An embedding model relies on the context visible in the text; if a chunk is too short or lacks domain framing, the vector may reflect the generic meaning rather than the one the user needs.

For example, "port 8080" in networking docs refers to a TCP/UDP port; "port" in other contexts can mean a seaport or porting software to another platform. Adding headings, system names, components, and explanatory context helps reduce ambiguity.

### 5.2. Pronouns and conversation-dependent queries

Questions such as "Does it support that version?" or "What about the previous limit?" depend on prior turns in the conversation. Embedding only the final utterance leaves the model unable to know what "it", "that version", or "the previous limit" refers to.

Prior to retrieval, the application can construct a coreference-resolved query based on permitted conversation history. Preserve user intent and confirmed entities; do not hallucinate details the user has not provided.

For example:

```text
History:
  User: The payment-api service is running version 2.10.3.
  Assistant: Which changes in this version would you like to check?
  User: Does it still support Java 17?

Clarified query:
  "Does payment-api version 2.10.3 still support Java 17?"
```

A clarified query helps retrieval capture key entities. Still, if the question requires an exact version match, follow up with structured data lookup for that version.

### 5.3. Chunking can strip away context

When a long document is split into multiple chunks, a chunk can lose its heading, definitions, conditions, or explanatory lead-in from the preceding chunk. For example:

```text
Title: Database access rules

Chunk A:
  Application accounts may only read data in the granted schema.

Chunk B:
  Exception: migration accounts are permitted to write during deployment windows.
```

If Chunk B is retrieved in isolation, the reader may not know which accounts or conditions the exception applies to. Conversely, if Chunk A is separated from its title, "application accounts" may lose its scope.

When designing chunking:

- Keep headings and section hierarchy paths with the chunk or attach them to metadata.
- Avoid cutting mid-sentence, across tables, conditional lists, or tightly coupled code blocks.
- Use controlled overlap to preserve some context across chunk boundaries.
- Store `documentId`, `parentId`, chunk index, title, and document version.
- Once a chunk is selected, consider fetching adjacent chunks or the parent passage before generating the answer.
- For tables, preserve column headers, units, row labels, and captions when converting to text.

Overlap alone does not solve every problem. Overly large chunks inflate cost and noise; overly small chunks lose context. Evaluate using real documents and real questions.

### 5.4. Temporal and version context

A passage may have been accurate at publication time yet later become outdated. Vector similarity does not automatically know which policy is still in effect or which version is latest. Store metadata such as `effectiveFrom`, `effectiveTo`, `version`, `status`, and `updatedAt`, and apply appropriate filters before or during retrieval.

If a user asks for "the current procedure", the system must resolve "current" using the business time zone and timestamp, then filter for active documents. Never select an outdated passage simply because its phrasing happens to match the query more closely.

## 6. Combining semantic search with exact lookup

A robust retrieval system typically combines multiple signals:

| Information type in query | Appropriate mechanism | Role of embeddings |
|---|---|---|
| Natural-language intent or description | Semantic search | Find passages with closely related meaning |
| Ticket ID, SKU, UUID, IP, hash | Exact lookup or lexical search | Find related semantic docs after identifying the exact entity |
| Numeric values, ranges, units, timestamps | Typed data queries and filters | Find explanations, guides, or surrounding context |
| Negation, conditions, exceptions | Filters/rules, reranker, and content checks | Retrieve topically matching candidates |
| Pronouns, follow-up questions | History-aware query rewriting | Retrieve documents after resolving entities |
| Broad topics in long documents | Semantic search plus parent/neighbor retrieval | Locate candidate chunks |

### 6.1. Hybrid retrieval flow

```mermaid
flowchart TD
    A[User asks a question] --> B[Analyze intent and entities]
    B --> C[Normalize codes, numbers, units, and timestamps]
    C --> D[Rewrite query with context]
    D --> E[Semantic search via VectorStore]
    D --> F[Exact lookup / keyword search]
    D --> G[Structured data query]
    E --> H[Merge and rank candidates]
    F --> H
    G --> H
    H --> I[Verify IDs, values, negation, and version]
    I --> J[Fetch additional needed context]
    J --> K[Generate grounded answer with citations]
```

Not all branches need to run on every query. An analyzer can decide which branches are needed based on query content and business requirements. For sensitive data, access permissions must be enforced before any content enters the context.

### 6.2. Semantic retrieval example with Spring AI

`VectorStore` provides the similarity search abstraction. The following example fetches a set of semantic candidates for further processing:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> findSemanticCandidates(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(20)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`topK(20)` only caps the number of candidates fetched according to the vector store's ranking. It does not guarantee all 20 documents are accurate, nor does it guarantee exact identifiers or numbers match. Candidate sets must be filtered, merged, or reranked according to application requirements.

### 6.3. Adding exact lookup and keyword search

Spring AI's `VectorStore` focuses on the abstraction for storing and searching vectors. Keyword search or exact lookup can be handled by PostgreSQL, OpenSearch, Elasticsearch, domain systems, or a dedicated component. Integration depends on your backend and application architecture.

Orchestration-level example where `keywordIndex` and `identifierRepository` are application-defined components:

```java
List<Document> semanticHits = vectorSearch.findSemanticCandidates(query);
List<Document> lexicalHits = keywordIndex.search(query);

Identifier identifier = identifierParser.findIdentifier(query);
List<Document> exactHits = identifier == null
        ? List.of()
        : identifierRepository.findDocumentsByExactId(identifier.value());

List<Document> candidates = candidateFusion.merge(
        semanticHits,
        lexicalHits,
        exactHits
);
```

This is an architectural illustration, not built-in Spring AI APIs. `keywordIndex`, `identifierParser`, `identifierRepository`, and `candidateFusion` are application abstractions. Deduplicate by document ID while preserving the source, rank, and signal type that surfaced each candidate.

Rankings across multiple result lists can be fused using Reciprocal Rank Fusion (RRF):

\[
\operatorname{RRF}(d)=\sum_{r\in R}\frac{1}{k+\operatorname{rank}_r(d)}
\]

Where `R` is the set of ranked lists, `rank` is the document's position in a list, and `k` is a smoothing constant. RRF combines rankings with different score scales without needing to directly compare cosine scores against BM25 scores. After fusion, the application still needs to validate mandatory constraints such as exact IDs, status, and access scope.

## 7. Designing metadata and indexed content

### 7.1. Keep both readable content and structured fields

A document record can store text for embedding alongside metadata for filtering or identification. Example metadata:

```json
{
  "documentId": "runbook-042",
  "parentId": "runbook-database-access",
  "title": "Database permission provisioning procedure",
  "version": "3.2.1",
  "status": "ACTIVE",
  "service": "payment-api",
  "environment": "production",
  "tenantId": "tenant-17",
  "effectiveFrom": "2026-10-01"
}
```

These values are examples only. Metadata should follow consistent types and conventions, especially for timestamps, numbers, IDs, and status values. Never dump all metadata into a single text string and expect the model to filter accurately.

### 7.2. Inject necessary context into chunk text

For passages dependent on headings or target entities, indexed text can be formatted as:

```text
Document: Database permission provisioning procedure
Version: 3.2.1
Section: Application accounts
Scope: payment-api, production environment

Application accounts may only read data in the granted schema.
All write permissions must be approved separately and time-bounded.
```

Including the title and scope in the chunk gives the vector additional contextual signal. Still, critical IDs, versions, and access permissions must be stored in structured fields for exact verification.

### 7.3. Metadata filtering does not replace authorization

Filtering by `tenantId`, `environment`, `status`, or document scope narrows down candidates. Yet the application must still verify user identity and permissions at the data access layer. Never let users pass arbitrary filter expressions and treat that as an authorization mechanism.

In multi-tenant datasets, ensure tenant and permission filters are enforced consistently across semantic search, keyword search, exact lookup, and neighbor-chunk fetching. A single retrieval branch missing the filter can leak content even if the vector branch filtered properly.

## 8. Reranking and post-retrieval verification

A reranker takes the query and candidates and performs a finer-grained relevance assessment. It can improve ordering when embedding similarity alone fails to separate closely worded passages. However, rerankers can also make mistakes on identifiers, numbers, or negation if not trained and evaluated on those cases.

Treat the reranker as a candidate ordering step paired with deterministic checks:

- Do identifiers match exactly?
- Do numbers and units satisfy query conditions?
- Do statements share the same polarity, or do they contain negations/exceptions that flip the meaning?
- Does the document have the right version, effective date, and scope?
- Does the user have permission to read the document and related chunks?
- Does the selected chunk have enough context for sound interpretation?

If mandatory conditions fail, drop the result or ask for clarification. Never let a high reranker score override an ID mismatch or a violated business condition.

## 9. Evaluating limitations with dedicated test sets

Retrieval evaluation sets must include test cases targeting the exact distinctions embeddings tend to blur. Do not rely solely on broad topical questions.

### 9.1. Test case suite

| Group | Test pair or scenario | What to verify |
|---|---|---|
| Identifiers | `GW-HCM-02` and `GW-HCM-20` | Exact ID match is prioritized; look-alike codes are not misreturned |
| Leading zeros | `CUS-00047` and `CUS-47` | Normalization rules and code uniqueness are preserved |
| Versions | `2.10.3` and `2.1.3` | Versions are not confused on exact queries |
| Numbers | `30 seconds` and `300 seconds` | Value and unit are preserved |
| Percentages | `0.5%` and `5%` | Magnitude and locale are not confused |
| Negative signs | `-5°C` and `5°C` | Sign and unit are preserved |
| Negation | "permitted" and "not permitted" | Results preserve exact polarity |
| Exceptions | "except emergency accounts" | Exception scope and conditions are preserved |
| Context | "Does it support that version?" | Query is resolved to the right entity from dialogue |
| Chunk boundary | Condition in previous chunk, exception in next chunk | Enough linked chunks are retrieved to understand the full rule |
| Time | Outdated document and currently active document | Active version is selected for the query timestamp |

### 9.2. Metrics and interpreting results

Standard retrieval metrics remain helpful:

- **Recall@K:** do relevant documents appear within the top K results?
- **Precision@K:** how many of the top K results are actually relevant?
- **MRR:** at what rank does the first relevant result appear?
- **nDCG@K:** does the result order reflect labeled relevance grades?

For precision-sensitive problems, add domain-specific metrics:

- Exact identifier match rate.
- Rate of numeric value or unit mismatches.
- Polarity-flip error rate on negated statements.
- Rate of selecting wrong versions or expired documents.
- Rate of retrievals missing required context.
- Correct abstention rate when no matching document exists.

Retrieval evaluation and answer evaluation are two separate steps. A document can be retrieved accurately while the final answer still miscalculates or misinterprets it. Conversely, a plausible-sounding answer does not prove retrieval picked the right source. Inspect both candidate documents and the final cited answer.

### 9.3. Using adversarial query pairs

Create query pairs differing by a single critical detail:

- "What errors does gateway `GW-HCM-02` have?" and "What errors does gateway `GW-HCM-20` have?".
- "Timeout greater than 30 seconds" and "Timeout less than 30 seconds".
- "Allow SSH access from the Internet" and "Disallow SSH access from the Internet".
- "Version 2.10.3" and "Version 2.1.3".

If both queries return the same entity or same policy without distinguishing the condition, the pipeline needs exact lookup, structured filtering, or logic verification. Increasing `topK` or tweaking thresholds will not fix this underlying mismatch.

## 10. Controlled retrieval design workflow

A practical implementation workflow can follow these steps:

1. **Query analysis:** identify intent, identifiers, numbers, units, negation cues, conditions, and conversational references.
2. **Controlled normalization:** normalize formatting according to domain conventions, retaining original strings without losing leading zeros, signs, or units.
3. **Data source routing:** use `VectorStore` for semantic content; use a keyword index for phrases and codes; use a structured database for comparisons, filtering, and exact lookups.
4. **Scope enforcement:** apply tenant, permission, status, version, and effective-time filters across every search branch.
5. **Candidate fusion:** deduplicate, preserve source and per-branch rank, and rerank if needed.
6. **Mandatory constraint checks:** cross-check IDs, numbers, units, polarity, and versions before placing documents into context.
7. **Context enrichment:** fetch titles, parent chunks, or neighbor chunks when needed to keep conditions and exceptions intact.
8. **Grounded answer generation:** assert only what sources support; state clearly when data is missing or sources conflict.
9. **Evaluation and monitoring:** log queries, embedding model, chunking configuration, filters, metrics, rankings, chosen sources, and real-world errors to improve the evaluation set.

Whenever you change the embedding model, tokenizer, chunking strategy, or backend, re-run the specialized test suite. A new model may improve general semantic queries while altering behavior on rare codes, numbers, or specialized terminology.

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Two close vectors mean two codes are identical. | Vector similarity only reflects geometric proximity; identifiers require exact lookup or string verification. |
| Embeddings understand numbers so they can compare values. | Embeddings do not replace arithmetic calculations and typed database queries. |
| The word "not" is always handled accurately by the model. | Negation sensitivity depends on the model and context; test with opposite-meaning pairs. |
| Whichever chunk ranks closest always has enough context. | A chunk may lack titles, conditions, exceptions, or explanations in neighboring chunks. |
| Raising the threshold filters out all wrong results. | Thresholds filter solely on metric scores; they do not guarantee ID, number, or polarity matches. |
| Metadata inside the vector store automatically secures data. | Authorization must be enforced consistently across every retrieval branch and data access layer. |
| Rerankers always fix embedding errors. | Rerankers refine candidate ordering but do not guarantee exact business conditions. |

## 12. Key takeaways

- Embeddings are lossy semantic representations; they are not verbatim stores, calculators, or logical reasoners.
- Identifiers such as SKUs, ticket IDs, UUIDs, IPs, and hashes require exact lookup or lexical search when exact matching is needed.
- Numbers must stay paired with units, entities, timestamps, and normalization rules. Numeric comparisons should run on typed data.
- Negation, conditions, and exceptions can flip meaning even when most words match. Preserve them during chunking and verify with structured data or rules.
- Dialogue history, headings, versions, and neighboring chunks can determine the true meaning of a retrieved passage.
- Spring AI's `VectorStore` is one part of the pipeline. Combine it with exact lookup, keyword search, metadata filters, reranking, and targeted evaluation when the problem demands it.
- Measure retrieval quality, detail accuracy, and final answer quality separately.

By cleanly dividing responsibilities between semantic search and exact lookup mechanisms, a Spring AI application can leverage the strengths of embeddings while keeping small yet critical differences in identifiers, numbers, negation, and context under control.
