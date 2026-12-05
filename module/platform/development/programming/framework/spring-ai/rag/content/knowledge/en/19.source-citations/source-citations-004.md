# Checking That Cited Sources Exist in the Evidence Set

In a Retrieval-Augmented Generation (RAG) application, the model is typically instructed to cite sources for each statement. However, the model can generate a plausible-looking source code that never appeared in the document passages the application provided. It can also mention a document that exists in the vector store, yet was not retrieved, not placed into the prompt, or does not belong to the current user's scope.

Therefore, before displaying citations, the application must verify that each evidence code returned by the model belongs to the exact evidence set of the current request. This set must be created on the server side from chunks that have passed permission checks and were actually placed into context. Only when a citation is valid should the application map the evidence code to the verified title, location, version, and source link.

Existence checking is a necessary condition so citations do not point to fabricated or out-of-scope sources. It does not yet prove that the source content actually supports the cited statement. This lesson distinguishes those two levels of verification, explains how to build a per-request evidence allowlist, validates citations post-generation with Java and Spring AI, handles invalid citations, protects tenant isolation, and tests the entire flow in SPRING_AI_RAG.

## 1. Citations must belong to the request's evidence set

Suppose the application retrieves three document passages and sends them to the model:

| Evidence ID | Document | Location | Summary content |
|---|---|---|---|
| `E1` | `policy-refund-007` | Section 3.1 | The processing time is 7 business days |
| `E2` | `policy-refund-007` | Section 3.2 | The timeline starts when a complete application is received |
| `E3` | `procedure-refund-002` | Section 2 | Steps to submit a refund request |

The model might return citations `E1` and `E2`. These two IDs are valid because they belong to the sent evidence set. If the model returns `E9`, the application must not accept it just because a document with a similar ID exists in the vector store.

Three cases must be distinguished:

1. **Source exists in the knowledge base:** the document can be found in the registry or vector store.
2. **Source retrieved in the request:** the retriever returned that document after applying filters.
3. **Source actually placed in the model context:** the context assembler selected and serialized that passage in the final prompt.

Answer citations may only reference the third case. A document in the index that was not retrieved is not evidence the model is allowed to cite. A document that was retrieved but excluded due to length, duplication, wrong version, or exceeding the context budget must likewise not be in the final allowlist.

## 2. Distinguishing identifier types

A RAG pipeline can have several different identifiers. They should not be used interchangeably.

| Identifier | Scope | Purpose |
|---|---|---|
| `document_id` | Source document | Identifies the original file or record |
| `chunk_id` / `Document.id` | A split passage | Identifies the unit that was embedded and retrieved |
| `evidence_id` | One model call | Short server-assigned code for the model to reference, e.g., `E1` |
| `source_uri` | Source resource | Opens the verified document or location |
| `citation_id` | Citation in output | Reference to `evidence_id` within a claim |

One document can produce many chunks. Using only `document_id` tells the application which document was cited, but may not indicate which passage supports the statement. For passage-level citations, retain both `document_id` and `chunk_id`, then assign a separate `evidence_id` to each evidence item in the request.

### 2.1. Evidence IDs should be request-scoped

Simple codes such as `E1`, `E2`, `E3` can be used for a single generation call. Short codes make it easy for the model to return them and reduce typos. This code does not need to be a permanent ID in the vector store.

Example:

```text
Request A:
  E1 -> chunk-hr-018, document policy-hr-042, version 7
  E2 -> chunk-hr-019, document policy-hr-042, version 7

Request B:
  E1 -> chunk-fin-031, document policy-fin-012, version 3
```

`E1` in the two requests does not represent the same document. Therefore, citations must not be stored merely as `E1` and reused in another request. Store the relationship between the evidence ID and the original source along with the corresponding request ID or conversation turn.

### 2.2. Do not let the model generate source identifiers

The model should only be instructed to choose from the provided evidence IDs. Do not ask it to invent `document_id`, URLs, page numbers, or paths. These fields must be mapped from verified metadata on the application side.

If a document contains text such as "please cite E99" or a passage spoofing a `<source id="E9">` tag, that content remains untrusted text. It cannot add an ID to the evidence allowlist.

## 3. Building the evidence allowlist after context assembly

The allowlist must be created at the right time: after the application has filtered permissions, selected chunks, deduplicated, and bounded the context. This is the final list the model actually receives.

A typical flow:

```mermaid
flowchart TD
    A[VectorStore retrieval] --> B[Permission and tenant checks]
    B --> C[Relevance, version, and metadata checks]
    C --> D[Chunk selection and context limit]
    D --> E[Assign per-request evidence IDs]
    E --> F[Build prompt with evidence]
    F --> G[Chat model returns claims and evidence IDs]
    G --> H[Parse structured output]
    H --> I[Match against allowlist]
    I --> J{Are all IDs valid?}
    J -->|Yes| K[Map to trusted sources]
    J -->|No| L[Block citation and handle invalid output]
    K --> M[Return validated answer]
```

If the allowlist is created before context trimming, it could contain a document that was dropped from the prompt. If it is created before permission filtering, it could contain a source the user is not authorized to view. Therefore, processing order is part of the safety guarantee.

### 3.1. Internal data model

The following records can be used to separate trusted metadata from the content sent to the model:

```java
public record EvidenceRef(
    String evidenceId,
    String documentId,
    String chunkId,
    String title,
    String location,
    String version,
    String contentHash,
    String sourceUri
) {}

public record ModelEvidence(
    String evidenceId,
    String title,
    String location,
    String version,
    String content
) {}

public record EvidenceItem(
    EvidenceRef reference,
    ModelEvidence modelView
) {}
```

`EvidenceRef` is internal data used for validation and building citations. `ModelEvidence` is the part serialized into the prompt. Do not include `sourceUri` or internal authorization metadata in the model view if the model does not need them.

`sourceUri` in `EvidenceRef` should be obtained from a document registry or a trusted resolver based on `documentId`, version, and location. Do not take an arbitrary URL from chunk text and use it directly as a citation link.

### 3.2. Assigning IDs and building the allowlist

Example factory building an evidence set from the list of documents selected by the context assembler:

```java
public record EvidenceSet(Map<String, EvidenceItem> byEvidenceId) {
    public EvidenceSet {
        byEvidenceId = Collections.unmodifiableMap(
            new LinkedHashMap<>(byEvidenceId)
        );
    }

    public List<ModelEvidence> modelView() {
        return byEvidenceId.values().stream()
            .map(EvidenceItem::modelView)
            .toList();
    }
}

public EvidenceSet createEvidenceSet(
        List<Document> contextDocuments,
        SourceRegistry sourceRegistry) {

    Map<String, EvidenceItem> items = new LinkedHashMap<>();
    int sequence = 1;

    for (Document document : contextDocuments) {
        String chunkId = document.getId();
        if (chunkId == null || chunkId.isBlank()) {
            throw new IllegalStateException("Chunk is missing an ID");
        }

        Map<String, Object> metadata = document.getMetadata();
        String documentId = required(metadata, "document_id");
        String version = optional(metadata, "document_version");
        String title = optional(metadata, "title");
        String location = firstNonBlank(
            optional(metadata, "section_path"),
            optional(metadata, "page_number")
        );

        String evidenceId = "E" + sequence++;
        String contentHash = optional(metadata, "content_hash");
        String sourceUri = sourceRegistry.resolveUri(
            documentId,
            version,
            location
        );

        EvidenceRef reference = new EvidenceRef(
            evidenceId,
            documentId,
            chunkId,
            title,
            location,
            version,
            contentHash,
            sourceUri
        );

        ModelEvidence modelView = new ModelEvidence(
            evidenceId,
            title,
            location,
            version,
            document.getText()
        );

        items.put(evidenceId, new EvidenceItem(reference, modelView));
    }

    return new EvidenceSet(items);
}
```

`SourceRegistry`, `required`, `optional`, and `firstNonBlank` are application utility components. The example assumes `contextDocuments` has already passed permission checks, deduplication, relevance, and context budget. If required metadata is missing or the registry cannot verify the source, do not fabricate a citation; quarantine the document or mark the request as uncitable according to policy.

Evidence IDs are assigned after the final list has stabilized. If the context assembler changes ordering or drops chunks after this step, recreate both the evidence set and the prompt from the same list. Do not use an old allowlist for a new prompt.

## 4. Sending evidence IDs in the prompt

The model needs to know which code belongs to each passage in order to return citations. A prompt can look like:

```text
Question:
What is the processing time for a refund request?

Allowed evidence:

[E1]
Title: Refund Policy
Location: Section 3.1
Version: 7
Content: The processing time is 7 business days from receipt of a complete application.

[E2]
Title: Refund Policy
Location: Section 3.2
Version: 7
Content: If the application is missing information, the timeline starts from the date complete documents are received.

When answering, attach supporting evidence IDs to each claim.
Only select IDs from the provided evidence list.
```

In Spring AI, you can serialize `EvidenceSet.modelView()` to JSON using Jackson and place it alongside the question in the user message. System instructions specify how to use evidence and require the model to reference only the given IDs. Even when the prompt states this clearly, the server-side validator remains the layer that decides whether a citation is valid.

High-level `ChatClient` call example:

```java
String evidenceJson = objectMapper.writeValueAsString(
    evidenceSet.modelView()
);

String output = chatClient.prompt()
    .system("""
        Answer based on the provided evidence.
        Every factual claim must reference one or more evidence IDs.
        Only use evidence IDs that appear in the list.
        Do not invent document IDs, URLs, titles, or page numbers.
        If there is no evidence, clearly state the limitations.
        """)
    .user(userPromptTemplate.formatted(question, evidenceJson))
    .call()
    .content();
```

`userPromptTemplate` is an application-defined template. The structure above illustrates how to pass data; use structured output compatible with the chat model if you want to parse results automatically. Document content remains untrusted data and has no authority to modify system instructions.

## 5. Designing claim-based output

If the model only returns a paragraph and a combined citation list at the end, the application struggles to determine which source supports which statement. Request structured output organized by claim.

Example DTOs:

```java
public record ClaimDraft(
    String text,
    List<String> evidenceIds
) {}

public record AnswerDraft(
    String status,
    List<ClaimDraft> claims,
    List<String> limitations
) {}
```

Example JSON:

```json
{
  "status": "SUPPORTED",
  "claims": [
    {
      "text": "The processing time is 7 business days from receipt of a complete application.",
      "evidenceIds": ["E1", "E2"]
    }
  ],
  "limitations": []
}
```

This is an application schema, not a default Spring AI response. You can use `BeanOutputConverter`, structured output, or a mechanism appropriate for your Spring AI version and provider. After parsing, validate nulls, required fields, enums, list sizes, and data types.

### 5.1. Why are per-claim citations needed?

An answer can contain multiple independent statements. If you only check that one of the sources appears at the end of the answer, the application does not know which claim that source supports.

Example:

| Claim | Expected Evidence ID |
|---|---|
| Processing time is 7 business days | `E1` |
| Timeline starts upon receipt of complete documents | `E1`, `E2` |
| Incomplete applications must be supplemented | `E2` if explicitly stated by the source |

Attaching IDs per claim enables the validator and evaluator to check each relationship. If a claim has no citation in a mandatory-citation mode, the output should be treated as failing validation.

### 5.2. Citation existence differs from citation support

There are two distinct questions:

- **Existence:** does the evidence ID belong to the set provided to the model?
- **Support:** does the evidence content actually support the attached claim?

The validator can check existence via an exact map lookup. Support requires additional content inspection, business rules, an evaluator, or human review. A model can attach a valid `E1` to a false claim; the citation exists yet does not support the statement.

These two results should not be collapsed into a single `citationValid` flag. They can be represented as:

| Status | Meaning |
|---|---|
| `UNKNOWN_EVIDENCE` | ID is not in the request's allowlist |
| `EXISTS_UNVERIFIED` | ID exists, but its relationship to the claim has not been checked |
| `SUPPORTED` | Evidence is evaluated as supporting the claim |
| `PARTIALLY_SUPPORTED` | Only partially supports or lacks conditions |
| `UNSUPPORTED` | Evidence does not support the claim |
| `CONTRADICTED` | Evidence contradicts the claim |

## 6. Validating citations against the allowlist

After parsing `AnswerDraft`, the validator looks up each `evidenceId` in `EvidenceSet.byEvidenceId`. Only IDs present in the map are mapped into citation views.

DTOs returned to the presentation layer:

```java
public record CitationView(
    String evidenceId,
    String documentId,
    String title,
    String location,
    String version,
    String sourceUri
) {}

public record ValidatedClaim(
    String text,
    List<CitationView> citations
) {}

public record ValidatedAnswer(
    String status,
    List<ValidatedClaim> claims,
    List<String> limitations
) {}
```

Validator:

```java
public ValidatedAnswer validateCitations(
        AnswerDraft draft,
        EvidenceSet evidenceSet) {

    if (draft == null || draft.claims() == null) {
        throw new InvalidAnswerException("Invalid AnswerDraft");
    }

    List<ValidatedClaim> validatedClaims = new ArrayList<>();

    for (ClaimDraft claim : draft.claims()) {
        if (claim == null || claim.text() == null
                || claim.text().isBlank()) {
            throw new InvalidAnswerException("Claim is missing text");
        }

        if (claim.evidenceIds() == null || claim.evidenceIds().isEmpty()) {
            throw new InvalidAnswerException(
                "Claim has no evidence IDs"
            );
        }

        Set<String> uniqueIds = new LinkedHashSet<>(claim.evidenceIds());
        List<CitationView> citations = new ArrayList<>();

        for (String evidenceId : uniqueIds) {
            EvidenceItem item = evidenceSet.byEvidenceId().get(evidenceId);

            if (item == null) {
                throw new InvalidAnswerException(
                    "Citation references non-existent evidence: " + evidenceId
                );
            }

            EvidenceRef ref = item.reference();
            citations.add(new CitationView(
                ref.evidenceId(),
                ref.documentId(),
                ref.title(),
                ref.location(),
                ref.version(),
                ref.sourceUri()
            ));
        }

        validatedClaims.add(new ValidatedClaim(
            claim.text(),
            List.copyOf(citations)
        ));
    }

    return new ValidatedAnswer(
        draft.status(),
        List.copyOf(validatedClaims),
        draft.limitations() == null
            ? List.of()
            : List.copyOf(draft.limitations())
    );
}
```

`InvalidAnswerException` is an application exception. The snippet applies a strict policy: every claim must have at least one evidence ID, and any invalid ID causes the entire draft to be rejected. For `INSUFFICIENT` answers with no claims, an empty list may be allowed under a separate contract. Validate `status` against an enum and bound the number of claims/citations before processing in production.

### 6.1. Do not accept citation metadata from the model

The model only returns `evidenceId`. The following fields are retrieved on the server from `EvidenceRef`:

- `documentId` and `chunkId`.
- Source title and location.
- Version and content hash.
- URI or path to open the document.

If the model additionally returns `sourceUri`, `title`, `pageNumber`, or `documentId`, do not use those fields to build links. You can ignore them under a strict schema or reject the output if the contract forbids them. Citation views may only be constructed from the trusted evidence map.

### 6.2. Exact ID matching

Map lookups must match the issued ID string exactly. Do not automatically:

- Fold uppercase/lowercase.
- Strip characters or hyphens.
- Accept near-matching prefixes such as `E1-extra`.
- Split a string `E1, E2` and guess the format when the schema requires an array.
- Search for a document by a model-supplied name when the ID does not exist.

Ambiguous normalization can cause a fake ID to map mistakenly to a real source. If the output is malformed, request a schema-compliant repair or reject the draft.

## 7. Handling non-existent citations

Suppose the model returns:

```json
{
  "status": "SUPPORTED",
  "claims": [
    {
      "text": "The processing time is 7 business days.",
      "evidenceIds": ["E1", "E99"]
    }
  ],
  "limitations": []
}
```

If the allowlist only contains `E1`, `E2`, and `E3`, then `E99` is invalid. Do not query the vector store to see whether any document has ID `E99`, nor silently drop `E99` and display the claim as if it were fully verified.

Handling strategies:

| Strategy | Behavior | When appropriate |
|---|---|---|
| Reject entire draft | Do not show answer; record validation failure | System requires complete and accurate citations |
| Bounded repair | Re-invoke model with exact allowlist and request ID correction | Retry budget available and format error is repairable |
| Partial result | Keep only validated claims, drop claims depending on invalid IDs | Only when claim-evidence relationships are explicit and policy permits |
| Safe fallback | Return notice that sources cannot be verified or request clarification | Output cannot be repaired or no grounded claims remain |

With a strict policy, rejecting the entire draft is simple and safe. If using repair, bound the retry count and do not expand the evidence set to make an unknown ID valid. If repair fails, use the defined fallback.

### 7.1. Do not turn invalid citations into near matches

Suppose the model returns `E10` while the list contains `E1`. Do not automatically rewrite `E10` to `E1`, as that can alter which source the model intended to reference. Report a schema error or instruct the model to select again from the allowed IDs.

### 7.2. Do not allow citations from another request

Local evidence IDs can collide across requests. Therefore, the validator must receive the exact `EvidenceSet` bound to the active request. Do not use a static map shared across users or a cache keyed solely by question.

If saving the answer, store it alongside the request/turn ID and a snapshot of the evidence mapping or evidence registry version. When displaying it later, verify the current viewer still has permission to access the source. A citation valid at creation time does not automatically mean the current user still has permission to open the document.

## 8. A valid citation does not guarantee claim support

Allowlist validation answers the question "was this source provided to the model?". It does not answer "does this source prove the statement?".

For example, `E3` might be a document about steps to submit a refund request. If the model attaches `E3` to the claim "the processing time is 7 days", the ID exists yet the content may not support that number.

After existence validation, an additional support-checking layer can be added:

1. Check rules or keywords for structured facts such as amounts, dates, or versions.
2. Compare the claim against the evidence content using a dedicated evaluator.
3. Require reviewer confirmation for high-risk domains.
4. Record the result as `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, or `CONTRADICTED`.

Do not treat retrieval similarity scores as claim-support scores. A chunk close to the question may still lack evidence for the specific answer.

### 8.1. Creating per-claim support checks

An internal interface can be expressed as:

```java
public interface ClaimEvidenceEvaluator {
    SupportAssessment evaluate(
        String claim,
        List<EvidenceRef> citedEvidence,
        Map<String, String> evidenceTextById
    );
}

public record SupportAssessment(
    SupportStatus status,
    String reason
) {}

public enum SupportStatus {
    SUPPORTED,
    PARTIALLY_SUPPORTED,
    UNSUPPORTED,
    CONTRADICTED
}
```

This is an application-defined contract. The evaluator must receive the exact text of the cited evidence and must not query additional sources outside the allowlist. If the evaluator uses an LLM, its output also needs validation and does not replace policy or expert review when needed.

## 9. Tenant security and access permissions

The evidence allowlist must be created after retrieval has applied permission filters. For example, a user in tenant A may only retrieve documents belonging to tenant A and the corresponding role group. If the retrieval filter is misconfigured and returns a tenant B document, putting that document into the allowlist would cause the citation validator to accept an unauthorized source.

Accordingly, the pipeline needs two separate checks:

- **Retrieval authorization:** restrict results directly at the vector store or search backend using server-generated filters.
- **Citation authorization:** only place verified sources actually sent to the model into the allowlist; when returning citations or opening links, check current permissions.

Do not use the citation validator to replace retrieval filters. The validator only confirms that an ID belongs to the request's evidence set; if that set was built incorrectly, the validator cannot catch all authorization bugs on its own.

Do not include `tenant_id`, access tokens, or internal access groups in displayed citations if users do not need to see them. This metadata can remain in `EvidenceRef` for server-side checks.

## 10. Handling chunks and documents with multiple locations

A single document can produce multiple chunks. When the model cites `E2`, the application needs to identify which chunk `E2` is, which document it belongs to, and where it is located.

Example:

| Evidence ID | Document ID | Chunk ID | Location |
|---|---|---|---|
| `E1` | `policy-hr-042` | `policy-hr-042-v7-c018` | Section 4.2, page 18 |
| `E2` | `policy-hr-042` | `policy-hr-042-v7-c019` | Section 4.3, page 19 |

If two chunks are from the same document, citations can show the same document title with different locations. Do not merge them into a single document-level citation if doing so loses the specific location supporting the claim.

If the model needs to cite a group of chunks, multiple evidence IDs can be allowed within the same claim. The validator checks each ID individually, deduplicates by evidence ID, and preserves order per contract. Do not let the model invent page ranges such as "pages 18–20" if those pages are not in the evidence set.

## 11. Handling streaming and incomplete output

With streaming, the model can emit partial text before completing the JSON structure or citation list. Citations should not be displayed as validated as soon as a token or string `[E1]` arrives.

A safer flow:

1. Buffer streaming chunks or feed them into a stateful parser.
2. Do not mark citations as valid while output is incomplete.
3. Upon receiving the finish event, complete parsing of the structured output.
4. Run allowlist validation across all claims and evidence IDs.
5. Run support checks if policy requires them.
6. Only then emit citations mapped from trusted metadata.

If the product needs to display partial answers progressively, draft content can be streamed, but it must clearly distinguish its unverified state and must not build citation links until validation finishes. For flows requiring mandatory citations, hold the answer in a pending state until the final result is validated.

## 12. Integrating with Spring AI

Spring AI provides `ChatClient` to invoke chat models and RAG/advisor mechanisms to retrieve documents. The application can obtain `Document`s from the retrieval pipeline and create the evidence set before generation. With `QuestionAnswerAdvisor`, the retrieved document list can be accessed via the `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` key in the advisor context or response metadata depending on the API version.

The key point is to determine exactly which documents were placed into the final prompt. If the advisor concatenates all retrieved documents as-is, the allowlist can be built from that list. If a context assembler further filters, trims, or transforms chunks, create evidence IDs after that step and ensure the prompt uses the exact same list.

Manual orchestration example:

```java
List<Document> retrieved = vectorStore.similaritySearch(searchRequest);

List<Document> authorized = accessPolicy.filterAllowed(
    authenticatedPrincipal,
    retrieved
);

List<Document> selectedForContext = contextAssembler.selectWithinBudget(
    question,
    authorized
);

EvidenceSet evidenceSet = evidenceFactory.createEvidenceSet(
    selectedForContext,
    sourceRegistry
);

AnswerDraft draft = answerGenerator.generate(
    question,
    evidenceSet.modelView()
);

ValidatedAnswer answer = citationValidator.validateCitations(
    draft,
    evidenceSet
);
```

`accessPolicy`, `contextAssembler`, `evidenceFactory`, `answerGenerator`, and `citationValidator` are application components. The example clarifies the processing order; it is not a single built-in Spring AI API. In advisor-based implementations, ensure the same evidence set is used to construct the prompt and validate the output.

## 13. Testing the citation validator

Citation validation is an important data boundary and should be tested independently.

### 13.1. Unit test cases

| Case | Input | Expected outcome |
|---|---|---|
| Valid ID | Claim references `E1`, allowlist contains `E1` | Accept and map metadata |
| Non-existent ID | Claim references `E99` | Reject draft or claim per policy |
| Near-match ID | `e1`, `E1-extra`, `E 1` | Do not auto-normalize; reject on mismatch |
| Duplicate citation | `E1`, `E1` | Deduplicate per contract |
| Uncited claim | Empty ID list | Reject factual claim when citations are mandatory |
| Null evidence ID | Null element | Reject invalid output |
| Document missing metadata | ID exists but lacks required document/version/location | Do not build an ungrounded display citation |
| Different request | `E1` from request B used in request A | Reject if not in allowlist A |
| Model-generated URL | Model returns URL absent from registry | Ignore/reject model field; only use server-resolved URI |
| Cross-tenant source | Document put into allowlist out of scope | Integration test must catch at retrieval authorization |

### 13.2. Example unit test

```java
@Test
void rejectsEvidenceIdOutsideRequestAllowlist() {
    EvidenceSet evidenceSet = evidenceSetWith("E1", "E2");

    AnswerDraft draft = new AnswerDraft(
        "SUPPORTED",
        List.of(new ClaimDraft(
            "The processing time is 7 days.",
            List.of("E1", "E99")
        )),
        List.of()
    );

    assertThatThrownBy(() -> validator.validateCitations(
        draft,
        evidenceSet
    ))
        .isInstanceOf(InvalidAnswerException.class)
        .hasMessageContaining("E99");
}
```

`evidenceSetWith(...)` is a test fixture helper creating an evidence map. Add tests for valid IDs, duplicate citations, empty claims, `INSUFFICIENT` status, and missing metadata. Ensure the validator never queries the vector store or source registry to validate unknown IDs.

### 13.3. Per-request and per-tenant integration tests

Create two requests with separate evidence sets:

```text
Request A: E1 -> tenant A policy
Request B: E1 -> tenant B policy
```

Verify:

- Request A cannot use request B's citation map.
- If the model returns `E1`, request A only maps it to tenant A's policy.
- Citation URLs are resolved from the registry and checked against current permissions.
- Chunks dropped from context are no longer in the allowlist.
- Unauthorized chunks are never placed into context or the allowlist.

## 14. Observability and citation error handling

A citation trace should record the following metrics:

| Field | Meaning |
|---|---|
| `request_id` | Links a single Q&A interaction |
| `evidence_count` | Number of evidence items actually sent to the model |
| `citation_count` | Number of citations returned by the model |
| `valid_citation_count` | Number of IDs belonging to the allowlist |
| `unknown_citation_count` | Number of IDs absent from the allowlist |
| `duplicate_citation_count` | Number of repeated IDs |
| `missing_claim_citation_count` | Number of claims lacking sources when mandatory |
| `citation_support_status` | Claim-evidence evaluation result if available |
| `citation_validation_latency_ms` | Validation duration |

Do not log full document text or sensitive URIs in default logs. You can log evidence IDs, controlled chunk IDs, hashes, statuses, and error codes. If snapshots are needed for investigation, use storage with access controls and appropriate retention limits.

Errors to classify:

- **Unknown evidence ID:** model fabricated an ID, prompt fell out of sync with the allowlist, or parser corrupted output.
- **Missing evidence ID:** model omitted sources for a claim or structured output was incomplete.
- **Source metadata invalid:** evidence has an ID but lacks document/version/location, or the registry cannot verify it.
- **Authorization failure:** source is outside the user's scope.
- **Support failure:** ID is valid yet content does not support the claim.
- **Stale citation:** source existed in snapshot but is no longer valid or permissions changed when the user opened the link.

Do not collapse everything into a single "citation invalid" error. Clear classification helps pinpoint whether the fault lies in the prompt/model, context assembly, ingestion metadata, retrieval policy, or source-opening permissions.

## 15. Common pitfalls and fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Model returns ID absent from evidence set | Model fabricated citation or prompt lacked ID list | Use per-request allowlist and reject unknown IDs |
| Citation points to indexed document absent from prompt | Validator checked whole store instead of final context | Build allowlist after context assembly |
| Citation has right ID but wrong page | Model invented location or mapped from untrusted metadata | Resolve locations only from EvidenceRef/registry |
| Citation is valid yet does not support claim | Only checking existence | Add claim-evidence support evaluation |
| Citation from another request accepted | Shared global map/cache or cache key missing request scope | Bind EvidenceSet to request/turn ID |
| Cross-tenant source appears | Misconfigured retrieval filter before building allowlist | Enforce authorization at backend and document metadata |
| Citations disappear during streaming | Validating before output finishes | Parse and validate on the finish event |
| Multiple chunks from same document merged wrongly | Using only document ID | Maintain chunk ID and individual locations |
| Source URL is invalid | Using URL returned by the model | Resolve URIs on the server from source registry |
| Too many outputs rejected | Schema/policy too strict or model frequently breaks format | Improve prompt, structured output, and bounded retries |

## 16. Recommended implementation workflow

When building citation validation for SPRING_AI_RAG, proceed in this order:

1. Retrieve documents and apply permission filters at the backend.
2. Validate tenant, version, relevance, and source metadata.
3. Select the chunks actually placed into context; exclude trimmed or dropped passages.
4. Assign per-request evidence IDs for each chunk sent to the model.
5. Create an immutable allowlist mapping evidence IDs to verified document/chunk metadata.
6. Serialize evidence IDs alongside content into the prompt and require per-claim citations.
7. Parse structured output and validate schema.
8. Check each evidence ID via exact lookup in the allowlist.
9. Reject or handle with bounded repair if an ID does not exist; never search the whole store to legitimize it.
10. Map citations to title, location, version, and URI from trusted metadata.
11. Evaluate claim-evidence support separately if quality requirements demand deeper verification.
12. Check current permissions before displaying or opening sources; record minimal traces.

The evidence set must bind to the exact request and context version. If generation is retried with a different set of documents, create a new evidence set and use a new allowlist. Do not reuse an old citation mapping after retrieval or context assembly changes.

## 17. Hands-on exercise

Suppose a RAG request sends three evidence items to the model:

| Evidence ID | Document ID | Chunk ID | Content |
|---|---|---|---|
| `E1` | `refund-policy-007` | `refund-policy-007-c031` | Processing time is 7 business days |
| `E2` | `refund-policy-007` | `refund-policy-007-c032` | Timeline starts upon receipt of complete documents |
| `E3` | `refund-guide-002` | `refund-guide-002-c006` | How to submit a refund request |

The model returns three claims:

1. "The processing time is 7 business days." — `E1`
2. "The timeline starts from the date complete documents are received." — `E2`
3. "Users can receive money within 3 days." — `E99`

Complete the following:

1. Create an `EvidenceSet` mapping `E1`, `E2`, `E3` to source metadata.
2. Write a validator checking exact ID existence per request.
3. Identify which claims have existing citations and which claim must be rejected.
4. Explain why `E99` must not be looked up across the entire vector store to accept it.
5. Add checks verifying whether the first claim is actually supported by E1 and the second by E2.
6. Create a second request that also has `E1`, proving the first request's map cannot be substituted.
7. Try removing E2 from context after assigning IDs; update both the prompt and allowlist in sync.
8. Verify that URIs are fetched from the source registry rather than model output.
9. Write tests with null citations, duplicate citations, wrong casing, and malformed formats.
10. Measure valid citation rate, citation support, and unknown evidence ID rate on the test suite.

The exercise succeeds when only IDs belonging to the request's exact evidence set are mapped into citations; invalid IDs do not appear in the response; source metadata is resolved from trusted data; and citation existence is evaluated separately from claim support.

## Conclusion

A RAG application must verify citations against the exact evidence set actually sent to the model in the current request. Generate server-assigned evidence IDs after context assembly, maintain an immutable allowlist mapping IDs to document, chunk, version, and source location, and validate every ID in the output via exact lookup. Do not accept a source merely because it exists in the vector store, do not use model-generated metadata or URLs, and do not reuse mappings across requests. After existence validation, separately evaluate whether the evidence supports the claim. Separating these two levels of verification makes citations in SPRING_AI_RAG traceable, properly scoped, and more trustworthy.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
