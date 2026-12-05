# Cleaning Whitespace, Repeated Content, and Low-Value Segments

Semantic search quality depends directly on the content fed into embedding. Source documents often contain extra whitespace, blank lines, repeated headers/footers, navigation menus, cookie banners, duplicate content, or segments that do not help answer questions. If all of that content is fed into the pipeline as-is, vectors may reflect noise, chunk counts increase unnecessarily, and embedding costs rise.

In Spring AI, cleaning is typically placed in a preprocessing step or a `DocumentTransformer`, before splitting documents into chunks and generating embeddings. The goal is to retain search-worthy information, standardize its representation, and remove redundant parts according to controllable rules. Overly aggressive cleaning is also dangerous: it can accidentally strip titles, error codes, tables, code snippets, or important business conditions.

After this lesson, you will be able to:

- Normalize whitespace and Unicode characters without breaking content structure.
- Identify and remove boilerplate, empty content, or low-value text.
- Distinguish exact duplicates from near-duplicates.
- Design deduplication keys that account for tenant and access scope.
- Place the cleaning step in the right position within a Spring AI ingestion pipeline.
- Track quality, cleaning rule versions, and retrieval impact.

## 1. Why Clean Before Embedding?

An embedding model turns text into vectors. The model does not inherently know which parts are main content and which parts are just web UI chrome or OCR artifacts. If the input contains heavy noise, vectors can be skewed by words that appear repeatedly yet are unrelated to the topic.

For example, a guide page might contain:

~~~text
Home | Products | Docs | Sign In

Password Recovery Guide

Users select “Forgot Password” and enter their registered email address.

Accept cookies to continue
Home | Products | Docs | Sign In
© ABC Company - All rights reserved
~~~

The search-worthy parts are the title and the password recovery instructions. The menu, cookie banner, and footer do not help answer the question “How do I recover my password?”. If these UI elements appear across thousands of pages, they also generate a large amount of repeated content.

Cleaning can reduce embedding noise, lower the number of tokens to process, prevent top-k results from being crowded out by duplicates, and keep content hashes more stable across ingestion runs. However, cleaning does not automatically guarantee better retrieval. A seemingly minor passage may still contain crucial details in a specific domain, so it must be evaluated against a representative set of queries and documents.

## 2. Where Cleaning Sits in Spring AI ETL

A pipeline typically consists of the following steps:

1. Read data from files, databases, APIs, or business systems.
2. Extract structured content from the source.
3. Normalize whitespace, Unicode, and text formatting.
4. Remove boilerplate or low-value segments based on source-specific rules.
5. Detect duplicate content at the document level.
6. Split content into chunks.
7. Normalize and deduplicate chunks if needed.
8. Generate embeddings and write to VectorStore.

~~~mermaid
flowchart TD
    A[Data source] --> B[DocumentReader]
    B --> C[Extract content]
    C --> D[Normalize Unicode and whitespace]
    D --> E[Remove boilerplate and empty content]
    E --> F[Deduplicate documents]
    F --> G[DocumentTransformer / chunking]
    G --> H[Deduplicate chunks if needed]
    H --> I[EmbeddingModel]
    I --> J[VectorStore]
~~~

Spring AI provides the DocumentReader, DocumentTransformer, and DocumentWriter abstractions. You can place the cleaner inside a DocumentTransformer, or use a dedicated preprocessing service if configuration per source type is needed. TokenTextSplitter can perform chunking after the content has been cleaned.

Order matters. If you chunk before removing repeated headers/footers, redundant elements can eat up tokens in every chunk. If you only deduplicate after embedding, the system has already paid the cost of generating vectors for known duplicate content. Still, re-checking at the chunk level is worthwhile because two different documents may share an identical excerpt.

## 3. Normalizing Whitespace and Unicode Characters

The goal of normalization is to bring equivalent representations into a stable form without altering meaning or necessary structure.

### 3.1. Normalizing Line Endings

Windows sources often use CRLF, while other systems use LF or CR. Convert them to LF so content hashes and diffs remain consistent:

~~~java
String normalized = text
    .replace("\r\n", "\n")
    .replace('\r', '\n');
~~~

Preserve line breaks between headings, paragraphs, lists, and tables. Do not collapse an entire document onto a single line because paragraph boundaries help splitters and embeddings preserve context.

### 3.2. Horizontal Whitespace and Blank Lines

Sources may contain consecutive spaces, tabs, non-breaking spaces, or overly long runs of blank lines. For regular prose, you can convert non-breaking spaces to regular spaces, collapse horizontal whitespace, trim leading/trailing spaces per line, and cap consecutive blank lines.

Do not apply the same whitespace-collapsing rule to all content types. Leading indentation in code blocks, aligned columns in tables, or fixed-width data can carry semantic meaning. If a source contains code, detect and preserve code block regions.

### 3.3. Unicode Normalization

A visually identical character can be represented either as a precomposed code point or as a base character plus combining marks. Unicode NFC normalization brings equivalent representations into a unified form, which is helpful for comparisons and hashing.

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(text, Normalizer.Form.NFC);
~~~

NFKC is stronger than NFC and may fold certain compatibility characters into a canonical form. Do not apply NFKC blindly to all data, especially when content includes code, formulas, identifiers, or symbols where visual distinctions matter.

### 3.4. Control Characters and Invisible Characters

OCR, PDF parsers, or copy/paste can introduce control characters, BOMs, zero-width spaces, or soft hyphens. Identify the source and impact clearly before stripping them.

- A BOM at the start of text can usually be removed.
- Non-breaking spaces can usually be converted to regular spaces.
- Zero-width spaces may be noise in some sources, but ZWJ may be required for emojis or complex scripts.
- Soft hyphens may be typesetting line-break markers; whether to delete or join words depends on context.
- Do not strip all Unicode format/control characters using a broad regex.

For Vietnamese text, tone marks and combining diacritics must be preserved accurately. Do not strip diacritics or transliterate to ASCII to “simplify” text, as doing so loses linguistic information and can alter proper nouns and terminology.

## 4. Removing Boilerplate and Low-Value Content

Boilerplate is templated, recurring content from a source that usually falls outside the main content. Examples include navigation menus, breadcrumbs, login buttons, cookie banners, ads, repeated headers/footers, standalone page numbers, script/style tags, loading messages, and garbled OCR lines.

### 4.1. Prioritize Source-Structure Processing

If the source is HTML, use an HTML parser or content extractor to select the main content region. You can drop nav, footer, header, aside, script, style, or banner regions based on the DOM structure, though you should inspect actual pages since some sites place article content inside main, article, or custom containers.

If the source is PDF, distinguish repeated headers/footers from chapter titles, clause numbers, or valuable footnotes. You can detect lines appearing in the same position across many pages, but never delete a line simply because it occurs multiple times.

If the source is a database or business API, exclude UI fields and fields irrelevant to retrieval right inside the mapper. Only assemble genuinely meaningful fields such as title, description, resolution, notes, or instructional content.

### 4.2. Source-Specific Boilerplate Rules

Configure rules per source rather than using a global keyword blocklist.

| Source | Applicable Rules | Content to Preserve |
|---|---|---|
| Internal website | Strip menus, cookie banners, footers, and nav buttons | Titles, article body, warnings, reference links |
| Multi-page PDF | Strip verified repeated headers/footers and standalone page numbers | Clause numbers, section headings, footnotes, and tables |
| CRM | Strip UI labels like Edit, Save, loading states | Incident descriptions, discussions, resolutions, and business status |
| Support tickets | Strip repeated email signatures if low-value | Error codes, reproduction steps, root cause, and workarounds |
| System logs | Strip heartbeat lines or duplicate logs per policy | Timestamp, severity, trace ID, and error message |

### 4.3. Low-Value Does Not Mean Short

Do not discard a Document just because it has few characters. An error code, product name, configuration value, or warning line can be the exact answer to a query.

Use criteria tailored to the content type: text that is empty after normalization, contains only verified boilerplate, consists solely of garbage characters or extractor error messages, falls out of business scope, or is a duplicate already handled by deduplication policy.

If a minimum length threshold is needed, set it per document type and evaluate it on the dataset. Never apply a single threshold across prose, code, tables, error codes, and logs.

## 5. Detecting Duplicate Content

Duplicate content inflates vector counts and can cause top-k results to contain multiple copies of the same information. It is important to distinguish exact duplicates from near-duplicates.

### 5.1. Exact Duplicates

Two pieces of content are exact duplicates when their text after normalization is identical. SHA-256 can be used to compute a content hash:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String text) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(text.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }
    catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }
}
~~~

The hash must be computed after applying the same normalization rules. Computing hashes on raw text can cause identical content differing only by line endings or non-breaking spaces to produce different hashes.

### 5.2. Near-Duplicates

Two documents may share the same meaning while differing in a few words, punctuation, dates, or headers. Exact hashing will not catch them.

Common techniques:

- **Shingling:** splitting text into sequences of consecutive tokens and comparing shingle sets.
- **MinHash:** estimating Jaccard similarity between shingle sets.
- **SimHash:** generating fingerprints to find nearby texts via Hamming distance.
- **Embedding similarity:** comparing vectors to find semantically close passages.

Near-duplicate detection requires thresholds and validation sets. Two similar guides might differ by version, product, or applicability conditions; merging them solely due to high similarity can lose critical details. Do not rely on embedding similarity as the sole evidence to delete data.

### 5.3. Document-Level vs. Chunk-Level Deduplication

Document-level deduplication avoids ingesting multiple copies of the same source before chunking. Chunk-level deduplication detects overlapping segments across different documents, such as the same policy paragraph quoted across multiple pages.

The two levels serve different purposes. Skipping chunk-level deduplication in a collection where multiple documents repeat a boilerplate paragraph can still yield many identical vectors. Conversely, whole-document deduplication will miss shared passages embedded in documents whose remaining content differs.

## 6. Deduplication Keys Must Account for Data Scope

Never use only the content hash as a global unique key in a multi-tenant system. The same paragraph may appear under two tenants with different access permissions and origins.

A safer deduplication key can combine:

    dedup_key = tenant_id + access_scope + source_type + content_hash

The components must reflect the application's data-sharing policy. If the same content is permitted to be shared across tenants, that must be an explicit business decision backed by a corresponding authorization model.

Do not automatically merge metadata from two records just because their text matches. Merging can mix up tenants, ACLs, effective dates, or origins. If you want to store a single shared copy of content, maintain separate provenance links so all sources can be traced and proper access controls applied.

For example, suppose two documents share the same text “Password reset procedure”, but one belongs to tenant A and the other to tenant B. Keeping only one vector with tenant A's metadata could cause tenant B's queries to miss results or leak data depending on filter logic. Deduplication keys must respect access boundaries.

## 7. Deduplicating in a DocumentTransformer

After normalizing content and computing hashes, a set of keys can filter out exact duplicates within the same batch. The example below assumes the input list has already been cleaned and each Document carries metadata matching the application's schema:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public List<Document> deduplicate(List<Document> documents) {
    List<Document> unique = new ArrayList<>();
    Set<String> seen = new HashSet<>();

    for (Document document : documents) {
        String hash = sha256(document.getText());
        Map<String, Object> metadata = new HashMap<>(document.getMetadata());

        String tenant = String.valueOf(metadata.getOrDefault("tenant_id", ""));
        String accessScope = String.valueOf(metadata.getOrDefault("access_scope", ""));
        String sourceType = String.valueOf(metadata.getOrDefault("source_type", ""));
        String key = tenant + "|" + accessScope + "|" + sourceType + "|" + hash;

        if (seen.add(key)) {
            metadata.put("content_hash", hash);
            unique.add(new Document(document.getId(), document.getText(), metadata));
        }
    }

    return unique;
}
~~~

This snippet only deduplicates within the current invocation because the `seen` set lives in memory. Across multiple batches or multiple workers, a persistent hash store or storage-layer unique key mechanism is required to prevent cross-batch duplicates. Canonicalize `access_scope` if it is a list or object; calling `toString()` on a collection does not always yield a deterministic representation.

This example keeps the first occurrence and does not automatically merge metadata from duplicates. If all source IDs must be retained, store duplicate/provenance relationships in an appropriate store or deduplicate only within the same source ID. Never drop provenance solely to reduce vector count.

## 8. Cleaning Before and After Chunking

Document-level cleaning should handle factors identifiable prior to chunking: Unicode and line endings, repeated headers/footers or menus, scripts/styles and UI elements, blank paragraphs and boilerplate-only content, and whole-document duplicates.

After splitting into chunks, you can drop empty chunks, remove exact duplicate chunks within the same access scope, check for chunks exceeding token limits, attach source ID/chunk index/content hash, and retain necessary titles or breadcrumbs so each chunk remains self-contained in context.

Do not strip document-level titles if titles need to be repeated in each chunk to preserve context. A common strategy is adding the title or heading to metadata, or prepending the nearest heading to chunk content according to a clear rule.

## 9. Preserving Valuable Content

A good cleaner must know what to keep. The following items may look short or repetitive in form yet remain highly valuable:

- Error codes, product SKUs, API names, and configuration keys.
- Clauses, section numbers, version numbers, and effective dates.
- Specification tables, limits, and units of measurement.
- Code snippets, CLI commands, and error logs.
- Safety warnings, applicability conditions, and exceptions.
- Document titles and hierarchical paths.
- Image captions or chart descriptions.

Never delete every repeated line with a naive rule. A legal warning may appear across many documents while remaining critical to each one. A repeated heading may reflect chapter structure. Distinguish UI boilerplate from intentionally repeated business content.

When unsure whether a segment has value, tag it for review or retain it initially. Compare retrieval before and after applying the rule before expanding the removal scope.

## 10. Measuring Cleaning Effectiveness

Do not measure only the number of characters removed. A good cleaning rule must reduce noise while maintaining or improving retrieval quality.

| Metric | Meaning |
|---|---|
| Documents read | Number of input Documents |
| Documents retained | Number of Documents kept after cleaning |
| Empty/boilerplate dropped | Number of Documents dropped for being empty or boilerplate-only |
| Exact duplicates removed | Number of exact duplicates removed |
| Characters/tokens before and after | Reduction in content and tokens |
| Chunks before/after | Impact of cleaning on chunk count |
| Embedding tokens/cost | Embedding cost before and after |
| Recall@k, Precision@k, MRR, nDCG | Retrieval quality |
| Latency | Query latency |

Build an evaluation dataset consisting of realistic queries and relevant documents. Run the same pipeline with the old and new rules, comparing top-k quality, chunk counts, and cost. If token count drops but Recall@k also drops, the rule may have stripped essential information.

### Canary and Rollback

When changing cleaning rules:

1. Bump the cleaning rule version, e.g., `cleaning-v2`.
2. Run a trial on a representative document sample.
3. Compare before/after text, hashes, chunk counts, and retrieval metrics.
4. Check edge cases such as code, tables, Vietnamese text, and OCR PDFs.
5. Deploy on a subset of data or a staging collection.
6. Only switch the primary profile/index after results meet criteria.
7. Maintain re-run capability via source ID and rule version.

If the new rule alters embedded content, the corresponding hashes and vectors also change. Affected documents must be re-embedded rather than merely updating the `cleaning_version` metadata.

## 11. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Collapsing all text onto one line | Loses paragraph, heading, and list boundaries | Normalize whitespace while preserving structure |
| Stripping all invisible Unicode chars | Can break scripts, emojis, or joiners | Handle per code point and per source |
| Using regex to strip complex HTML | Can delete real content or miss scripts/styles | Use a parser and content extractor |
| Deleting every line appearing multiple times | Loses valuable headings, warnings, or clauses | Only delete verified boilerplate |
| Dropping content just for being short | Loses error codes, API names, or config values | Use rules per document type |
| Hashing raw text | Misses duplicates differing in line endings/whitespace | Normalize before hashing |
| Deduplicating by global content hash only | Can mix tenants or access scopes | Include scope/ACL in dedup key |
| Arbitrarily merging duplicate metadata | Corrupts provenance or access permissions | Keep provenance and clear canonical rules |
| Deduplicating only after embedding | Wastes cost on already-known duplicates | Deduplicate before embedding and re-check at chunk level |
| Not versioning cleaning rules | Hard to explain why vectors changed | Record `cleaning_version` and `content_hash` |

## Key Takeaways

- Cleaning helps embeddings focus on search-worthy content, reducing noise and cost.
- Normalizing line endings, whitespace, and Unicode must preserve paragraph, table, and code structure.
- Boilerplate should be identified per source; never blindly delete repeated content.
- Short content can still be critical, such as error codes, API names, and warnings.
- Exact deduplication can use SHA-256 after normalization; near-duplicates require dedicated techniques and thresholds.
- Deduplication keys must account for tenant and access scope; never merge metadata or provenance arbitrarily.
- Clean documents before chunking and re-check chunks after splitting.
- Record `content_hash` and `cleaning_version` to support idempotency, auditing, and re-embedding.
- Evaluate rules using retrieval metrics, token counts, chunk counts, and cost before broad rollout.
