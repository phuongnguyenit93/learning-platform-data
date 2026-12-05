# Designing Stable Citation Codes per Response

In a Spring AI RAG application, an answer may rely on multiple retrieved `Document` objects. Readers need to know which document, which version, and which location in the source each conclusion comes from. If the model is left to make up document names or generate URLs on its own, citations may not exist, may point to the wrong version, or may lead to a source the user is not authorized to view.

A reliable design generates citation codes on the application side from the metadata of the documents actually selected as context. These codes are placed into the prompt for the model to reference, then validated and mapped back on the server before returning the response. It is important to distinguish stable source identifiers from short labels such as `[S1]`: the source identifier is tied to the document and version, whereas the `[S1]` label is typically only stable within the scope of a single response.

## 1. What problem do citations need to solve?

A RAG answer can be factually right in content yet still hard to verify if it does not indicate where the evidence resides. Citations help users inspect the original document, confirm the version, and understand the limits of the conclusion.

A useful citation must meet the following conditions:

- Point to a source actually retrieved and used in the context.
- Identify the exact document version that provided the evidence.
- Include a sufficiently specific location such as section, page, line, or passage.
- Not have its target altered when the source document is updated.
- Be verifiable and subject to authorization on the server side.
- Be able to reconstruct a response's citation mapping after the request ends, if the product needs to store history.

For example, the statement "The readiness probe must succeed before the application receives traffic" should cite the deployment guide, version `v4`, section `Readiness checks`. A link that only opens the latest version of the document page might take the reader to content different from what the model used. Therefore, citations must be tied to a specific version.

## 2. Distinguishing source identity and citation label

A single ID should not be used for both long-term source identity and the display label in the answer.

| Concept | Stability scope | Example | Purpose |
|---|---|---|---|
| `source_id` | Logical document in the source system | `deployment-guide` | Identify the document across ingestions |
| `source_version` | An immutable content version | `v4` or revision ID | Identify the content that was used |
| `evidence_location` | Location within the source version | `readiness-checks`, page 12 | Show where the evidence lies |
| `source_key` | Internal key from tenant + source + version | Identifier tuple or hash | Deduplication and stable lookup |
| `citation_id` | Short label within one response | `S1`, `S2` | Help the model and reader reference the source |
| `response_id` | One answer generation call | `resp-...` | Store the response's citation mapping |

`source_key` can be computed from the triple `tenant_id`, `source_id`, and `source_version`. When a document has multiple chunks, chunks from the same document and version share one `source_key`. If two tenants have documents with colliding `source_id` values, they must still have distinct keys.

`citation_id` is usually assigned in the order of the final context, such as `[S1]`, `[S2]`. If the same document is used in multiple passages within the same response, the registry must return the same label. This label is not necessarily identical in the next response because the source set or retrieval order may change. If a persistent ID across multiple responses is needed, use `source_key` or a separately managed public source code rather than relying on sequential numbers `[S1]`.

## 3. Choosing citation granularity

Before assigning IDs, you need to decide whether a citation represents a document, a document version, or a specific evidence passage.

| Granularity | Identity key | When appropriate | Limitations |
|---|---|---|---|
| Logical document | `source_id` | Sources without versions or only needing an overview page | Does not show which content was used |
| Document + version | `source_id + source_version` | Documents with update history needing answer reproducibility | Reader may have to search for the section themselves |
| Version + location | `source_id + source_version + location` | Need to cite specific pages, sections, lines, or passages | One response may have multiple citations for the same document |

For technical RAG, it is usually best to assign one label per document and version, then attach one or more evidence locations. This avoids creating multiple labels just because the retriever returned adjacent chunks from the same document. If the product needs to cite exact passages individually, version + location granularity can be used.

Do not use a random `chunk_id` as the display citation. A chunk is a storage and retrieval unit; chunk boundaries can change when switching parsers or splitting strategies. Citations should point to the logical source and a location meaningful to readers.

## 4. Metadata required from the ingestion step

Citations are accurate only when source metadata is preserved across ingestion, indexing, retrieval, and context building. A `Document` can carry these fields:

| Metadata | Example | Used for |
|---|---|---|
| `tenant_id` | `tenant-a` | Distinguishing ownership scope |
| `source_id` | `deployment-guide` | Identifying the logical document |
| `source_version` | `v4` | Tying the citation to the retrieved version |
| `source_title` | `Deployment Guide` | Display name for the reader |
| `source_uri` | Internal URI of the document | Server builds links when the user is allowed to open it |
| `section_id` | `readiness-checks` | Stable section location |
| `page_number` | `12` | Location in PDFs or paginated documents |
| `start_line`, `end_line` | `80`, `96` | Line range in text/code documents |
| `chunk_id` | `chunk-018` | Tracing the retrieval unit |
| `published_at`, `status` | Publication timestamp, `published` | Determining document status |

Not every source has page numbers or line numbers. Only store locations that the parser can reliably determine. If `source_id` or `source_version` is missing in a system requiring versioned citations, that document lacks sufficient provenance to become citable evidence.

Example of creating a `Document` with metadata:

```java
Document chunk = new Document(
    "chunk-018",
    "The readiness probe must succeed before the application receives traffic.",
    Map.of(
        "tenant_id", "tenant-a",
        "source_id", "deployment-guide",
        "source_version", "v4",
        "source_title", "Deployment Guide",
        "source_uri", "kb://runbooks/deployment-guide",
        "section_id", "readiness-checks",
        "page_number", 12,
        "chunk_id", "chunk-018"
    )
);
```

The example assumes all values in `Map.of` are non-null. If metadata can be missing, build the map conditionally and validate required fields before putting the document into context. Do not infer a version from file modification times or invent page numbers to make citations look complete.

## 5. Building a per-response citation registry

The registry is the lookup table between `citation_id` and verified source identities. It is created after retrieval, permission filtering, reranking, deduplication, and context selection are complete. At this point, the document list is ready to be placed into the prompt.

A registry can store:

```java
record SourceIdentity(
    String tenantId,
    String sourceId,
    String sourceVersion
) {}

record EvidenceLocation(
    String sectionId,
    Integer pageNumber,
    Integer startLine,
    Integer endLine
) {}

record CitationEntry(
    String citationId,
    String sourceId,
    String sourceVersion,
    String title,
    List<EvidenceLocation> locations
) {}
```

`SourceIdentity` is the internal key for grouping chunks from the same document and version. `CitationEntry` is the display data that can be returned to the client after authorization checks; internal URIs and tenant info do not need to appear in the public payload.

Example registry skeleton using `LinkedHashMap` to preserve label assignment order:

```java
public final class CitationRegistry {

    private final Map<SourceIdentity, MutableCitation> entries =
        new LinkedHashMap<>();

    public String register(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        String tenantId = required(metadata, "tenant_id");
        String sourceId = required(metadata, "source_id");
        String version = required(metadata, "source_version");
        SourceIdentity identity = new SourceIdentity(
            tenantId, sourceId, version
        );

        MutableCitation entry = entries.computeIfAbsent(
            identity,
            key -> new MutableCitation("S" + (entries.size() + 1), metadata)
        );

        entry.addLocation(locationFrom(metadata));
        return entry.citationId();
    }

    public List<CitationEntry> snapshot() {
        return entries.values().stream()
            .map(MutableCitation::toImmutableEntry)
            .toList();
    }

    private static String required(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        if (value == null || value.toString().isBlank()) {
            throw new IllegalArgumentException(
                "Missing citation metadata: " + key
            );
        }
        return value.toString();
    }

    // MutableCitation and locationFrom(...) are application logic.
}
```

This is an illustrative skeleton; `MutableCitation` needs to hold the label, title, and a deduplicated set of `EvidenceLocation` items. `locationFrom` only creates locations from actually available metadata. When a document has multiple chunks, `register` returns the same `citation_id` and adds the new location to the existing entry.

Before calling `register`, the document list should have a deterministic order. You can use the final retrieval rank, then tie-break by `source_id`, `source_version`, and `chunk_id`. If the input order is unstable, the same question can swap `[S1]` and `[S2]` between two runs even when the sources do not change.

## 6. Assigning labels after finalizing the context

Do not assign citation IDs as soon as a source returns the first candidate. After retrieval, the system may filter out unauthorized documents, drop duplicate chunks, rerank, or trim the context to fit the token budget. If labels were assigned before these steps, the registry could contain sources not actually sent to the model, or the label ordering could shift.

Recommended order:

1. Retrieve candidates from sources.
2. Apply tenant, ACL, status, and version filters.
3. Merge, deduplicate, and rerank.
4. Select the documents that actually go into the final context.
5. Sort deterministically by rank and defined tie-breakers.
6. Create the registry and assign `S1`, `S2`, ...
7. Freeze the registry for the current request before rendering the context.

If the context is subsequently modified, rebuild the registry and render a new prompt before calling the model. Never reuse labels assigned for a different set of sources.

## 7. Injecting citation markers into the model context

After the registry is created, the formatter adds labels to each document passage. Chunks from the same source and version must share the same label.

Example context:

```text
[Source S1]
Title: Deployment Guide
Version: v4
Location: Readiness checks, page 12
Content:
The readiness probe must succeed before the application receives traffic.

[Source S2]
Title: Platform Operations Policy
Version: 2026-04
Location: Release approval
Content:
Production configuration changes must be approved by the person in charge.
```

In the prompt, instruct the model to place markers immediately after supported claims:

```text
Please answer based on the documents in the context.

- Place source codes such as [S1] immediately after the sentence or point supported by the source.
- Only use codes that appear in the context.
- Do not invent codes, document names, versions, or URLs.
- If no source supports a claim, do not attach a citation to that claim.
- If sources conflict, cite the relevant sources and describe the difference.
- If the context lacks sufficient evidence, clearly state that there is not enough information.
```

Markers are reference symbols within the prompt, not access grants. The model only sees the labels and the selected content; the server retains the real registry for verification and link generation.

## 8. Labeling Documents with a formatter

In Spring AI, you can use `documentFormatter` on `ContextualQueryAugmenter` or a dedicated context builder to render source labels. The formatter needs to receive the registry created for that exact request.

Example application-level formatting function:

```java
String formatDocument(
        Document document,
        CitationRegistry registry) {

    String citationId = registry.register(document);
    Map<String, Object> metadata = document.getMetadata();

    String title = Objects.toString(
        metadata.get("source_title"), "Untitled document"
    );
    String version = Objects.toString(
        metadata.get("source_version"), "unknown"
    );
    String section = Objects.toString(
        metadata.get("section_id"), ""
    );

    return """
        [Source %s]
        Title: %s
        Version: %s
        Location: %s
        Content:
        %s
        """.formatted(
            citationId,
            title,
            version,
            section,
            document.getText()
        );
}
```

When using `ContextualQueryAugmenter.documentFormatter`, you can create a formatter per request so it uses the corresponding registry. Do not put the registry in a shared mutable singleton across requests; doing so would allow two concurrent users to overwrite each other's labels or mix sources. Use a per-request object, pass it explicitly through the pipeline, or store it in a context with a controlled lifecycle.

Example wiring the formatting function with a list of `Document`s:

```java
Function<List<Document>, String> documentFormatter = documents ->
    documents.stream()
        .map(document -> formatDocument(document, registry))
        .collect(Collectors.joining("\n\n"));
```

`registry` in the example is an instance specific to the current request. When integrating with long-lived configured advisors, use a context builder/augmenter that can accept a per-request registry or a dedicated orchestration step; do not capture a shared mutable registry inside a singleton bean.

If using `QuestionAnswerAdvisor`, that advisor's template and formatter have their own contracts. Regardless of which advisor is used, the principle remains that markers are generated from real `Document`s and the registry must remain on the server side until answer verification completes.

## 9. Validating citations after the model responds

Do not trust every marker the model generates. The model might produce `[S9]` even when the context only had `[S1]` and `[S2]`, duplicate labels, or attach a syntactically valid label to an unsupported claim.

A baseline verification step:

1. Extract markers according to the defined syntax.
2. Compare each marker against the set of IDs in that response's registry.
3. Reject, strip, or flag non-existent markers.
4. Confirm the citation still points to the recorded source version and location.
5. Check that the user still has permission to view the source when opening the citation.
6. Build the response payload from the server-side registry, not using model-written titles or URLs.

Example simple validator:

```java
record CitationValidation(
    Set<String> validIds,
    Set<String> unknownIds
) {}

CitationValidation validateMarkers(
        String answer,
        Set<String> registryIds) {

    Set<String> found = extractCitationMarkers(answer);
    Set<String> valid = new LinkedHashSet<>(found);
    valid.retainAll(registryIds);

    Set<String> unknown = new LinkedHashSet<>(found);
    unknown.removeAll(registryIds);

    return new CitationValidation(valid, unknown);
}
```

`extractCitationMarkers` must be written for the chosen output format and avoid mistaking markers inside code blocks or verbatim quoted text. This validator only confirms that the marker exists in the registry; it does not yet prove that the source actually supports the accompanying claim.

If unknown markers are detected, you can run a bounded citation-repair step instructing the model to only use valid IDs, or return the answer flagged for review. Do not blindly replace `[S9]` with `[S1]` by guessing, as that can attach the wrong evidence.

## 10. Checking whether the source supports the claim

A citation valid by identifier is not necessarily accurate in content. For example, `[S1]` exists but only discusses readiness probes, whereas the cited sentence discusses embedding timeouts. This is a citation with a valid ID whose evidence does not support the claim.

Three levels of verification should be distinguished:

| Level | Check question | How to implement |
|---|---|---|
| Marker validity | Does the ID exist in the registry? | Compare against the ID set |
| Source validity | Do the source, version, and location exist and is the user allowed to view them? | Look up registry and check ACL |
| Claim support | Does the source content support the cited claim? | Match evidence spans, evaluator, or human reviewer |

For important claims, you can instruct the model to return a structure containing each claim and its list of citation IDs, then verify the IDs and check the claim against the evidence passage. If using structured output, the schema only helps with formatting; the application must still verify all IDs and content. An automated scoring model can assist with screening, but should not be the sole basis for high-risk decisions.

An application-level response envelope might look like:

```java
record AnswerResponse(
    String responseId,
    String answer,
    List<CitationEntry> citations,
    String citationValidationStatus
) {}
```

`citations` is built from the verified registry, not from a source list written by the model itself. `citationValidationStatus` can distinguish `VALIDATED`, `PARTIAL`, or `REVIEW_REQUIRED` depending on product policy.

## 11. Generating secure citation links

Do not use model-generated URLs. When the client requests to open `[S1]`, the server looks up the mapping for `response_id` and `citation_id`, checks the current user's permissions, and only then generates the URL or returns the source content.

An endpoint might take the form:

```text
GET /responses/{responseId}/citations/{citationId}
```

The server performs these steps:

1. Verify the response belongs to the right tenant and the user is authorized to access it.
2. Look up the citation in the stored registry for that response.
3. Verify the recorded source version and location.
4. Check current ACLs, revocation status, and retention policies.
5. Generate an internal link or open the exact source version.

Do not return the raw internal `source_uri` directly if it reveals buckets, private network paths, or access tokens. You can use an intermediary route to check permissions and issue a short-lived URL. A citation ID is not a secret, bearer token, or capability; knowing `[S1]` does not imply permission to open the source.

If a document has been revoked, the system can display "Source no longer available" or a policy-appropriate notice. Do not silently switch the citation to the latest version because the new content may differ from the evidence used when generating the answer.

## 12. Maintaining mappings across multi-turn conversations

The label `[S1]` only has meaning within a single response. On the next turn, `[S1]` may refer to a different source. Therefore, the client should not store the bare string `[S1]` and use it to open a document in another response.

If citations need to persist after the request finishes, store a mapping snapshot:

| Stored field | Purpose |
|---|---|
| `response_id` | Identifies the response containing the citation |
| `citation_id` | Label such as `S1` in that response |
| `tenant_id` | Ownership scope and permission checks |
| `source_id` | Logical document |
| `source_version` | Version that was used |
| `locations` | Section, page, or line range |
| `created_at` | Timestamp when the mapping was created |
| `registry_version` | Citation schema/logic version if migration is needed |

It is not necessary to store full chunk text in the registry. You can store identifiers and locations, then retrieve the immutable version when the user opens the citation. If the source no longer retains old versions, store an evidence snapshot per retention policy or clearly communicate reproducibility limits.

When a user follows up with "What does source S1 say?", the application must look up the registry of the previous response in the same conversation, verify permissions, and then resolve the reference. Do not treat `S1` as a global source ID.

## 13. Handling multiple chunks, multiple locations, and duplicate documents

The retriever may return multiple chunks from the same document. If each chunk receives a separate citation, the answer will have too many labels and readers will find it hard to recognize they belong to the same source.

Several useful rules:

- Merge chunks sharing `tenant_id + source_id + source_version` into a single document-level citation.
- Store multiple `EvidenceLocation` entries within the same entry.
- Merge adjacent line or page ranges when doing so does not sacrifice precision.
- If the same content appears in two versions, keep two distinct citations.
- If the same source ID appears in two tenants, do not merge them.
- If two independent sources have identical content, keep separate provenance unless the system has a verified canonicalization rule.

For example, three chunks from `deployment-guide@v4` in sections `readiness`, `rollback`, and `health-check` can all be referenced via `[S1]`; the registry stores all three locations. A chunk from `deployment-guide@v5` must have a different label because the source content changed.

## 14. Evaluating citation quality

Do not merely count markers in the answer. Measure validity, coverage, and source support.

| Metric | Interpretation |
|---|---|
| Citation validity rate | Proportion of markers pointing to IDs present in the registry |
| Source resolution rate | Proportion of citations resolving to the exact source version and location |
| Citation coverage | Proportion of claims needing citation that have at least one valid citation |
| Citation precision | Proportion of claim-citation pairs where the source actually supports the claim |
| Evidence completeness | Proportion of required points with retrieved and cited evidence |
| Unsupported claim rate | Proportion of important claims without supporting evidence |
| Version correctness | Proportion of citations pointing to the exact version used |

Evaluation sets should include single-source questions, multi-source questions, multi-version questions, unanswerable questions, conflicting sources, and multi-chunk documents. For each question, store expected facts and evidence spans. Evaluate both the answer and the citation mapping after model generation.

An answer with many citations is not necessarily good. If citations do not support the claims or point to the wrong version, a high count can mislead readers. For legal, financial, security, or critical operational information, include a human review step for high-impact claims.

## 15. Security and privacy of the citation registry

The registry contains information that can reveal which documents were retrieved, which versions are in use, and what topics a user asked about. Even without storing chunk contents, source IDs or locations can still be sensitive data.

- Create registries per request/response; do not use a mutable singleton shared across users.
- Include the tenant in the internal key and check permissions before issuing citations.
- Do not let the client send `source_id`, `tenant_id`, or URLs to override the registry.
- Do not use citation IDs as authentication tokens.
- Only retain registry snapshots for as long as required by retention policies.
- Restrict read access to response mappings and audit source opens if needed.
- Do not record source URIs, customer names, or sensitive locations in metric labels.
- When permissions are revoked, re-check ACLs when the user opens the citation.

In particular, permission filtering must occur before documents are placed into context. Checking ACLs when opening a link is an additional safeguard, not a replacement for retriever-level filtering. Never expose unauthorized documents to the model and merely hide the citation in the UI.

## 16. Common pitfalls

| Symptom | Cause | Remedy |
|---|---|---|
| Same source has multiple labels in one answer | Registry keyed by chunk ID | Group by tenant, source ID, and version |
| `[S1]` in a later turn opens the wrong document | Treating response-local label as global ID | Look up by `response_id + citation_id` pair |
| Citation opens the latest version | URL points to a mutable alias | Store and open the immutable source version |
| Model produces non-existent `[S9]` | Not validating markers after generation | Cross-check registry and handle unknown markers |
| Citation has valid ID but wrong content | Only checking marker validity | Verify claim support using evidence spans |
| Internal link leaked | Placing raw URI in prompt or response | Use server-side resolver and check ACLs |
| Citation numbers change after reranking | Assigning labels before final context is locked | Only create registry after dedup, rerank, and context selection |
| Two tenants merged into the same source | Key omits tenant | Include tenant in `SourceIdentity` |
| Unable to open source after revocation | Undefined source lifecycle policy | Return unavailable status; do not silently switch versions |
| Citation lacks location | Ingestion dropped section/page/line metadata | Populate provenance from parser and validate before indexing |

## 17. Implementation workflow in Spring AI RAG

A workflow you can apply is as follows:

1. **Ingestion:** attach `source_id`, `source_version`, title, URI, and source location to each `Document`'s metadata.
2. **Retrieval:** apply tenant, ACL, status, and version filters before returning documents.
3. **Context selection:** rerank, deduplicate, and enforce token limits to finalize the document list.
4. **Registry:** create `SourceIdentity` from tenant, source ID, and version; assign response-local labels in deterministic order.
5. **Formatting:** place markers along with title, version, location, and content into context.
6. **Generation:** instruct the model to place markers after claims and not fabricate sources.
7. **Validation:** extract markers, verify against the registry, version, and claim support according to risk level.
8. **Response:** return the answer along with server-generated citation entries.
9. **Resolution:** when the user opens a citation, look up the snapshot by response ID and check current ACLs.
10. **Evaluation:** measure citation validity, coverage, precision, version correctness, and source resolution.

In Spring AI, `Document` provides content and metadata for building provenance; `ContextualQueryAugmenter.documentFormatter(...)` can format documents into a context string. The registry and citation validation steps are typically application logic because they must bind to a response ID, user identity, and specific source system.

A stable citation code is neither a randomly generated number nor a label invented by the model. It is the result of explicit identification rules, built from verified sources, tied to a version and location, stored in the response's registry, and validated before display. When designed this way, users can trace any claim in an answer back to the exact evidence Spring AI RAG used.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
