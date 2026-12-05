# Preserving Provenance and Access Permissions After Merging

In a Retrieval-Augmented Generation (RAG) application, search results can originate from multiple `VectorStore` instances, multiple corpora, or multiple retrieval branches such as vector search, keyword search, and reranking. Before placing retrieved passages into the prompt, the application typically deduplicates, fuses rankings, and selects a final context set. These merging steps ensure the answer has sufficient evidence, yet they can strip away critical information if only text and scores are kept.

Every result passage must preserve **provenance**: which document it came from, which source, which version, which location, and which retrieval branch found it. At the same time, whether the user is permitted to read a result must be enforced throughout retrieval, merging, prompt construction, citation rendering, and caching. A chunk with a high score or useful text must still be excluded from the context if the user lacks access permission.

In **SPRING_AI_RAG**, Spring AI provides `Document` with an ID, content, and metadata; `VectorStore` returns retrieved documents; and advisor/retriever components can inject them into the chat pipeline. Applications must build their own rules to normalize results, preserve provenance, and enforce per-source permissions. This lesson explains how to design a result model, merge without losing provenance, apply authorization before and after merging, and build safe citations and auditing.

## 1. Why Must Provenance Survive After Merging?

Suppose a question asks for the return procedure for an activated device. Vector search finds a passage in the return policy; keyword search finds operational instructions from the support team; another store holds an FAQ with a similar answer. During merging, the application might drop two duplicate passages and keep only one copy.

If post-dedup results retain only `text`, the application no longer knows whether the passage came from the policy or the FAQ. When generating an answer, the system may cite the wrong source, display a link the user is not authorized to view, or be unable to explain why the passage was selected. If a document is revoked or permissions change, the application also struggles to identify which chunks must be removed.

Provenance must be preserved through at least these stages:

1. Data sources are registered and queried.
2. Documents/chunks are normalized into a shared result structure.
3. Results are deduplicated, fused, and reranked.
4. Final context is selected for the prompt.
5. Answers are attached with citations and returned to the user.
6. Logs, traces, caches, and audits record necessary decisions.

Provenance does more than display sources. It serves as the foundation for permission checks, version verification, conflict resolution, and reproducing results during incident investigations.

## 2. Distinguishing Source, Document, Chunk, and Retrieval Event

A source can hold many documents; a document can be split into many chunks; the same chunk can appear in results from multiple retrieval branches. Therefore, do not use a single ID across all levels.

| Level | Suggested Identifier | Meaning |
|---|---|---|
| Source | `source_id` | Store or system owning the data, e.g., `policy-store` |
| Document | `document_id` | Original document within the source, e.g., `refund-policy-v3` |
| Document version | `document_version` | Document version or revision |
| Chunk | `chunk_id` | Passage embedded and retrieved |
| Chunk location | `page`, `section`, `offset` | Position to reopen the exact passage in the document |
| Retrieval event | `retrieval_run_id`, `query_id` | The search execution that returned the chunk |
| Retrieval branch | `retrieval_method` | Vector, keyword, hybrid, source adapter, or reranker |

The key identifying a chunk in the merging system should be namespaced, such as:

```text
policy-store:refund-policy-v3:chunk-0042
support-kb:refund-policy-v3:chunk-0042
```

Two sources can coincidentally use the same `document_id` or `chunk_id`; never treat them as the same record without verification. An explicit `source_id` prevents ID collisions and preserves clear ownership of the document.

## 3. Designing a Provenance-Aware Result Model

Spring AI's `Document` holds an ID, text, and metadata. When collecting results from multiple adapters, you can map each `Document` into a normalized application-layer DTO. The DTO should carry content, source, permissions, scores, and retrieval history.

Illustrative model example:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record SourceRef(
    String sourceId,
    String sourceType,
    String documentId,
    String documentVersion,
    String chunkId,
    String title,
    String uri,
    Integer pageNumber,
    String section
) {}

record RetrievalEvidence(
    String evidenceId,
    String text,
    SourceRef source,
    Map<String, Object> metadata,
    Double rawScore,
    String scoreType,
    Integer rank,
    List<String> matchedQueryIds,
    List<String> retrievalMethods,
    Instant retrievedAt
) {}
```

These are application-defined DTOs, not built-in Spring AI types. `SourceRef` holds source and location details; `RetrievalEvidence` holds content, raw score, rank, and the branches that retrieved the hit. `matchedQueryIds` and `retrievalMethods` help explain why the evidence appears after merging.

Metadata should be copied via an allowlist of needed fields. Do not forward arbitrary metadata blindly into prompts or logs, as metadata may contain internal details, sensitive paths, or untrusted fields. Critical fields such as `tenant_id`, `classification`, `document_version`, and effective status must follow consistent types and conventions.

## 4. Do Not Lose Provenance During Deduplication

When the same chunk is found by multiple branches, the application usually keeps one copy of the content to avoid repeating it in the prompt. However, deduplication must not erase information about the other occurrences.

For example, both vector search and keyword search return chunk `policy-store:refund-v3:chunk-12`. Rather than keeping one copy and discarding everything else:

- Keep one representative evidence item with canonical content.
- Merge the `matchedQueryIds` and `retrievalMethods` lists.
- Store ranks/scores per branch; do not overwrite one backend's raw score with another backend's score.
- Preserve the original document's `SourceRef`.
- Record the deduplication rule applied if needed for auditing.

If two chunks have identical content but originate from two different documents, do not automatically collapse them into a single source. You can create an equivalence group while keeping the list of all member sources, versions, and separate permission states. A copy in a public document does not grant read access to a matching copy in an internal document.

### Example: Merging Retrieval Metadata

```java
record RetrievalTrace(
    List<String> matchedQueryIds,
    List<String> retrievalMethods,
    Map<String, Integer> rankByMethod,
    Map<String, Double> scoreByMethod
) {}

// When the same evidenceId appears again:
// 1. Keep the verified SourceRef and content.
// 2. Add the new query/method to the collection.
// 3. Store rank and score under separate method keys.
// 4. Do not sum raw scores from different metrics directly.
```

When using Reciprocal Rank Fusion (RRF), the fusion score can be stored separately from original scores. For example, `fusionScore` is a rank-aggregation result; it does not replace cosine similarity or distance returned by a vector store. Keeping these fields distinct aids investigation and ranking reproduction.

## 5. Authorization Must Be Applied Before Querying Sources

Checking permissions only after merging is not enough. If the application already retrieved data the user is not authorized to read, that data may already have entered logs, traces, caches, or prompts before being filtered out.

Before fanning out or calling a source, the server must:

1. Authenticate the user and extract tenant, roles, groups, and document permissions from a trusted security context.
2. Determine the list of sources the user is permitted to query.
3. Build metadata filters or query conditions tailored to each source's schema.
4. Query only authorized sources, enforcing mandatory filters at the backend whenever possible.
5. Restrict the metadata fields returned from sources to what the application needs.

For instance, a user in `tenant-42` may have access to the product guides store but not the HR records store. A router or LLM must never unilaterally decide that the HR store looks relevant and query it. Permissions are determined upfront by server-side policy.

Filters must be built from the authenticated principal, never from the question, query expansion, or client-modifiable parameters. Never concatenate user input directly into `filterExpression`. With multiple backends, each adapter may use a different filter grammar; translate the shared policy into appropriate conditions and verify each adapter enforces them.

## 6. Re-Checking Permissions After Merging

After retrieval, results must be verified again before entering the context. This acts as a defense-in-depth layer to catch missing metadata, misconfigured filters, adapter bugs, or permissions revoked mid-request.

A post-check workflow can include:

- Verifying `sourceId` is in the request's authorized source list.
- Verifying the evidence's tenant and classification match the principal.
- Verifying the document remains active, neither revoked nor expired.
- Calling an authorization service for documents with fine-grained ACLs if vector store metadata is not authoritative.
- Dropping unverifiable evidence and recording the reason safely.
- Constructing context strictly from the verified evidence set.

Metadata in a vector store is often a filtering replica that can lag behind the primary ACL system. For sensitive data, the authoritative permission source must be the official identity or ACL management system. Metadata filters narrow queries, but they should never be the sole proof that a user may read a document.

### Post-Merge Permission Check Pseudocode

```text
authorizedSources = policy.allowedSources(principal)
rawHits = queryOnly(authorizedSources, trustedFilters)
mergedHits = mergeAndDeduplicate(rawHits)
visibleHits = []

for hit in mergedHits:
    if hit.sourceId not in authorizedSources:
        continue
    if not aclService.canRead(principal, hit.documentId, hit.version):
        continue
    if not documentRegistry.isActive(hit.documentId, hit.version):
        continue
    visibleHits.add(hit)

context = buildContext(visibleHits)
```

This pseudocode illustrates the principle. In real implementations, ACL and status checks require timeouts, controlled caching, and a fallback policy when the authorization service is unavailable. For sources requiring mandatory permission checks, verification failures must fail closed: exclude that document from the prompt.

## 7. Access Permissions Must Hold All the Way to Citation Rendering

A common mistake is checking permissions at retrieval time while building citations from raw metadata without re-checking. Permissions can be revoked during processing, a document's classification may change, or a source link may point to a resource the user is no longer allowed to view.

When generating citations:

1. Use only authorized evidence.
2. Generate stable response-scoped citation IDs, such as `[S1]`.
3. Map `[S1]` to a verified `SourceRef`.
4. Check that the user is permitted to open the displayed title, URL, page, or excerpt.
5. Do not expose internal source IDs, file paths, or sensitive repository names unnecessarily.
6. If permissions change before the user opens a link, the document endpoint must still enforce ACLs on access.

Citation mapping example:

| Citation | Displayed Source | Location | Internal Data Retained |
|---|---|---|---|
| `[S1]` | Return Policy | Section 4.2 | `source_id`, `document_id`, version, chunk ID |
| `[S2]` | Support Guide | Page 7 | `source_id`, `document_id`, version, page number |

The LLM may be instructed to insert citation markers into its answer, but the application must verify that each marker exists in the valid evidence list. If the model invents `[S9]` outside the map, never turn it into a URL or source. Citations must be mapped and validated by the application.

## 8. Handling Sources with Different Permissions or Overlapping Content

Suppose two stores hold nearly identical content:

- Store A contains public documentation readable by all users.
- Store B contains an internal runbook readable only by the operations team.

If a regular user queries both stores and deduplicates by content, the system might keep the copy from Store B because it has a higher score and expose the internal source. Conversely, if the public copy's metadata is overwritten by the internal copy's metadata, the system might mistakenly block valid public evidence.

Therefore, deduplication must retain the list of member sources and evaluate permissions per source. An equivalent-content group may be surfaced only if at least one member copy is readable by the user, and the citation must point to that authorized copy. Never take text from a restricted copy and attach a public copy's citation without verifying both copies are truly equivalent and policy permits using that content.

If content overlaps across different versions or effective dates, do not collapse them into an undifferentiated evidence item. Keep both copies and apply effective-version selection rules; if the authoritative source cannot be determined, surface the conflict rather than picking by score alone.

## 9. Preserving Provenance with RRF or Reranking

When merging multiple retrieval lists, retain both original ranks and fusion scores. RRF uses ranks rather than summing raw scores directly:

\[
RRF(d) = \sum_{r \in R} \frac{w_r}{k_0 + rank_r(d)}
\]

Where (R) denotes the result lists, (w_r) is the retrieval branch weight, and (rank_r(d)) is the evidence's rank within that list. Fusion results should be stored separately from original scores.

A trace structure might include:

```java
record RankedEvidence(
    RetrievalEvidence evidence,
    Map<String, Integer> originalRanks,
    Map<String, Double> originalScores,
    Double fusionScore,
    Double rerankerScore
) {}
```

After reranking, `rerankerScore` does not replace `fusionScore` or `rawScore`. Record the reranker model name and version if rankings must be reproducible. When an evidence item is excluded by authorization, never allow fusion or reranker scores to bring it back into the context.

## 10. Caches Must Be Partitioned by Permissions and Version

Retrieval caching reduces latency and cost, yet a cache key based solely on the query is unsafe in multi-tenant or multi-permission systems. Two users asking the same question may have different sets of authorized documents.

Cache keys should include the appropriate components:

- Normalized query or query embedding version.
- Tenant and principal/permission scope whenever they affect results.
- Authorized source list or policy version.
- Metadata filters, language, and document version.
- Embedding model, index version, and retrieval configuration.

Never use a shared cache to serve evidence belonging to a higher-privileged user to a lower-privileged user. When ACLs change or a document is revoked, invalidate affected caches or re-verify permissions before using a cache hit. For sensitive data, caches may require encryption, short TTLs, and tenant partitioning.

Answer caching demands even greater care than retrieval caching. An answer may contain content synthesized from restricted sources; never share it simply because the query matches. If you cannot prove two requests share identical permissions and context, do not reuse cached answers.

## 11. Permission Revocation and Document Changes in Production

Read permissions can change after documents have been embedded. For example, a document changes from `internal` to `restricted`, a user leaves an authorized group, or a document is revoked. If the vector store holds stale metadata, filters may continue returning invalid hits.

The system needs an ACL and document-status synchronization flow:

1. Receive permission or status change events from the source system.
2. Update metadata/index or mark the document as non-retrievable.
3. Evict or invalidate related cache entries.
4. Re-check ACLs at the service layer before placing evidence into context.
5. Record the last sync timestamp and update lag.

For documents requiring immediate revocation, do not rely solely on a periodic sync job. Check ACLs directly or use an appropriate policy-version/revocation mechanism. If the authorization source is unavailable and current permissions cannot be verified, never fall back to stale cache entries to serve sensitive data.

## 12. Post-Merge Observability and Auditing

To explain why a passage appeared in the context, you must be able to trace its path from source to response. An audit record can store:

| Field | Purpose |
|---|---|
| `trace_id` | Links steps within a single request |
| `principal_ref` | Pseudonymized identifier of the user or service principal |
| `source_id` | Queried source |
| `document_ref` / `chunk_ref` | Selected document and chunk, optionally pseudonymized |
| `retrieval_method` | Vector, keyword, hybrid, reranker |
| `rank` / `fusion_score` | Explains post-merge ordering |
| `authorization_decision` | Allow, deny, or unverifiable |
| `citation_id` | Marker used in the answer |
| `policy_version` | Policy version used for permission evaluation |
| `retrieved_at` | Retrieval timestamp |

Do not log full document contents, sensitive queries, or raw personal identifiers without clear purpose and authorization. Audits should have restricted access, retention limits, and tamper protections. Record only the fields necessary to investigate and substantiate decisions.

Useful metrics:

- Evidence count before and after deduplication.
- Number of evidence items dropped by authorization reason.
- Rate of metadata missing `source_id`, version, or location.
- Rate of unmapped citation markers.
- Rate of cache hits rejected due to ACL changes.
- Number of requests where a mandatory source was unavailable.
- Latency of the authorization service and provenance-validation step.

## 13. Orchestration Example in a Spring AI Application

The example below illustrates the principle: query authorized sources, convert `Document` to provenance-bearing evidence, merge, re-check ACLs, and only then pass context to generation. The `SourceRegistry`, `AccessPolicy`, `DocumentAclService`, `EvidenceMerger` interfaces and DTOs in the example are application-defined components, not built-in Spring AI APIs.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

record AuthorizedSource(String sourceId, VectorStore vectorStore) {}

class SecureRetrievalCoordinator {

    private final SourceRegistry sourceRegistry;
    private final AccessPolicy accessPolicy;
    private final DocumentAclService aclService;
    private final EvidenceMerger merger;

    SecureRetrievalCoordinator(
            SourceRegistry sourceRegistry,
            AccessPolicy accessPolicy,
            DocumentAclService aclService,
            EvidenceMerger merger) {
        this.sourceRegistry = sourceRegistry;
        this.accessPolicy = accessPolicy;
        this.aclService = aclService;
        this.merger = merger;
    }

    List<RetrievalEvidence> retrieve(
            Principal principal,
            String query) {

        List<AuthorizedSource> sources = sourceRegistry
            .authorizedSources(principal, accessPolicy);

        List<RetrievalEvidence> raw = sources.stream()
            .flatMap(source -> search(source, query, principal).stream())
            .toList();

        List<RetrievalEvidence> merged = merger.merge(raw);

        return merged.stream()
            .filter(hit -> aclService.canRead(
                principal,
                hit.source().sourceId(),
                hit.source().documentId(),
                hit.source().documentVersion()
            ))
            .toList();
    }

    private List<RetrievalEvidence> search(
            AuthorizedSource source,
            String query,
            Principal principal) {

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .build();

        List<Document> documents = source.vectorStore()
            .similaritySearch(request);

        return mapWithProvenance(source.sourceId(), documents);
    }
}
```

This is a skeleton showing responsibility boundaries, not a complete production implementation. In a real application, `search(...)` must apply metadata filters constructed from the authenticated principal in each backend's grammar; `mapWithProvenance(...)` must validate required metadata; `merger.merge(...)` must preserve all member sources and traces; and `canRead(...)` must handle revocation status, version, and authorization failures. For sources requiring strict authorization, if the ACL service fails, that evidence must not be returned.

Only after the coordinator returns the valid evidence list does the service construct context and invoke `ChatClient` or the generation advisor. Never pass unverified `raw` or `merged` lists into the prompt. When creating citations, use that same authorized evidence list to build the citation ID → `SourceRef` map.

## 14. Testing Permissions and Provenance

Tests should cover both happy paths and failure modes. A minimum test suite:

| Scenario | Expected Outcome |
|---|---|
| Same chunk returned by vector and keyword search | Only one content copy in context, while both retrieval methods remain in trace |
| Two sources share the same local document ID | No collision because IDs are namespaced by source |
| User lacks permission for a source | Source is not queried or results are blocked before context |
| Tenant metadata missing or mismatched | Access denied by default |
| ACL revoked after indexing | Evidence excluded before generation; related cache invalidated or re-checked |
| Two copies with identical text but different classification | Permissions checked separately per copy; never borrow the public copy's citation |
| Citation marker absent from evidence map | That citation is not emitted |
| One source times out | Source status recorded as timeout, not interpreted as no data |
| Authorization service unavailable | Fail closed for sources requiring permission verification |
| Cache populated by a different principal | Not reused unless permission scopes are equivalent |

Run integration tests against real vector stores/backends to verify filters are applied properly, alongside unit tests for merging, ID namespacing, citation mapping, and policy decisions. Security tests must confirm blocked content never appears in prompts, logs, traces, or caches accessible by another principal.

## 15. Common Pitfalls

- **Keeping only text after merging:** loses source, version, and location needed for citations.
- **Deduplicating by content and dropping secondary sources:** makes it impossible to know that equivalent copies carry different permissions or effective dates.
- **Using local IDs across multiple stores:** ID collisions cause unrelated documents to be merged incorrectly.
- **Checking permissions only after the LLM has received the context:** data has already crossed the security boundary.
- **Trusting ACL metadata in the vector store as the final permission authority:** metadata may be stale or wrong.
- **Generating citations from unchecked raw metadata:** risks exposing restricted links or source names.
- **Summing raw scores across different metrics:** produces wrong rankings and makes decisions hard to reproduce.
- **Keying cache solely on the query:** users with different permissions can receive the same context.
- **Not handling revocation:** revoked documents continue surfacing from stale indexes or caches.
- **Failing to distinguish an empty source from an unavailable source:** answers may falsely claim no documents exist.

## 16. Workflow for Applying This in Spring AI RAG

When merging results from multiple branches or multiple stores, follow this sequence:

1. Authenticate the principal and determine the authorized source list before querying.
2. Build per-source filters from server-side policy.
3. Query and normalize `Document` objects into evidence carrying source, document, version, chunk, and location.
4. Keep raw score, score type, rank, and retrieval method separately per branch.
5. Deduplicate by namespaced identifier; when merging equivalent content, retain the list of member sources.
6. Fuse rankings via RRF or reranking without losing original scores.
7. Re-verify permissions, document status, and version after merging.
8. Construct context strictly from verified evidence.
9. Generate citation IDs from valid evidence and check permissions before displaying sources.
10. Partition caches by tenant/permissions/policy version and invalidate when ACLs change.
11. Log minimal audits and metrics to reproduce decisions without leaking sensitive content.
12. Test scenarios covering duplicates, revoked permissions, source timeouts, invalid citations, and cross-tenant caches.

Preserving provenance and access permissions after merging is essential for a multi-source RAG system to remain explainable and controllable. Every passage entering the context must have clear provenance, be authorized for the current request, and map back to a valid citation. Only when merging preserves this information can a Spring AI application synthesize evidence across multiple stores while protecting data and supporting audits.

## 17. Self-Check

1. Why must `source_id`, `document_id`, and `chunk_id` be separated into distinct identifier levels?
2. When the same chunk appears across multiple retrieval branches, what information must be preserved after deduplication?
3. Why must authorization be checked both before querying and after merging?
4. How can ACL metadata in a vector store become stale, and which system should hold final authority?
5. Why must citations be constructed from verified evidence rather than trusting LLM-generated markers?
6. Which dimensions must retrieval caches be partitioned by to prevent cross-permission leakage?
7. When the ACL service is unavailable, why must sources requiring permission verification fail closed?
