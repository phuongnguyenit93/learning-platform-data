# Defining Duplicate Documents by ID or Content

In a Retrieval-Augmented Generation (RAG) pipeline, the same content can appear multiple times: a file is re-ingested, a document is shared across multiple folders, two sources contain the same policy, or multiple queries retrieve the same chunk. If the system fails to detect these cases, the vector store may accumulate redundant records and the result-merging step may inject the same evidence into the context multiple times. However, collapsing every record with identical text can also strip away citation sources, versions, permission scopes, or business differences.

In the **SPRING_AI_RAG** module, "duplicate" must be clearly defined according to each step's purpose. ID duplication typically denotes the same managed entity in the index; content duplication denotes two records with identical text under a defined normalization rule; near-duplication denotes similar but non-identical content. These three cases cannot be handled with the same comparison check.

The goal of deduplication is to reduce redundant records or context passages while preserving enough evidence, provenance, versioning, and access permissions for the system to retrieve and cite accurately.

## 1. Why Is a Clear Duplicate Definition Necessary?

A knowledge base can receive the same document across multiple ingestion runs or multiple sources. For instance, a leave policy may be stored in an HR folder, sent by email, and published on an internal portal. The three copies may share the same text while differing in filename, URI, update timestamp, and access permissions.

If every copy is chunked and embedded, the vector store may hold multiple similar vectors. During search, top-K results can become dominated by copies of the same passage. This reduces evidence diversity and wastes context tokens.

Conversely, if the system merges too aggressively, meaningful distinctions can be erased:

- Two policy versions with nearly identical text but different effective dates.
- Two documents sharing general instructions while applying to different tenants.
- Two sources quoting the same passage but carrying different authority or approval statuses.
- Two chunks with identical text where one belongs to a public document and the other belongs to a restricted document.
- Two identical code snippets belonging to two different software versions.

Therefore, a duplicate definition must answer three questions:

1. Do the two records represent the same entity in the data lifecycle?
2. Is their content identical under which comparison rule?
3. If they are merged for search or context construction, which source and permission attributes must be preserved?

## 2. Distinguishing ID Duplicates, Exact Content Duplicates, and Near-Duplicates

Duplicates can be divided into three main levels:

| Type | Criterion | Example | Common Handling |
|---|---|---|---|
| ID duplicate | Same record identifier within the same management scope | Same chunk ID resent during a retry | Upsert or update the record according to lifecycle rules |
| Exact content duplicate | Identical content after defined normalization | Two files with identical text, different filenames | Merge search records or keep one canonical content entry with multiple sources |
| Near-duplicate | Similar content with differences | Two guide versions differing by one paragraph | Group for review; keep separate if differences are meaningful |

Avoid using the word "duplicate" without specifying whether you mean a record, source document, chunk, or content. Two Documents can have different IDs yet identical content. Conversely, an ID can be reused for a new version if the system defines that operation as an update; in that case, it is the same logical identifier but not the same content.

Deduplication should also be distinguished at two stages:

- **Ingestion deduplication:** prevents or controls re-ingesting already-existing documents and chunks.
- **Retrieval/result deduplication:** removes repeated results appearing when multiple queries or retrievers find the same evidence.

These two steps serve different purposes. Ingestion dedup manages stored data; result dedup manages a single request's evidence set. A system may need both.

## 3. ID Duplication: Identifying the Same Record

An ID is the key identifying a Document or chunk in the system. If two writes share the same ID within the same collection or namespace, the backend generally treats them as the same logical record. Depending on the vector store, the operation may create a new record, overwrite, upsert, or throw an error when the ID already exists.

A stable ID is useful for:

- Retrying a batch after a timeout without unintentionally creating duplicate records.
- Updating the content of a known chunk.
- Deleting the exact chunks belonging to a document or version being revoked.
- Reconciling record counts after ingestion.
- Tracing retrieval results back to their original source.

An ID needs a clear uniqueness scope. A conceptual identifier structure might include:

~~~text
tenant_id
  + source_system
  + document_id
  + document_version
  + chunk_index
~~~

Example:

~~~text
tenant-42:hr-portal:leave-policy:v3:chunk-0012
~~~

This is only an illustrative convention. The system can use a UUID or hashed key instead of a concatenated string. What matters is that IDs do not collide across tenants, sources, versions, and chunks.

### Does Same ID Mean Update or Conflict?

Define the semantics explicitly:

- Same ID and same content hash likely indicates a repeated write of the same data.
- Same ID but different content hash likely indicates a content update or an identifier collision.
- If the same ID appears in two different tenants or namespaces, check the backend's uniqueness scope and ID design.
- If IDs are regenerated on every ingestion run, retries can produce redundant records even when content is unchanged.

Do not silently overwrite when the ID matches but content differs if the pipeline lacks a version-update rule. Log the conflict, inspect the document version or source revision, and only then decide whether to update.

## 4. Content Duplication: Comparing with a Fingerprint

When IDs differ, the system can compare content to detect exact copies. A common approach is generating a fingerprint (content digest) from normalized text and hashing it with an algorithm such as SHA-256.

General flow:

~~~text
Original text
    |
    v
Normalize by rules
    |
    v
Canonical text string
    |
    v
SHA-256
    |
    v
Content fingerprint
~~~

If two normalized strings are identical, their hashes will match with negligible collision probability. Where absolute certainty is required, after a hash match you can re-compare the normalized strings before concluding the content is identical.

For example, two files differing only in line breaks and whitespace:

~~~text
Source A:
Direct manager approves leave requests.

Source B:
Direct manager approves leave requests.
~~~

If the normalization rule ignores line-break differences and extra whitespace, both contents can produce the same fingerprint.

Fingerprints detect exact copies without pairwise comparison of long texts. They can also help skip re-embedding unchanged content, provided data policies and lifecycle rules permit vector reuse.

## 5. Normalizing Content Before Generating a Fingerprint

A hash reflects the exact input string. Two texts with the same meaning but different encodings can produce different hashes. Therefore, define normalization rules before hashing.

Common operations to consider:

- Normalize Unicode to a consistent form, such as NFC.
- Normalize CRLF and LF line endings.
- Trim leading/trailing whitespace on lines.
- Collapse runs of multiple spaces if the document type allows it.
- Strip reliably identified repeated headers/footers.
- Normalize extraction formatting if the reader introduces meaningless differences.

Do not apply lossy normalization across all content types. The following details can alter meaning:

- Punctuation in source code, expressions, or identifiers.
- Vietnamese diacritics and Unicode characters.
- Decimal numbers, units, minus signs, and thousands separators.
- Negation words such as "not", "never", or "except".
- Ordering of steps or rows in a table.
- Letter casing in code, variable names, product codes, or IDs.
- Effective dates and regulation versions.

For example, do not arbitrarily strip Vietnamese diacritics or remove punctuation and treat two texts as identical. Normalization must fit the data type and comparison objective.

Maintain two forms:

1. **Original content:** the raw content used for citation, display, and verification.
2. **Normalized content:** content normalized under a versioned rule set to compute the fingerprint.

Never replace the original content with the normalized string. If normalization rules change, store the normalizer version so fingerprints can be recomputed consistently.

## 6. Choosing the Scope of the Content Hash

Hashes can be computed at the document level or chunk level. These two levels solve different problems.

**Document content hash** identifies whole-document copies. It is suitable for detecting the same file or source content ingested through multiple paths.

**Chunk content hash** identifies identical passages after splitting. It is useful when documents contain repeated sections or multiple sources share the same passage.

A fingerprint record may contain:

| Field | Meaning |
|---|---|
| document_id | Document ID in the system |
| document_version | Source version |
| chunk_id | Chunk ID |
| content_hash | Hash of normalized content |
| normalizer_version | Normalization rule version |
| content_length | Content length after normalization |
| language | Detected language, if determined |
| source_revision | Revision or source update timestamp |

Do not use content hash alone as the sole ID for all purposes. Two documents with identical content belonging to two tenants, two sources with different authority levels, or two distinct ACL scopes may still need separate management.

A safe approach is keeping the business ID as the record identifier and using the content hash as a duplicate-detection attribute. These two fields serve distinct responsibilities.

## 7. Same Content, Different Sources: Preserving Provenance

A passage can appear across multiple sources. For example, a policy published on the internal portal might also be quoted in a department handbook. Keeping only one record while discarding all other source details can cost the system the ability to cite the right source for a user or determine which source is authoritative.

Distinguish between:

- **Canonical content:** one canonical copy of content used to avoid repetition in context.
- **Provenance:** the list of sources, locations, and versions containing that content.
- **Authority:** the authority level or trustworthiness of each source.
- **Access scope:** the tenant, groups, and access policies of each source.

For example, two records with identical content:

| Attribute | Source A | Source B |
|---|---|---|
| Content | Identical | Identical |
| Source | HR policy portal | Department handbook |
| Status | Official, current | Reference copy |
| Page/section | Section 4.2 | Page 12 |
| Permissions | Company-wide | HR group |

The system may place the content into the context only once, yet it must retain provenance for proper citation. If the requester lacks permission to view Source B, Source B's metadata must not be exposed just because its content matches Source A. Displayed provenance must be filtered by current permissions.

For sources with differing authority, retain source-ranking information. Do not assume that the first-ingested source is the official one or that a source with more copies is more trustworthy.

## 8. Do Not Mistakenly Merge Different Versions

Two documents may be largely identical yet differ in effective date, threshold, condition, or an exception clause. Those small differences can decide the answer.

Example:

~~~text
Version 2:
Employees may work remotely up to 6 days per month.

Version 3:
Employees may work remotely up to 8 days per month.
~~~

The two passages have high similarity but cannot be treated as duplicates. If the system collapses them into a single representative chunk, the model may retrieve the wrong limit.

Manage the following attributes:

- document version or revision.
- effective_from and effective_to.
- publication status or approval state.
- source updated_at and ingestion timestamp.
- current vs. superseded status.

When fingerprints differ, keep versions separate. When fingerprints match but versions differ, still preserve lifecycle metadata and determine which version should be retrieved. If two versions have identical content but different effective periods, the text may match while temporal applicability differs.

Old versions can be retained for auditing or historical queries, but default queries should filter to the current version per business policy. Do not delete an old version simply because it is no longer current if the system requires auditability.

## 9. Near-Duplicates: Identifying Similar Content

Hash-based exact duplicate detection only catches content that matches after normalization. In practice, many passages are nearly identical yet differ in a few sentences, numbers, or phrasings. Near-duplicate techniques can detect these groups.

Several methods include:

- **Shingling:** splitting text into sequences of consecutive tokens or words and comparing overlap.
- **MinHash:** estimating similarity between shingle sets at lower cost than full comparison.
- **SimHash:** producing close fingerprints for texts with similar content.
- **Embedding similarity:** comparing semantic vectors to find semantically close passages.

These methods differ in purpose and sensitivity. Embedding similarity may treat two differently phrased sentences as close even when they are not copies. That property is helpful for semantic retrieval, but dangerous if used directly to delete or merge data.

### Setting Near-Duplicate Thresholds

Suppose a similarity score falls between 0 and 1. A system might test ranges such as:

| Illustrative Similarity Score | Interpretation | Recommended Action |
|---:|---|---|
| Very high | Likely a copy or formatting-only difference | Compare content and metadata before merging |
| Medium to high | Possibly same topic or content template | Group for review or reranking |
| Low | Little evidence of duplication | Keep separate |

No single threshold works across all models, languages, and document types. Thresholds must be calibrated using a labeled dataset of duplicate/non-duplicate text pairs. For legal, financial, security, or policy content, never auto-merge near-duplicates without verifying meaningful differences.

Near-duplicate detection should emit signals to assist review rather than automatically deleting data. A small change in an amount, date, condition, or negation word can turn two passages into two distinct rules.

## 10. Deduplication at Ingestion Time

Deduplicating before writing reduces unnecessary embeddings and vectors. However, it should be performed at both document and chunk levels.

Reference pipeline:

~~~text
Document source
    |
    v
Read and extract
    |
    v
Controlled normalization
    |
    v
Compute document fingerprint
    |
    +---- Matches known document?
    |          |
    |          +---- Yes: check version and provenance
    |          |
    |          +---- No: continue
    |
    v
Split into chunks
    |
    v
Generate chunk ID and content hash
    |
    v
Dedup by ID / hash within proper scope
    |
    v
Embed chunks requiring indexing
    |
    v
Write vectors and metadata
~~~

A practical processing sequence:

1. Validate the source and ingestion permissions.
2. Determine document ID, version, and tenant.
3. Compute the document hash after normalization.
4. Compare against the existing registry or ledger.
5. If same ID and same hash, mark ingestion unchanged and skip re-embedding if policy permits.
6. If same ID but different hash, handle as an update or conflict according to version rules.
7. If different ID but same hash, record the duplicate-source relationship; decide whether to reuse canonical content.
8. Split the document into chunks, compute per-chunk hashes, and check duplicates within the appropriate scope.
9. Write vectors along with metadata and provenance.

Do not skip an entire document solely because the document hash already exists if the new ingestion brings additional sources, ACLs, or authority information that must be stored. You can reuse content embeddings while still updating provenance relationships or metadata in a separate registry.

## 11. Result Deduplication When Merging Multiple Queries

In query expansion, hybrid search, or multi-retriever setups, the same chunk can appear in multiple result lists. This is the result-dedup scenario.

Example:

~~~text
Original query:
- chunk-101, rank 1
- chunk-205, rank 2
- chunk-310, rank 3

Expanded query A:
- chunk-205, rank 1
- chunk-420, rank 2
- chunk-101, rank 3

Expanded query B:
- chunk-101, rank 1
- chunk-510, rank 2
~~~

The unique result set consists of chunk-101, chunk-205, chunk-310, chunk-420, and chunk-510. For each chunk, retain the list of queries that found it and their corresponding ranks. Reciprocal Rank Fusion or an appropriate ranking mechanism can then be used to merge them.

At this step, the preferred dedup key is typically a stable chunk ID within the index scope. If IDs differ while content hashes match, the system can merge content in the context, but must retain all provenance allowed to be displayed.

Do not deduplicate solely by title or filename. Two documents with the same name can be two different versions; two chunks with the same title can contain different conditions.

## 12. Deduplication Must Not Cross ACL Boundaries

In multi-tenant systems, identical content does not mean records share the same permission scope. A public document and an internal document can contain the same passage while carrying different access metadata.

Rules to enforce:

- Scope uniqueness by tenant or security scope if policy requires isolation.
- Do not use a shared canonical record to leak the existence of a source belonging to another tenant.
- Apply permission filters before returning results to the merge step.
- Do not include out-of-scope source metadata in displayed provenance.
- Do not use hashes or similarity to infer that a user has permission to view another record.
- If sharing embeddings or physical content across tenants, design an independent reference and ACL layer and test it thoroughly.

For example, two tenants have the same public process template. The system may store one shared physical content copy if the architecture supports it, yet each tenant must still maintain its own ownership relationship, access policy, and reference sources. If physical sharing makes data isolation hard to prove, keep separate records per tenant.

Access permissions must be checked before deduplicated results are passed to a reranker, cache, logs, or context. If filtering happens after merging, a valid record might carry provenance from a source the user is not authorized to see.

## 13. Implementing Fingerprints in a Java Application

SHA-256 can be used to generate fingerprints from normalized strings. The example below is illustrative Java code; real normalization rules should be tailored to the document type:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;

public final class ContentFingerprint {

    private ContentFingerprint() {}

    public static String sha256(String content) {
        String normalized = normalize(content);

        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                normalized.getBytes(StandardCharsets.UTF_8)
            );

            StringBuilder result = new StringBuilder();
            for (byte value : hash) {
                result.append(String.format("%02x", value));
            }
            return result.toString();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static String normalize(String content) {
        String nfc = Normalizer.normalize(content, Normalizer.Form.NFC);
        String lineNormalized = nfc.replace("\r\n", "\n")
                                    .replace('\r', '\n');

        return lineNormalized
            .lines()
            .map(String::strip)
            .filter(line -> !line.isEmpty())
            .collect(java.util.stream.Collectors.joining("\n"));
    }
}
~~~

This snippet removes blank lines and leading/trailing whitespace on each line. It is only an illustrative policy for plain prose. Do not apply it verbatim to source code, tables, or documents where blank lines and indentation carry meaning. In real applications, maintain document-type-specific normalizers and store the normalizer version alongside the fingerprint.

### Separating ID and Fingerprint in Metadata

A Spring AI Document has content and metadata. Depending on the version, Document constructors and metadata operations may vary. An application can store conceptual attributes such as:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("document_id", documentId);
metadata.put("document_version", documentVersion);
metadata.put("chunk_id", chunkId);
metadata.put("content_hash", contentHash);
metadata.put("normalizer_version", "text-normalizer-v2");
metadata.put("tenant_id", tenantId);
metadata.put("source_uri", sourceUri);
~~~

Document IDs should be managed under a stable application convention. Content hash is a comparison-support attribute; it does not replace document ID, chunk ID, tenant, or version.

You can build a dedicated registry mapping content hashes to the sources that contain that content. A registry enables embedding reuse or duplicate detection without losing source relationships.

## 14. Handling Duplicate Records in the Vector Store

Once duplication is detected, the action depends on the duplicate type and backend semantics.

| Scenario | Appropriate Action |
|---|---|
| Same ID, same hash | Treat as repeated write; do not create a new copy |
| Same ID, different hash | Check for update/version or conflict |
| Different ID, same hash, same ACL and lifecycle | May use one canonical content entry and store multiple provenance records |
| Different ID, same hash, different tenant or ACL | Preserve permission boundaries; only share physically if architecture guarantees isolation |
| Near-duplicate, differing dates or numbers | Keep separate and verify differences |
| Same content, sources with different authority | Keep sources and authority status separate |
| Repeated results from multiple queries | Merge candidates by chunk ID, preserving per-query ranks |

Do not assume that the `add` method of every Spring AI `VectorStore` behaves identically on duplicate IDs. One backend may upsert, while another may create a new record or return an error. Check the implementation's contract and test against the actual provider.

If the backend does not support updates by stable ID, the application may need an adapter or provider-specific operation. When deleting old records, ensure you do not delete content still referenced by another source. Canonical content with multiple provenance entries requires reference counting or tombstones so physical deletion only occurs when no valid source still needs it.

## 15. Citing Sources After Deduplication

Deduplication can reduce the number of passages in the context, but it must not break citation capability. If two sources contain the same passage, the system should choose the appropriate source based on current status, authority, and the requester's permissions.

Rules that can be applied:

1. Filter out unauthorized results first.
2. Group results sharing the same chunk ID or content fingerprint within the permitted scope.
3. Retain the provenance list of records in the group.
4. Choose a representative source according to a defined policy.
5. Keep alternative source details if they are authorized to be displayed.
6. Generate citations pointing to the specific location in the representative source.
7. Do not infer that two sources have equal authority simply because their content matches.

If two documents have identical content but one is an approved policy and the other is a draft, the official source must take precedence. If both are valid, you can retain multiple citations or pick the source best matching the user's context.

When merging identical chunks, do not store only a single source URI if doing so undermines auditability. A content group can hold multiple source references, each including document ID, version, page, section, and effective period.

## 16. Monitoring Deduplication Quality

Deduplication that is too weak leaves duplicates behind. Deduplication that is too aggressive can accidentally drop evidence. Monitor both effectiveness and errors.

Useful metrics:

- Number of source documents checked.
- Number of ID-duplicate documents.
- Number of exact content-hash duplicate documents.
- Number of hash-duplicate chunks.
- Number of near-duplicate groups detected.
- Number of records skipped, updated, merged, or queued for review.
- Percentage of duplicate records appearing in top K before dedup.
- Number of unique candidates remaining after dedup.
- False positive and false negative rates on an evaluation dataset.
- Vector storage and embedding cost saved.
- Rate of citations lost or altered after dedup.

For near-duplicates, manually sample pairs flagged as duplicates as well as pairs the system missed. Pay special attention to pairs differing only in a number, date, negation word, tenant, or version status.

Log dedup decisions with record ID, fingerprint, normalizer version, rule applied, and final action. Avoid writing full sensitive content into logs; use controlled IDs, hashes, and metadata instead.

## 17. Testing the Duplicate Definition

A test suite should cover diverse cases:

| Case | Expected Result |
|---|---|
| Two character-for-character identical texts | Exact duplicate |
| Two texts differing only in CRLF/LF | Duplicate if normalizer normalizes line endings |
| Two texts differing in insignificant whitespace | Duplicate if normalization policy permits |
| Two texts differing in Vietnamese diacritics | Must not be treated as duplicate automatically |
| Two texts differing in monetary amounts or effective dates | Not duplicate |
| Two texts differing in negation words | Not duplicate |
| Two chunks with identical content from different sources | May merge context content while preserving provenance |
| Two chunks with identical content under different ACLs | Must not break permission boundaries |
| Same ID but different hash | Detect update or conflict |
| Different IDs but same hash | Detect exact content duplicate |
| Two semantically close passages with different conditions | Keep separate |
| Same chunk appearing across multiple queries | Place content into context once; retain ranks and sources |

In addition to unit tests for the normalizer and hash, write integration tests with the vector store to verify behavior on duplicate IDs, upserts, deletes, and reads. Also test retrieval to ensure dedup neither drops citations nor leaks out-of-scope metadata into responses.

## 18. Process for Selecting and Applying Dedup Rules

When onboarding a new document source into the pipeline, follow this sequence:

1. Identify the unit requiring duplicate detection: file, Document, chunk, or retrieval result.
2. Define the uniqueness scope: system-wide, tenant, collection, namespace, or version.
3. Design stable IDs aligned with document and chunk lifecycles.
4. Select normalization rules tailored to the content type.
5. Generate document hashes and chunk hashes, storing the normalizer version.
6. Define semantics for same ID with differing content.
7. Define how provenance, authority, version, and ACLs are preserved when content duplicates occur.
8. Select a near-duplicate method if needed and build a dedicated evaluation dataset.
9. Test the vector store's add/upsert/delete behavior.
10. Measure duplication rate, false positives, false negatives, and citation quality after rollout.

Start with ID duplicates and exact content hashes because they have clear criteria, are easy to test, and carry lower risk than near-duplicates. Add near-duplicate mechanisms only for specific problems that exact hashing cannot solve and once threshold evaluation data is available.

## 19. Production Readiness Checklist for Deduplication

- ID duplicates, exact content duplicates, and near-duplicates are clearly distinguished.
- IDs have an explicit uniqueness scope by tenant, source, version, and chunk.
- Content hashes are computed from versioned normalized content.
- Original content is preserved intact for citation and verification.
- Normalization rules do not strip Vietnamese diacritics, numbers, negations, or meaningful structure.
- Document hashes and chunk hashes are applied at the appropriate levels.
- Same ID with differing hash is handled as an update or conflict under explicit rules.
- Identical content across different sources preserves provenance and authority.
- Different versions or effective dates are not mistakenly merged.
- Dedup never crosses tenant or ACL boundaries.
- Result dedup preserves origin and ranking from each retriever.
- Near-duplicate detection is calibrated with evaluation data and does not automatically erase business differences.
- Vector store duplicate-ID behavior has been tested.
- Citations, caching, logging, and auditing remain accurate after merging.
- Metrics track false positives, false negatives, and cost savings.

In Spring AI RAG, a sound duplicate definition combines stable identifiers, content fingerprints, and source context. IDs manage record lifecycles; hashes identify exact copies; near-duplicate detection surfaces similar content for inspection. By keeping provenance, version, and ACLs intact, the system reduces redundant data while preserving the evidence and citations needed for accurate answers.
