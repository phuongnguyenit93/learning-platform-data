# Distinguishing Tokens, Characters, Sentences, and Semantic Units

When splitting documents to generate embeddings, you need to choose both an appropriate size measurement unit and an appropriate content boundary. Tokens, characters, sentences, and semantic units solve different problems. Characters indicate text length under a specific representation; tokens reflect how a model's tokenizer converts text into inputs; sentences are linguistic units; and semantic units are self-contained pieces of meaning such as an explanatory paragraph, a documentation section, a table, or a question-and-answer pair.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, distinguishing these units helps you build chunks that both stay within `EmbeddingModel` limits and preserve enough context for vectors to represent the content accurately. Splitting by a fixed number of characters can cut mid-sentence or mid-thought. Splitting by tokens helps enforce model limits but can still break context. Splitting by semantic structure preserves natural meaning, though you must still check token counts to avoid oversized chunks.

## 1. The Four Concepts and Their Roles

| Unit | What Is It? | What Is It Used For? | Main Limitation |
|---|---|---|---|
| **Character** | A text element under a counting convention: byte, UTF-16 code unit, code point, or grapheme cluster. | Measuring length, validating inputs, rough splitting when no tokenizer is available. | Character count does not accurately predict a model's token count. |
| **Token** | The unit produced by a specific tokenizer for model processing; may be a word, subword, punctuation mark, or other component. | Enforcing input limits, batch limits, and token-based model costs. | Depends on the tokenizer and model; there is no universal token count across systems. |
| **Sentence** | A linguistic unit typically ending with punctuation or a sentence boundary identified by an analyzer. | Keeping a relatively complete statement intact when splitting passages. | A single sentence can be too long or depend on preceding/following sentences for full meaning. |
| **Semantic unit** | A piece of content expressing a relatively complete idea or informational function. | Preserving relationships between headings, explanations, examples, lists, tables, or Q&A pairs. | Uneven sizes; needs merging or further splitting to fit a token budget. |

You can think of these units as complementary layers: characters and tokens measure size under different conventions, while sentences and semantic units describe content structure. A good chunk is typically built from one or more semantic units and then checked with a tokenizer to ensure it respects size limits.

## 2. Characters: Easy to Count, Not Representative of Model Cost

Characters are an intuitive unit when working with text. For example, a 1,000-character limit is easy to check and does not require knowing which tokenizer a model uses. However, how software counts characters does not always match what humans see on screen.

### 2.1. Bytes, Code Points, and Display Characters

In Unicode, several concepts must be distinguished:

- **Byte:** the storage unit in UTF-8 or another encoding. A single Unicode code point may require multiple bytes.
- **UTF-16 code unit:** the code unit Java `String` uses to represent content. `String.length()` returns the number of code units, not the number of visible characters.
- **Unicode code point:** a Unicode code value. A single code point may be represented by one or two UTF-16 code units.
- **Grapheme cluster:** a sequence of code points displayed as a single user-perceived character, such as a base letter combined with a diacritical mark.

For example, emojis outside the Basic Multilingual Plane typically use a surrogate pair in UTF-16. An accented character can be represented either as a precomposed code point or as a base letter plus a combining mark. Two visually identical strings can have different code point counts or code unit counts.

In Java:

```java
String text = "A😀e\u0301";

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println("UTF-16 code units: " + utf16Units);
System.out.println("Unicode code points: " + codePoints);
```

The example above illustrates that `length()` and `codePointCount()` can return different numbers. If you need to slice strings by position, avoid cutting arbitrarily between two surrogates or between a base character and a combining mark. With Vietnamese content, Unicode normalization can make equivalent representations more consistent, provided the same rule is applied during both indexing and query processing.

### 2.2. When Is Measuring by Characters Useful?

Counting characters is useful for:

- Rejecting oversized inputs before deeper processing.
- Estimating length roughly when a tokenizer has not yet been loaded.
- Displaying content statistics or input limits in a user interface.
- Performing coarse splitting when source data is unstructured and no suitable parser is available.

Do not use character limits as a final guarantee for `EmbeddingModel` token limits. Two passages with the same character count can produce very different token counts due to rare words, source code, URLs, numbers, punctuation, language, and how the tokenizer works.

## 3. Tokens: The Unit Models Actually Process

A tokenizer converts text into a sequence of tokens or token IDs according to its vocabulary and algorithm. A token does not necessarily correspond to a whole word. Depending on the tokenizer, one word may become one token or several tokens; punctuation, whitespace, prefixes, and subwords may also be encoded as separate tokens.

An illustrative example of how a sentence can be split into tokens:

```text
Text:
  "VectorStore stores embeddings in PostgreSQL."

Tokenizer A:
  ["Vector", "Store", " stores", " embed", "dings",
   " in", " Post", "gre", "SQL", "."]

Tokenizer B:
  ["VectorStore", " stores", " embeddings", " in",
   " PostgreSQL", "."]
```

The tokens in this example are illustrative only; actual output depends on the chosen tokenizer. Therefore, you cannot split on whitespace and treat word count as token count.

### 3.1. Token Count Depends on the Model

The same text can produce different token counts when passed through two tokenizers. Therefore:

- Use the tokenizer corresponding to your embedding model to check that model's input limit.
- If the system uses an LLM in a downstream step, also verify the context budget with that LLM's tokenizer.
- When changing models or tokenizer revisions, re-measure token counts and re-evaluate your chunking configuration.
- Do not copy rules like “one token equals four characters” as a fixed formula. That can only serve as a rough estimate in certain contexts and languages.

With Vietnamese text, spaces typically separate syllables in writing, but syllable boundaries do not always match semantic word boundaries. A tokenizer may merge or split Vietnamese segments according to its learned vocabulary. Proper nouns, technical terms, file paths, identifiers, and code snippets can also cause token counts to grow unexpectedly. Always measure on your application's actual data.

### 3.2. Token Budgets and Input Limits

Embedding models usually have a token limit per input. If a chunk exceeds the limit, the provider or tokenizer may return an error, reject the request, or truncate the excess portion depending on configuration. Truncation drops content from the end of the passage and can prevent the vector from representing the omitted part.

Target a chunk size smaller than the maximum limit to leave headroom for special tokens or differences in tokenization. For example, if a model allows up to 512 tokens, an application might test a 350–450 token chunk budget and measure again on real data. This is an experimental range, not a universal configuration for every model.

Do not confuse these three limits:

1. **Embedding model limit:** maximum tokens accepted for a single embedding input.
2. **Vector store or provider limit:** maximum inputs, total tokens, or request size in a single batch.
3. **LLM context limit:** total tokens allocated for the system prompt, user question, retrieved chunks, and generated answer when using RAG.

A chunk may be valid for the embedding model yet too large when multiple chunks are combined into an LLM's context window. You need to manage separate budgets for each stage.

## 4. Sentences: Useful Linguistic Boundaries

A sentence typically expresses a relatively complete statement. Splitting text by sentence helps avoid cutting mid-clause or separating a subject from its predicate. For prose documents, sentences provide good boundaries for breaking a long paragraph into smaller pieces.

However, a sentence is not always a self-contained unit of meaning. A sentence such as “This condition only applies in the cases above.” depends on prior context. A definition may appear in the first sentence while conditions or exceptions appear in the next. Separating them can strip meaning from both chunks.

### 4.1. Sentence Detection Is More Than Finding Periods

Simple rules based on `.`, `?`, and `!` can fail in many cases:

- Abbreviations: `e.g.`, `Dr.`, `etc.`.
- Decimals or version numbers: `3.14`, `Spring AI 2.1.0`.
- URLs, email addresses, and file paths containing dots.
- Numbered lists: `1.`, `2.`.
- Source code, expressions, or logs with many periods.
- Quotations and closing parentheses at the end of a sentence.

For Vietnamese documents, pay attention to organization names, abbreviated titles, technical terms, and punctuation inside tables. A language-aware sentence splitter or parser can produce better results than simple regexes, though you still need to test against real data samples.

### 4.2. Grouping Sentences to Preserve Context

When a short sentence only makes sense because of the previous sentence, keep both sentences in the same chunk. For example:

```text
Source paragraph:
  "The application stores vectors using PGvector. This extension adds the
   vector data type and distance operators to PostgreSQL."

Split by sentence:
  Chunk 1: "The application stores vectors using PGvector."
  Chunk 2: "This extension adds the vector data type..."

Keep sentence group:
  Chunk: "The application stores vectors using PGvector. This extension adds
          the vector data type and distance operators to PostgreSQL."
```

The final chunk preserves the connection between “this extension” and PGvector. When splitting by sentence, group adjacent sentences belonging to the same idea until approaching the token budget.

## 5. Semantic Units: The Preferred Chunk Boundary

A semantic unit is a piece of content that can be understood relatively independently and serves a single informational purpose. It may consist of one sentence, multiple sentences, a heading with its explanatory paragraph, a list item, a table with its introduction, or a question-and-answer pair.

In technical documentation, the following structures often make good semantic units:

| Source Structure | How to Preserve Context |
|---|---|
| Heading and descriptive paragraph | Attach the section heading or breadcrumb to the chunk containing the description. |
| Definition and explanation | Keep the definition together with its direct explanation or example. |
| Condition and consequence | Do not separate a condition from the action or outcome it governs. |
| List with lead-in sentence | Keep the lead-in sentence with the list items; if splitting is required, repeat a brief heading/lead-in in the subsequent chunk. |
| Table | Keep the table title, column headers, and related rows together; do not create a chunk with only a single row missing its header. |
| Code block | Keep code together with its purpose description, prerequisites, and results. Do not cut arbitrarily across interdependent syntax. |
| Question and answer | Keep the question with its answer so the chunk does not contain an orphaned reply. |
| Multi-step procedure | Keep the procedure title and step order; if too long, split into groups of steps with clear sub-goals. |

Semantic boundaries are not always explicitly present in the raw data. For HTML or Markdown, you can rely on headings, paragraphs, lists, tables, and code fences. For PDFs or extracted text, you must reconstruct structure from titles, page numbers, whitespace, typography, or extractor metadata. For plain unstructured text, sentences and paragraphs can serve as approximate signals.

## 6. Why Not Rely on Only One Unit?

Each splitting approach has strengths and weaknesses:

| Strategy | Strengths | Risks |
|---|---|---|
| Split by character count | Simple, fast, easy to enforce coarse caps. | Ignores token count; may cut mid-word, mid-sentence, or mid-structure. |
| Split by token | Directly enforces model limits. | May cut mid-sentence, mid-table, mid-code block, or mid-explanation. |
| Split by sentence | Preserves natural statements and makes sentence grouping easy. | Long sentences may exceed limits; short sentences may depend on surrounding context. |
| Split by semantic unit | Preserves structure and meaning better. | Uneven sizes; requires token measurement and further splitting. |
| Hybrid semantic + token | Balances context preservation and model limits. | Requires a parser/tokenizer and rules for edge cases. |

For most document pipelines, prioritize semantic structure to find boundaries, then use a tokenizer to measure and adjust sizes. Characters can act as a preliminary filter or safety cap, while sentences serve as fallback split boundaries when a semantic unit is too large.

## 7. A Combined Workflow for Creating Chunks

A workflow suitable for technical documentation:

1. **Preserve source structure:** identify documents, pages, headings, paragraphs, tables, lists, and code blocks.
2. **Form semantic units:** group headings with their related content; keep definitions, conditions, examples, and conclusions close together.
3. **Measure tokens:** use the embedding model's tokenizer to count tokens for each unit.
4. **Merge small units:** combine adjacent units on the same topic if their total token count remains within target.
5. **Split oversized units:** try splitting by paragraph, sentence, or clause; fall back to raw token boundaries only when no suitable content boundary exists.
6. **Add selective overlap:** retain partial boundary context when needed, avoiding excessive duplication.
7. **Attach metadata:** store source, location, heading, sequence index, revision, and chunking strategy version.
8. **Inspect outputs:** measure token distribution, detect empty/too-short/too-long chunks, and manually review chunks around boundaries.

```mermaid
flowchart TD
    A["Source document"] --> B["Reconstruct structure"]
    B --> C["Group semantic units"]
    C --> D["Count tokens with model tokenizer"]
    D --> E{"Within budget?"}
    E -->|"Too short"| F["Merge same-topic units"]
    E -->|"Just right"| G["Create chunk"]
    E -->|"Too long"| H["Split by paragraph/sentence/clause"]
    F --> D
    H --> D
    G --> I["Selective overlap"]
    I --> J["Attach metadata and validate"]
    J --> K["EmbeddingModel / VectorStore"]
```

### 7.1. Technical Documentation Example

Suppose a document has the following structure:

````markdown
## Configuring PGvector

PGvector is a PostgreSQL extension for storing and searching vectors.

### Create the extension

Run the following statement in your database:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### Create the embedding column

Declare a vector column with dimensions matching your embedding model.
````

A semantic splitting pass could produce:

- Chunk 1: the `Configuring PGvector` heading with the introductory paragraph.
- Chunk 2: the `Create the extension` heading, lead-in sentence, and SQL statement.
- Chunk 3: the `Create the embedding column` heading with the dimension explanation.

If chunk 2 is too long due to additional explanations and multiple SQL statements, split it into complete groups of statements. Keep the lead-in sentence or heading in each chunk so both readers and models know what the code accomplishes.

### 7.2. Example of an Oversized Unit

An “Authentication Mechanism” section might be 2,000 tokens long and include definitions, processing flow, configuration, code examples, and common errors. If the embedding model accepts at most 512 tokens, you cannot send the entire section as one chunk. Split it by subsections or logical themes:

- Concepts and goals.
- Authentication flow.
- Configuration and examples.
- Error handling.

Each chunk still preserves the parent heading or breadcrumb such as `Security > Authentication Mechanism` in metadata or appropriate textual context. There is no need to repeat the entire long section in every chunk.

## 8. Overlap and Chunk Boundaries

Overlap is the portion of content repeated between two adjacent chunks. It helps preserve context when an idea spans across a split boundary. For example, the next chunk repeats a short lead-in sentence or the last few sentences of the previous chunk.

```text
Chunk 1: [A] [B] [C] [D]
Chunk 2:             [C] [D] [E] [F]
Chunk 3:                         [E] [F] [G] [H]
```

Overlap is beneficial when:

- Definitions and explanatory conditions sit right across a boundary.
- A procedure step directly depends on the immediately preceding step.
- Referring phrases such as “this condition” require prior text to resolve the subject.

Excessive overlap increases chunk count, embedding count, index storage, and the chance that search returns many duplicate passages. You do not need to apply a fixed overlap ratio to every document type. When heading structure is clear, repeating the heading/breadcrumb may work better than repeating many content tokens. For continuous prose, test a small token-based overlap and measure recall alongside duplication.

## 9. Attaching Metadata to Preserve Source and Structure

After splitting into chunks, metadata helps identify where each chunk came from and which part of the document it belongs to. A useful metadata set may include:

| Field | Purpose |
|---|---|
| `sourceId` | Identifier of the source document. |
| `sourceRevision` | Source content version at indexing time. |
| `page` or `pageStart` / `pageEnd` | Page position when the source is paginated. |
| `headingPath` | Heading breadcrumb, e.g., `Security > Authentication > Token`. |
| `chunkIndex` | Sequence order of the chunk within the document or revision. |
| `tokenCount` | Token count measured by the tokenizer used to create the chunk. |
| `tokenizerId` | Model/tokenizer name and revision used for measurement. |
| `chunkerVersion` | Version of the chunking rules. |
| `contentHash` | Detects unchanged content and supports idempotent indexing. |

Example of creating a `Document`:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "PGvector is a PostgreSQL extension for storing and searching vectors.",
    Map.of(
        "sourceId", "database-guide",
        "sourceRevision", 4,
        "headingPath", "Database > PGvector > Overview",
        "chunkIndex", 2,
        "tokenCount", 38,
        "chunkerVersion", "semantic-token-v2"
    )
);
```

`tokenCount` and `tokenizerId` are only meaningful when you know which tokenizer produced them. If you switch models or tokenizers, re-measure and do not compare token counts from two different tokenizers as if they share the same scale.

## 10. Applying This With Spring AI and EmbeddingModel

Spring AI provides `Document` to represent content and metadata, `EmbeddingModel` to generate vectors, and `VectorStore` to store and retrieve them. Splitting documents into chunks is typically performed as a preprocessing step before calling the model or loading documents into the vector store.

General flow:

```java
List<Document> chunks = documentChunker.split(sourceDocument);

// When generating embeddings manually for inspection or custom management:
List<String> texts = chunks.stream()
    .map(Document::getText)
    .toList();

List<float[]> vectors = embeddingModel.embed(texts);

// Or delegate embedding generation and storage to VectorStore:
vectorStore.add(chunks);
```

`documentChunker` in the example is an application-defined component or a configured splitter. When calling `VectorStore.add(chunks)`, the vector store typically invokes the configured embedding model to generate vectors and persist the documents. Do not manually generate embeddings beforehand if the application does not use the separate vector list; doing both can trigger model calls twice.

Spring AI includes splitters such as `TokenTextSplitter` to help split text by tokens. Check the exact API and parameters of the Spring AI version your project uses. Even with a built-in splitter, evaluate results on real documents: token-based splitting does not automatically understand domain structure or the meaning of headings, tables, and code blocks.

## 11. Choosing a Strategy by Data Type

| Data Type | Preferred Boundaries | Additional Verification |
|---|---|---|
| Guides, articles | Headings, paragraphs, and sentence groups. | Keep headings with explanations and examples. |
| PDFs with pages and titles | Titles, paragraphs, pages, and sections. | Check for line-wrap artifacts, repeated headers/footers, and column ordering. |
| Data tables | Whole tables or row groups with headers. | Repeat headers when splitting a table across multiple chunks. |
| Code and API docs | Classes, methods, code blocks, endpoints, and descriptions. | Keep signatures, parameters, examples, and related preconditions together. |
| FAQs | One question paired with its answer. | Never separate the question from its answer. |
| Emails or conversations | A single exchange or group of turns on the same topic. | Preserve speaker roles and necessary timestamps. |
| Logs or events | Group by request, trace, time window, or correlation ID. | Never merge unrelated tenants or requests. |
| Unstructured plain text | Paragraphs and sentences, followed by token checks. | Use selective overlap where boundaries are hard to determine. |

## 12. Evaluating Chunking Quality

Do not judge a strategy solely by whether every chunk is under the token limit. A chunk can satisfy size constraints while losing meaning, duplicating too much text, or failing to trace back to its source.

Recommended metrics and checks:

| Metric / Check | What to Observe |
|---|---|
| Token count p50/p95/max | Chunk size distribution measured with the model's tokenizer. |
| Too-short chunks | Are there too many chunks containing only a heading, a phrase, or a context-dependent sentence? |
| Over-limit chunks | Are any passages getting truncated or rejected by the provider? |
| Boundary integrity | Are definitions, conditions, examples, table headers, or code blocks being split improperly? |
| Overlap duplication | Is there excessive repeated content across consecutive chunks? |
| Source traceability | Can every chunk be traced back to its document, revision, page, and heading? |
| Retrieval quality | Do Recall@K, Precision@K, or nDCG improve on a labeled query set? |
| Cost and latency | How do chunk count, embedding token usage, indexing time, and query latency change? |

Build a representative document set containing prose, tables, lists, code, Vietnamese text, domain terminology, and long content. Manually inspect chunks at the beginning, middle, end, and around boundaries. Then run an evaluation query set to compare chunk size, overlap, and segmentation configurations.

## 13. Common Pitfalls

- **Equating characters with tokens:** two passages with identical character counts can have very different token counts. Measure with the target model's tokenizer.
- **Using whitespace word count as token count:** tokenizers can split words into multiple subword tokens or merge segments. Never substitute word count for token count.
- **Splitting by fixed character count:** boundaries can land mid-word, mid-sentence, mid-code, or mid-table. Prioritize structure and use a token budget for validation.
- **Isolating every sentence:** referring or conditional sentences can lose context. Group sentences on the same idea or preserve headings/breadcrumbs.
- **Splitting purely by tokens:** chunks stay within limits but may start mid-example or end before conditions. Apply semantic boundaries before enforcing the token budget.
- **Trusting period-based regexes:** abbreviations, decimals, URLs, and version numbers create false sentence boundaries. Use an appropriate parser and test against samples.
- **Unobserved truncation:** the end of a passage gets cut off while the pipeline still stores the vector. Chunk beforehand to retain all content, then check token counts.
- **Excessive overlap:** raises cost and yields duplicate search results. Repeat only necessary context and re-measure retrieval.
- **Losing structural metadata:** chunks lack source, page, or heading info. Attach metadata during segmentation so provenance remains traceable.
- **Using one tokenizer for every model:** token counts are not equivalent across tokenizers. Re-measure whenever changing the embedding model or LLM.

## 14. Chunk Design Checklist

- [ ] Distinguish bytes, UTF-16 code units, Unicode code points, and grapheme clusters.
- [ ] Understand that tokens are units specific to a model's tokenizer.
- [ ] Never substitute character count or word count for official token limits.
- [ ] Distinguish embedding input limits, provider batch limits, and LLM context windows.
- [ ] Identify headings, paragraphs, sentences, tables, lists, and code blocks in documents.
- [ ] Keep definitions, conditions, examples, and referring sentences in the same semantic unit when needed.
- [ ] Use the embedding model's tokenizer to measure token count for each chunk.
- [ ] Merge small units and split oversized units along content boundaries before falling back to raw token boundaries.
- [ ] Choose overlap based on data characteristics and measure duplication, cost, and retrieval quality.
- [ ] Attach source ID, revision, heading/page, chunk index, and chunker version.
- [ ] Inspect overly short chunks, overly long chunks, and boundaries prone to context loss.
- [ ] Evaluate Recall@K/Precision@K and cost on a representative query set.

An effective chunking strategy simultaneously preserves document meaning, respects tokenizer limits, and supports source traceability. Start from content structure, measure tokens using the exact model you plan to deploy, and refine based on retrieval results rather than relying solely on character length.
