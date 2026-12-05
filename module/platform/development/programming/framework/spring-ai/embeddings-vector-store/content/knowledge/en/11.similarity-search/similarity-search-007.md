# Impact of Duplicate Data on Result Lists

In a Spring AI application, `VectorStore` finds `Document` records whose vectors are close to the query vector according to the configured metric. When the data store contains multiple copies of the same content, the result list can become dominated by nearly identical records. Users receive less new information even when the system returns the full top-k results.

Duplicate data also increases vector count, index storage, embedding cost, and maintenance time. In a RAG system, multiple copies of the same passage can fill up the context window, causing the answer-generation model to see one piece of evidence repeated multiple times while missing additional perspectives or details.

To handle this properly, you must distinguish exact duplicates, near duplicates, and documents that merely discuss the same topic. Not every pair of semantically similar documents is a duplicate safe to delete. This article presents the causes, effects on ranking, and ways to detect and remove duplicates at ingestion or retrieval time while preserving provenance, revisions, and access controls.

## 1. What Is Duplicate Data in VectorStore?

A record in `VectorStore` typically contains an ID, `Document` content, metadata, and an embedding vector. Duplication can arise across different layers of data.

### 1.1. Exact Duplicate

Two records are exact duplicates when their meaningful content is identical after a predefined normalization rule.

Example:

~~~text
Document A:
"Spring AI provides EmbeddingModel to generate vectors."

Document B:
"Spring AI provides EmbeddingModel to generate vectors."
~~~

Two records may come from two different files or from ingesting the same file twice. If the content and embedding generation method are identical, they typically produce identical or nearly identical vectors.

### 1.2. Duplicates from Repeated Ingestion

A document may be ingested multiple times due to:

- A job re-running after a timeout.
- An operator re-triggering ingestion without checking prior state.
- A source system replaying the same event.
- A batch being written successfully before the checkpoint was updated.
- A sync process lacking stable IDs or an upsert mechanism.

If each ingestion generates a new random ID, `VectorStore` can store multiple records with identical content. This is a common reason vector counts grow even when the number of source documents stays unchanged.

### 1.3. Near Duplicate

Two near-duplicate documents have largely similar content with minor differences:

- Differences in whitespace, line breaks, or formatting.
- One copy includes an extra header or footer.
- A few sentences were edited.
- Different update dates or version numbers.
- Two chunks partially overlapping due to overlap configuration.
- One document is an abridged version or a copy with extra metadata.

Example:

~~~text
Version A:
"To generate embeddings, inject EmbeddingModel and call embed(text)."

Version B:
"In Spring AI, you can inject EmbeddingModel and call
embed(text) to generate embeddings."
~~~

The wording differs, yet the meaning and most of the content are equivalent. An embedding model can place both passages close together in vector space.

### 1.4. Similar Documents That Are Not Duplicates

Two documents can cover the same topic while containing different information:

- Configuration guides for Spring AI versions 1.x and 2.x.
- Two deployment procedures with different environment conditions.
- Two articles explaining the same API where one lists limits and the other gives examples.
- Two policy documents effective at different times.

Do not delete a document solely because cosine similarity is high. Differences in version, applicability scope, access permissions, or effective dates can be critical.

### 1.5. Distinguishing Content Duplication from Identifier Duplication

Two files with the same name do not necessarily share the same content. Conversely, two files with different names can contain identical content.

Therefore, do not rely solely on filename, path, or title as the sole criterion to conclude duplication. Clearly define what the application aims to detect:

- The same source ingested multiple times.
- The same content appearing across multiple sources.
- Two chunks sharing overlapping text.
- Two document revisions differing in only a few details.
- Repeated retrieval results within the same query.

## 2. Why Do Duplicates Appear in a Spring AI Pipeline?

Duplication can originate at multiple stages:

~~~text
Data source
    |
    +--> Two files containing identical content
    |
    +--> One file ingested repeatedly
    |
    v
DocumentReader
    |
    +--> Parser repeats headers/footers
    +--> Multiple sources produce identical Documents
    |
    v
Chunking
    |
    +--> Chunk overlap
    +--> Shifted chunk boundaries
    |
    v
EmbeddingModel
    |
    v
VectorStore
    |
    +--> New ID generated per write
    +--> Retry after a successful write
    +--> Old revision chunks not deleted
    |
    v
Result list contains duplicates
~~~

Specific causes include:

| Cause | Symptom | What to Check |
|---|---|---|
| Repeated ingestion | Same content has multiple IDs | Compare content hashes and job history |
| Random IDs | Every ingestion creates new records | Check ID generation rules |
| Wrong checkpoint | Already-written batch re-runs | Reconcile batch state and cursor |
| Repeated source sync | One event processed multiple times | Check event ID or source version |
| Large chunk overlap | Multiple adjacent passages contain repeated text | Check chunk size and overlap |
| Parser repeats content | Headers/footers appear in many Documents | Inspect extraction output |
| Old revisions not deleted | Old and new versions are retrieved together | Check document lifecycle |
| Multiple copied sources | Same content exists across multiple files/URLs | Compare fingerprints within authorized scope |

Identify whether duplication arises from the source, extraction, chunking, or write operations. If you only filter results at the end of a query, redundant vectors remain in storage and continue incurring costs.

## 3. How Do Duplicates Alter the Result List?

### 3.1. Top-k Occupied by the Same Content

Suppose a user asks how to configure `EmbeddingModel`. `VectorStore` returns top-5:

| Rank | Result | Content |
|---:|---|---|
| 1 | doc-A-01 | Guide to injecting EmbeddingModel |
| 2 | doc-B-07 | Duplicate copy of guide to injecting EmbeddingModel |
| 3 | doc-C-02 | Same content from a file ingested a second time |
| 4 | doc-D-03 | How to configure an API key |
| 5 | doc-E-01 | Example of generating embeddings in Java |

The top three positions provide virtually one piece of information. The user receives two supplementary documents at ranks 4 and 5, while many other relevant passages may be pushed outside the top-5.

Removing duplicates before ranking or deduplicating within the candidate set can make the list more diverse.

### 3.2. Reduced Source and Topic Diversity

Duplicates can come from the same document, the same website, or the same release. When multiple duplicates occupy top-k:

- Fewer independent sources are displayed.
- Different aspects of the question may be missed.
- A widely copied document can dominate the results.
- Users must manually recognize and skip repeated results.

Diversity does not always mean pulling from many different sources. For a narrow question, multiple passages within the same document may be needed. The goal is to avoid repeating information while retaining valuable complementary passages.

### 3.3. Repeated Evidence in RAG Context

If top-k is fed straight into the prompt, duplicates consume context tokens. For example, three nearly identical chunks spend three times the capacity to say the same thing.

Consequences:

- Less context space remains for other evidence.
- The generative model may overemphasize a claim simply because it appears multiple times.
- Supplementary details or exceptions may be pushed out of context.
- Token cost of the generation step increases.
- The answer may repeat points or cite multiple sources copying the same content.

Multiple copies do not equal multiple independent pieces of evidence. If three websites copy the same original document, their joint appearance does not make that information independently verified three times.

### 3.4. Bias in Ranking and Evaluation

Duplicates do not alter the distance formula between two existing vectors. However, they change the candidate set and ranking seen by the user: the same content region can occupy multiple slots in top-k.

If an evaluation set labels both the original and copies as separate relevant items, metrics such as Recall@k or Hit Rate can become inflated. Conversely, if multiple copies occupy top positions, the number of distinct documents or content regions found may drop.

When evaluating retrieval, define the unit of relevance as the canonical document, content region, or duplicate group, rather than always treating each vector record as independent evidence.

### 3.5. Increased Storage and Operational Cost

Each duplicate typically adds:

- An embedding vector.
- A content and metadata record.
- An entry in the vector index.
- Potentially additional entries in metadata or full-text indexes.
- Backup, replication, vacuum, and maintenance overhead.

If the same document is ingested repeatedly, the system may also incur extra embedding costs even though the content did not change.

## 4. Exact Duplicates and Near Duplicates Require Different Handling

| Criterion | Exact Duplicate | Near Duplicate |
|---|---|---|
| Difference level | None after chosen normalization | Minor content or formatting differences |
| Detection | Hash/fingerprint | Shingles, MinHash, SimHash, or similarity |
| Detection cost | Low | Higher, requires comparing candidates |
| Risk of false merge | Low if canonicalization is sound | Higher |
| Handling | Usually avoidable from writing twice in the same scope | Needs thresholds, revision checks, and context |
| Metadata | Keep sources pointing to canonical content | Must retain variants and sources separately |

Do not use a single similarity threshold to handle both types. Exact duplicates can be detected with exact fingerprints; near duplicates require a more cautious evaluation process.

## 5. Detecting Exact Duplicates at Ingestion Time

### 5.1. Normalizing Content Before Fingerprinting

You can normalize non-meaningful differences, for example:

- Unicode to canonical NFC form.
- Converting CRLF and CR line endings to LF.
- Trimming leading/trailing whitespace.
- Normalizing consecutive whitespace in plain text where appropriate.
- Stripping headers/footers confirmed to be parser-repeated boilerplate.

Do not apply overly aggressive normalization:

- Do not strip Vietnamese diacritics.
- Do not remove punctuation if it affects meaning.
- Do not lowercase all code content because Java is case-sensitive.
- Do not remove version numbers, effective dates, or applicability conditions.
- Do not strip headings or field names if needed to understand context.

Plain text and source code may require separate canonicalization rules.

### 5.2. Generating Content Hashes

After normalization, SHA-256 can be used to generate a fingerprint:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.HexFormat;

public final class ContentFingerprint {

    private ContentFingerprint() {
    }

    public static String normalizePlainText(String text) {
        String unicode = Normalizer.normalize(
            text == null ? "" : text,
            Normalizer.Form.NFC
        );

        return unicode
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .strip();
    }

    public static String sha256(String text) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                text.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(hash);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 is not available", ex
            );
        }
    }
}
~~~

Usage example:

~~~java
String canonical = ContentFingerprint.normalizePlainText(document.getText());
String fingerprint = ContentFingerprint.sha256(canonical);
~~~

The snippet only illustrates basic plain-text normalization rules. For code, JSON, HTML, or structured documents, consider format-aware canonicalization. For instance, never collapse all whitespace in code because it can alter semantics or lose token boundaries.

SHA-256 is suitable for identifying identical content after normalization. It will not detect two sentences differing by a few words; changing a single character typically produces a completely different hash.

### 5.3. Storing Fingerprints with Appropriate Scope

Fingerprints can be stored in metadata or an ingestion tracking table. However, define the deduplication scope:

- Within the same source.
- Within the same tenant.
- Within the same collection.
- Across the entire corpus if policy permits.
- Within the same pipeline version.

Do not merge content across different tenants or access scopes by default. Sharing one canonical record can accidentally leak another tenant's content or metadata if filters and authorization are not designed precisely.

A deduplication key can combine scope and hash:

~~~text
dedupKey = tenantId + ":" + contentHash
~~~

This key detects duplicate content within a tenant's scope. The system should still store the relationship between the fingerprint and its various original sources.

### 5.4. Checking Before Calling EmbeddingModel

If the fingerprint already exists and the content belongs to the right deduplication scope, the application can skip generating a new embedding. Also verify the model ID, revision, and pipeline version, because embeddings for the same text generated by two different models cannot be shared arbitrarily.

Fingerprints can be stored with a structure such as:

| Field | Purpose |
|---|---|
| `scope_id` | Tenant, collection, or data scope |
| `content_hash` | Fingerprint of normalized content |
| `embedding_model` | Model ID and version |
| `pipeline_version` | Extraction/chunking rules |
| `canonical_document_id` | ID of the canonical content record |
| `source_count` | Number of referencing sources |
| `created_at` | Creation timestamp |

If the hash already exists under the same model and pipeline version, the application can link the new source to the canonical record instead of generating duplicate vectors.

## 6. Detecting Near Duplicates

An exact hash is not enough to detect nearly identical content. Near-duplicate detection requires a candidate-finding step and a verification step.

### 6.1. Comparing via Shingles and Jaccard

Shingles are consecutive groups of tokens or characters constructed from text. For example, with 3-token shingles:

~~~text
"Spring AI generates embeddings from the text"

Shingles:
"Spring AI generates"
"AI generates embeddings"
"generates embeddings from"
"embeddings from the"
"from the text"
~~~

Given two shingle sets A and B, Jaccard similarity is calculated as:

\[
J(A,B) = \frac{|A \cap B|}{|A \cup B|}
\]

Values closer to 1 indicate higher similarity between the two sets. Jaccard works well for comparing token/string overlap after normalization, provided tokenization and shingle size suit the language and format.

### 6.2. MinHash and SimHash

When the corpus is large, comparing every document pair scales quadratically with document count. Approximate fingerprinting techniques can find candidates efficiently:

- **MinHash:** estimates Jaccard similarity of shingle sets using compact signatures.
- **Locality-Sensitive Hashing (LSH):** places similar items into buckets likely to be compared.
- **SimHash:** generates bit fingerprints to identify near texts via Hamming distance.

These techniques reduce the number of pairs to compare. Results are typically used to build a candidate set; do not treat approximate fingerprints as sole proof for deleting documents.

### 6.3. Using Embeddings to Find Near-Duplicate Candidates

Vector similarity can be used to find nearby chunks, followed by content comparison. For example, if two chunks have very high cosine similarity, they may be duplicates or near duplicates.

However, high semantic similarity only indicates that two passages have close representations. The following two passages are semantically very close yet differ in a critical detail:

- "Timeout configuration is 10 seconds."
- "Timeout configuration is 30 seconds."

Relying solely on cosine similarity could cause the system to mistakenly merge two different configurations. Therefore, compare numbers, versions, conditions, negations, and critical identifiers as well.

### 6.4. Choosing Thresholds from Real Data

There is no universal near-duplicate threshold valid for every embedding model. A threshold that is too low mistakenly merges documents sharing only a topic; a threshold that is too high misses lightly edited copies.

Prepare an evaluation pair set containing:

- Exact duplicates.
- Copies differing only in formatting.
- Light edits.
- Two versions with different values.
- Two passages on the same topic providing distinct information.
- Pairs differing in effective dates or applicability permissions.

Evaluate precision and recall of the detector before allowing automatic merging. For uncertain cases, route to a review queue or apply deduplication only at the result layer.

## 7. Handling Duplicates at Different Stages

There are three common points to control duplicates:

| Stage | Approach | Benefit | Limitation |
|---|---|---|---|
| Ingestion-time | Detect before embedding and vector writes | Saves embedding, storage, and index | Requires managing fingerprints and provenance |
| Index maintenance | Scan and consolidate existing records | Cleans historical data | Resource-intensive and risks accidental deletion |
| Query-time | Deduplicate within candidate results | Immediately improves top-k | Does not reduce vector count or storage cost |

Prefer preventing new duplicates at ingestion. Query-time deduplication remains useful for handling historical data or near duplicates that cannot yet be safely merged.

### 7.1. Ingestion-Time Deduplication

A reference flow:

~~~text
DocumentReader
      |
      v
Normalize content
      |
      v
Generate content fingerprint
      |
      v
Lookup within dedup scope
      |
   +--+------------------+
   |                     |
Already exists        Not found
   |                     |
   v                     v
Link source       Generate embedding
to canonical ID          |
                         v
                  Write VectorStore
                         |
                         v
                  Save fingerprint
~~~

Avoid race conditions when two workers simultaneously check a missing fingerprint and then both generate vectors. Use a unique constraint on the dedup key or an insert-if-absent/upsert operation in the fingerprint store.

If writing the fingerprint and writing the vector happen across two separate systems, partial failure can still occur where one succeeds and the other fails. Maintain pending/committed states, idempotent retries, or a reconciliation job.

### 7.2. Index Maintenance

For a corpus that already contains duplicates, a cleanup job can be executed:

1. Compute fingerprints for existing content.
2. Group records by dedup scope.
3. Classify exact duplicates and near duplicates.
4. Select a canonical record using explicit rules.
5. Store mappings from old IDs to canonical IDs.
6. Verify metadata, provenance, versions, and access permissions.
7. Delete or mark redundant vectors inactive.
8. Reconcile counts before and after cleanup.

Do not perform bulk deletions based solely on a similarity report. For documents with distinct versions or effective scopes, preserve meaningful variants.

### 7.3. Query-Time Deduplication

When the corpus cannot yet be modified, the application can retrieve more candidates than the final top-k and then remove repeated results:

~~~text
Query vector
    |
    v
VectorStore similarity search
    |
    v
Candidate set (e.g. 3k or 5k)
    |
    v
Exact/near duplicate grouping
    |
    v
Keep representative and allowed sources
    |
    v
Rerank / diversity selection
    |
    v
Final top-k
~~~

For example, if the UI needs 5 results, fetch 20 candidates and deduplicate before selecting the final 5. Tune the candidate expansion factor against corpus size and latency; fetching too many candidates can raise search cost.

## 8. Deduplicating While Preserving Provenance

Merging two copies into one vector does not mean deleting all source information.

Suppose the same guide appears in:

- File `spring-ai-guide.md` in an internal repository.
- A documentation page on the website.
- A PDF export.

If the content is identical, one canonical vector within an appropriate scope may suffice. Still, the application must know the original sources and corresponding citation links.

A data model may look like:

~~~text
CanonicalContent
  canonicalId
  contentHash
  normalizedContent
  embeddingModel
  pipelineVersion

SourceReference
  sourceId
  canonicalId
  sourceUri
  sourceVersion
  title
  pageOrSection
  accessScope
  active
~~~

When retrieval finds canonical content, the application can fetch the authorized `SourceReference` records to build citations. That way, reducing duplicate vectors does not lose traceability.

### 8.1. Do Not Merge Arbitrarily Across Tenants or Access Scopes

Two tenants might hold the same text passage while neither is permitted to know the other owns that document. Using a shared canonical record could leak out-of-scope information via metadata or query behavior.

Safer options:

- Deduplicate strictly within a tenant or collection sharing the same access policy.
- Keep `SourceReference` entries separate and check permissions before returning sources.
- Apply tenant/ACL filters on queries.
- Never expose source counts or aggregate metadata that could reveal the existence of another tenant's data.

Authorization rules must be applied consistently before content enters RAG context.

### 8.2. Retain Meaningful Document Versions

Two documents with different effective dates or versions are not necessarily mergeable duplicates. For instance, configuration in an older Spring AI release and a newer release may differ by only a few lines, yet the answer needs the right version.

Metadata such as `version`, `effectiveFrom`, `effectiveTo`, `status`, or `environment` may determine which document fits the query. Include these attributes in grouping logic or filters.

## 9. Deduplicating Within the Result List

### 9.1. Deduplication by Content Hash

If candidate results share identical fingerprints, keep one representative result and aggregate valid source references.

This suits exact duplicates. Do not compare IDs alone because two different IDs can hold identical content.

### 9.2. Deduplication by Parent Document

If multiple chunks belong to the same document, cap the number of chunks per parent document. For example, final top-10 allows at most two chunks from the same document.

This improves source diversity, though it is not always desirable: a single question might require several distinct sections of one long document. Consider soft caps or adapting per query type.

### 9.3. Deduplication by Content Region

Overlapping chunks can share many identical tokens even when not complete duplicates. Use `parentId`, `chunkIndex`, or offsets to identify adjacent chunks. The application can then:

- Keep the highest-scoring chunk.
- Merge content from adjacent chunks if wider context is needed.
- Expand a selected chunk to preceding/following passages after selection.
- Avoid returning multiple heavily overlapping chunks simultaneously.

Do not discard all adjacent chunks indiscriminately; they may contain essential continuations.

### 9.4. Diversity-Aware Reranking (MMR)

Maximal Marginal Relevance (MMR) balances relevance to the query against novelty relative to already selected results.

One formulation:

\[
MMR(d) =
\lambda \cdot sim(q,d)
-
(1-\lambda)
\cdot
\max_{s \in S} sim(d,s)
\]

Where:

- q is the query vector.
- d is the candidate under consideration.
- S is the set of already selected results.
- `sim(q,d)` is the candidate's relevance to the query.
- `sim(d,s)` is the similarity between the candidate and an already selected result.
- lambda tunes the balance between relevance and diversity.

MMR can reduce selecting nearly identical passages. It does not replace exact deduplication and does not guarantee that documents with different IDs actually provide different information. Evaluate it on your application's query set.

### 9.5. Pseudocode Example for Top-k Deduplication

~~~java
List<Document> candidates = retrieve(query, candidateLimit);

Map<String, Document> uniqueByHash = new LinkedHashMap<>();

for (Document document : candidates) {
    String normalized =
        ContentFingerprint.normalizePlainText(document.getText());

    String hash = ContentFingerprint.sha256(normalized);

    uniqueByHash.putIfAbsent(hash, document);
}

List<Document> finalResults = uniqueByHash.values()
    .stream()
    .limit(finalTopK)
    .toList();
~~~

This illustrates exact-duplicate filtering within a candidate set. In production, add:

- Tenant/ACL scope into the dedup key.
- Source and version metadata.
- Representative selection rules, such as highest score or authoritative source.
- Empty-content handling.
- Near-duplicate detection if needed.
- Reranking and per-parent-document limits.
- Post-deduplication ranking order verification.

Keeping the first element only works when candidates are already sorted by best score and the first record's metadata is reliable.

## 10. Measuring Duplication in the Corpus

Before optimizing, measure the baseline state. Useful metrics:

| Metric | Meaning |
|---|---|
| Exact duplicate rate | Proportion of records with matching content hashes |
| Near duplicate rate | Proportion of records belonging to near-duplicate groups under chosen criteria |
| Unique content ratio | Unique content count divided by total records |
| Duplicate candidates@k | Number of candidates in top-k belonging to an already-seen group |
| Unique parent documents@k | Number of distinct source documents in top-k |
| Context redundancy | Proportion of repeated or near-repeated context tokens |
| Source diversity | Degree of source diversity in the final list |
| Vector storage overhead | Storage consumed by duplicates and associated indexes |

For example, if top-10 contains 10 records representing only 4 independent pieces of content, the list's unique content ratio is 40%. Clearly define "independent content" before relying on this metric.

### 10.1. Comparing Before and After Deduplication

Run the same query set before and after deduplication. Record:

- Recall@k, Precision@k, MRR, or nDCG.
- Number of unique documents/content groups in top-k.
- Rate of duplicate candidates.
- Context tokens and context redundancy rate.
- Retrieval latency and dedup/rerank time.
- Vector count, index size, and ingestion cost.
- Number of mistaken merges across distinct versions.

Do not declare success solely because vector counts dropped. If deduplication drops a necessary document version or lowers Recall, refine the grouping rules.

### 10.2. Testing Hard Negatives

The evaluation set should include very similar pairs that must NOT be merged:

- Two configuration versions with different values.
- Two policies with different effective dates.
- Two code snippets differing only in a check condition.
- Two documents sharing a title but having different content.
- Two passages using identical terminology while answering different questions.

These cases help measure false positives of the near-duplicate detector.

## 11. Integrating with Spring AI and VectorStore

Spring AI provides `Document`, `EmbeddingModel`, and `VectorStore` for building the pipeline. Managing fingerprints, source mappings, dedup state, and grouping logic is typically the application's responsibility.

A reference ingestion flow:

~~~java
for (Document document : extractedDocuments) {
    String canonicalText =
        ContentFingerprint.normalizePlainText(document.getText());

    String contentHash =
        ContentFingerprint.sha256(canonicalText);

    Optional<CanonicalRecord> existing =
        dedupRepository.findByScopeAndHash(scopeId, contentHash);

    if (existing.isPresent()) {
        sourceRepository.linkToCanonical(
            documentSourceId(document),
            existing.get().canonicalId()
        );
        continue;
    }

    Document canonicalDocument =
        attachFingerprintAndStableId(document, contentHash);

    vectorStore.add(List.of(canonicalDocument));

    dedupRepository.save(
        scopeId,
        contentHash,
        canonicalDocument.getId()
    );
}
~~~

The repositories and helpers in the example are application abstractions, not built-in Spring AI APIs. When implementing, handle concurrency and failures between the `VectorStore` and fingerprint writes. Use a unique constraint or insert-if-absent for fingerprints, along with retry/reconciliation mechanisms so two canonical records are never created for the same key.

### 11.1. Generating Stable IDs

Deterministic IDs can be generated from scope, source, pipeline version, and chunk position:

~~~text
chunkId =
  hash(scopeId, sourceId, sourceVersion, pipelineVersion, chunkIndex)
~~~

This ID allows retries of the same chunk version to reference the same record. If the backend supports upsert by ID, verify exact behavior when the ID already exists. `VectorStore.add()` does not share identical semantics across all adapters.

Content hash and chunk ID serve two distinct goals:

- Content hash identifies identical content.
- Chunk ID identifies a specific chunk within a specific source and pipeline version.

Do not use the content hash as the sole ID if identical content has multiple sources or access scopes that the application must keep separate.

### 11.2. Configuring Metadata for Dedup and Retrieval

Metadata may include:

~~~text
contentHash
canonicalId
parentDocumentId
sourceId
sourceVersion
chunkIndex
pipelineVersion
tenantId
accessScope
~~~

These fields support duplicate detection, result grouping, and source traceability. Put only necessary metadata into `VectorStore`; detailed management data can reside in a separate relational table.

With PGvector, metadata can be stored as JSONB with appropriate indexes on frequently filtered fields. Review metadata data types and query mechanics per the Spring AI PGvector integration configuration. Do not assume every metadata field is automatically indexed or filtered efficiently.

### 11.3. Candidate Retrieval Followed by Deduplication

One way to structure the retrieval layer:

1. Generate the query embedding using an `EmbeddingModel` compatible with the index.
2. Call `VectorStore.similaritySearch()` with a candidate limit larger than final top-k.
3. Apply tenant, ACL, version, and document-status filters per policy.
4. Group exact duplicates by content hash.
5. Analyze near duplicates if needed.
6. Retain appropriate representatives and authorized sources.
7. Rerank or select diverse results.
8. Return final top-k and citation metadata.

Account for backend candidate retrieval limits. If filtering runs after fetching too few candidates, final results may fall short of the target count. Raising the candidate limit can improve post-dedup fill rate, though it also increases latency.

## 12. Common Pitfalls

### 12.1. Deleting Records Purely Because Similarity Is High

Two passages on the same topic can contain different values, versions, or conditions. Use exact fingerprints for exact duplicates; near duplicates require calibrated thresholds and version-preservation rules.

### 12.2. Deduplicating Only at Query Time

Query-time deduplication improves result lists but does not reduce existing vectors, storage costs, or embedding costs already incurred. Prevent new duplicates at ingestion and use query-time dedup as a complementary safeguard.

### 12.3. Using Title or Filename as a Unique Key

Filenames can collide across different content; identical content can carry different names. Use content fingerprints together with source identity and appropriate metadata.

### 12.4. Merging Content Across Tenants or Access Scopes

A shared canonical record can reveal the existence or metadata of out-of-scope documents. Deduplication must respect tenant boundaries and authorization.

### 12.5. Dropping Metadata of Duplicate Sources

When keeping a single vector, do not discard sources needed for citations, auditing, or updates. Store a many-sources-to-canonical-content mapping.

### 12.6. Failing to Handle Document Updates and Deletions

If a new version is added while the old version stays active, retrieval may return stale information. Manage revisions, effective dates, active status, and cleanup of old chunks.

### 12.7. Evaluating on Duplicated Data

If an evaluation corpus counts duplicate records as independent relevant items, metrics may fail to reflect the number of unique pieces of evidence users receive. Label relevance at the canonical document or content-group level.

## 13. Deduplication Implementation Workflow

The following workflow can be applied:

1. **Measure baseline:** calculate exact duplicate rate, near duplicate rate, and duplicate rate in top-k.
2. **Define scope:** select tenant, collection, source, or permission groups eligible for deduplication.
3. **Controlled normalization:** define canonicalization rules separately for plain text, code, and structured data.
4. **Exact duplicate detection:** use SHA-256 or a stable fingerprint.
5. **Near-duplicate detection:** generate candidates via shingles, MinHash, SimHash, or vector similarity.
6. **Verify critical differences:** check versions, numbers, effective dates, negations, conditions, and access permissions.
7. **Store source mappings:** link source references to canonical content.
8. **Prevent new duplicate writes:** use unique constraints, stable IDs, and verified upsert/insert-if-absent behavior.
9. **Clean legacy data:** run in batches with a manifest and rollback plan.
10. **Deduplicate query results:** retrieve broad candidates, group duplicates, and select final top-k.
11. **Re-benchmark:** compare retrieval quality, diversity, context redundancy, storage, and latency.
12. **Continuous monitoring:** monitor new duplicates, retries, stale revisions, and result-list quality.

Roll out incrementally. First enable detection and reporting mode without deleting data. After verifying false positives, enable duplicate ingestion prevention or clean confirmed duplicates.

## 14. Duplicate Data Evaluation Checklist

- [ ] Distinguished exact duplicates, near duplicates, and same-topic documents.
- [ ] Identified duplication sources: origin, extraction, chunking, or retries.
- [ ] Applied appropriate canonicalization for text, code, and structured data.
- [ ] Exact duplicates are identified using stable fingerprints.
- [ ] Near duplicates have candidate detection and benchmarked thresholds.
- [ ] Hard negatives exist to test risk of mistaken merging.
- [ ] Dedup keys respect tenant, collection, and access scope.
- [ ] Mappings preserve all necessary source references.
- [ ] Stable IDs and write/upsert semantics are verified.
- [ ] Retries do not unintentionally create extra vectors for the same chunk.
- [ ] Processes exist for handling revisions and deleting outdated documents.
- [ ] Query-time deduplication fetches enough candidates before selecting final top-k.
- [ ] Per-parent-document or content-region limits are applied where appropriate.
- [ ] Measured duplicate candidates@k, unique source count, and context redundancy.
- [ ] Compared Recall@k, Precision@k, MRR/nDCG before and after deduplication.
- [ ] Measured vector/index storage, ingestion cost, and search latency.
- [ ] Cleanup jobs have logs, reports, and rollback plans.

## 15. Key Takeaways

- Duplicate data can be exact copies, near duplicates, or similar documents containing critical differences.
- Duplicates cause top-k to be dominated by identical content, reduce diversity, and repeat evidence in RAG context.
- Repeated ingestion, random IDs, retries, chunk overlap, and missing revision management are common sources of duplicates.
- Exact duplicates suit fingerprints like SHA-256 after controlled normalization; near duplicates need shingles, MinHash, SimHash, or similarity plus verification.
- High similarity does not mean safe to delete: preserve differences in versions, values, conditions, effective dates, and access permissions.
- Ingestion-time deduplication saves embedding and storage costs; query-time deduplication improves result lists; index maintenance cleans historical data.
- When consolidating content, preserve mappings to sources, citations, and access scope.
- Stable IDs and verified upserts make retries safe; content hash and chunk ID serve different purposes.
- MMR and per-parent-document limits can increase diversity, but evaluate carefully to avoid dropping useful complementary passages.
- Measure duplicate rate, unique content, Recall@k, Precision@k, context redundancy, storage, and latency before and after deployment.
