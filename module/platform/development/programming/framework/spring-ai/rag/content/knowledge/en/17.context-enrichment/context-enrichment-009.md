# Handling Conflicting, Outdated, or Multi-Version Documents

A RAG system may simultaneously retrieve multiple documents discussing the same topic that were issued at different times, apply to different scopes, or contain inconsistent statements. For instance, an older procedure specifies that a department head approves refunds over 5 million VND, whereas a newer procedure transfers approval authority to the division director. If both passages enter context without version and validity metadata, the Chat Model may choose the wrong rule, blend two versions, or produce a contradictory answer.

Handling conflicting documents is part of context enrichment. The application needs to know where a document came from, which version it is, which timeframe it applies to, which scope it covers, and how authoritative the source is. With sufficient metadata, the pipeline can prioritize the right document for current-state questions, retain historical documents when users ask about the past, and present conflicts transparently when no conclusion can be resolved.

In Spring AI RAG, `VectorStore` returns candidate `Document` objects; the application can add a version-checking and conflict-resolution step before passing Documents into `RetrievalAugmentationAdvisor` and the Chat Model. This lesson focuses on modeling metadata, distinguishing outdated documents from expired ones, resolving conflicts, and preserving evidence so answers remain verifiable.

## Learning Objectives

After this lesson, you will be able to:

- Recognize the reasons why two documents appear to conflict.
- Design metadata for source, version, scope, and effective timeframe.
- Distinguish issuance time, effective time, update time, and ingestion time.
- Select documents matching current-state questions or historical questions.
- Define source authority policies per business domain.
- Preserve and present conflicts when there is insufficient basis to resolve them.
- Integrate a version-checking step into the Spring AI pipeline.
- Evaluate version-selection accuracy and answer faithfulness.

## Why Do Conflicting Documents Appear?

A real-world knowledge base typically accumulates documents over many years. Published PDFs, wiki pages, internal guides, drafts, and copies synced from other systems may coexist. Because vector search relies on semantic similarity, it can retrieve all of these documents whenever they share similar phrasing.

Not every difference is a genuine conflict:

| Case | Example | Interpretation |
| --- | --- | --- |
| Different versions over time | 2024 procedure and 2026 procedure specify different approvers | Both can be valid within their own timeframes |
| Different applicability scopes | Policy for full-time employees vs. policy for contractors | Both rules coexist because scopes differ |
| Different business units or regions | Branch A applies a different limit from Branch B | Need to determine the unit or region in the question |
| Different document types | Proposed draft vs. signed, issued policy | Sources differ in status and authority |
| Different levels of detail | Overview document vs. appendix specifying exceptions | They may complement each other |
| Genuine conflict | Two active policies in the same scope state different limits | Requires authority rules or verification |
| Unsynced copy | One system updated, another still holds an old copy | Likely an ingestion or sync bug |

For example, two documents stating different approval limits do not necessarily conflict if one applies to the Vietnam branch and the other to the Singapore branch. Similarly, an older document is not necessarily wrong: it can be the accurate source when a user asks "what was the rule as of March 2024?".

Therefore, the pipeline should not inspect only text content or file modification date. It must resolve the applicable context before deciding to keep, drop, or prioritize a document.

## Essential Metadata for Identifying Versions

Metadata forms the basis for retrieving and explaining why a Document was selected. Design a consistent schema starting at ingestion and preserve it across chunking, embedding, storage, retrieval, and context formatting.

### Key fields

| Field | Meaning | Example |
| --- | --- | --- |
| `sourceId` | Origin identifier | `HR-POLICY-017` |
| `title` | Document title | `Refund Policy` |
| `version` | Version label | `3.2` |
| `status` | Governance status | `DRAFT`, `APPROVED`, `ACTIVE`, `SUPERSEDED`, `WITHDRAWN` |
| `issuedAt` | Issuance date | `2026-02-15` |
| `effectiveFrom` | Effective start timestamp | `2026-03-01T00:00:00+07:00` |
| `effectiveTo` | Effective end timestamp | `2027-01-01T00:00:00+07:00` |
| `updatedAt` | When source content was updated | `2026-02-18T09:30:00+07:00` |
| `ingestedAt` | When pipeline loaded into RAG system | `2026-02-20T02:00:00Z` |
| `supersedes` | Replaced version or document | `HR-POLICY-017-v3.1` |
| `scope` | Applicability scope | `VN`, `FINANCE`, `EMPLOYEE` |
| `authority` | Authority tier per policy | `APPROVED_POLICY` |
| `sourceUri` | Original document link | Authorized internal URI |
| `documentHash` | Content hash of this version | `SHA-256` |
| `chunkId` | Chunk identifier | `HR-POLICY-017-v3.2-004` |

Not every document carries all fields. When critical metadata such as `effectiveFrom`, `status`, or `scope` is missing, the application should flag the uncertainty instead of guessing from filenames or upload dates.

### Distinguishing timestamp types

A common mistake is using `updatedAt` as the effective date. These are distinct concepts:

- **issuedAt:** when the document was issued or signed.
- **effectiveFrom / effectiveTo:** the timeframe during which the rule is in effect.
- **updatedAt:** when content in the source system was edited.
- **ingestedAt:** when data entered the pipeline or vector store.
- **retrievedAt:** when the application retrieved the document.

For example, a policy is signed on 02/15 but only takes effect on 03/01. If a user asks about a transaction on 02/20, the new policy was not yet in force at the transaction time, even though the document had already been signed and loaded into the vector store.

Use explicit interval rules, such as the half-open interval `[effectiveFrom, effectiveTo)`: the start timestamp is included in validity, while the end timestamp is excluded. When `effectiveTo` has no value, it can mean no end date is defined yet, provided that interpretation is standardized across the system.

### Valid time and transaction time

For workflows requiring historical lookups, distinguish:

- **Valid time:** the timeframe during which the information is effective in the business domain.
- **Transaction time:** when the system recorded or learned that information.

For instance, a policy takes effect on 03/01, yet the RAG system receives the document only on 03/05. Valid time begins on 03/01; transaction time begins when data is ingested on 03/05. These two timestamps help investigate why an answer generated before 03/05 did not reflect the new version.

## Designing Version Relationships and Status

### Document status

A simple schema can use:

| Status | Meaning | Should it be used for current questions? |
| --- | --- | --- |
| `DRAFT` | Unapproved draft | Usually no |
| `APPROVED` | Approved, though effective date may not have arrived yet | Only if the question asks about approved upcoming versions |
| `ACTIVE` | Currently in force per metadata | Yes, if scope matches |
| `SUPERSEDED` | Replaced by another version | No for current questions; usable for history |
| `WITHDRAWN` | Revoked or canceled | Only when explaining history or revocation reasons |
| `ARCHIVED` | Archived | Depends on question and historical policy |

Statuses must sync with the document management source. Never mark a document `ACTIVE` just because it has the latest edit date or appeared in vector search results.

### The supersedes relationship

When one version replaces another, store the relationship explicitly:

~~~yaml
document:
  sourceId: HR-POLICY-017
  version: "3.2"
  status: ACTIVE
  issuedAt: "2026-02-15"
  effectiveFrom: "2026-03-01T00:00:00+07:00"
  effectiveTo: null
  supersedes:
    - "HR-POLICY-017-v3.1"
  scope:
    country: VN
    audience: EMPLOYEE
    department: ALL
  authority: APPROVED_POLICY
~~~

This is an example application-managed metadata schema, not a standard Spring AI YAML configuration. Normalize field names and data types when mapping to `Document` metadata or vector store schemas.

The `supersedes` relationship lets the system know which document replaced which. However, do not immediately delete older versions if you still need to answer historical questions, run audits, or explain past decisions.

### Document versions and chunk versions

Each chunk must inherit identifying metadata from its parent document:

- `sourceId` and `version`.
- `status` and effective interval.
- `scope` and `authority`.
- `sourceUri` and original location.
- `chunkId` and `documentHash`.

If metadata lives only on the parent document and is not copied or properly linked during chunking, retrieval may return content without knowing which version it belongs to. In that case, conflict resolution cannot work reliably.

## Distinguishing Old Documents from Expired Documents

An old document is one with an older issuance or update date relative to today. An expired document is one that no longer applies at the lookup timestamp. These two concepts are not identical.

A document issued in 2020 may still be active if never superseded. A newly uploaded document today may be a draft or unofficial copy that must not take precedence merely due to a recent upload date.

When evaluating a `Document`, check:

1. Approval status and active status.
2. `effectiveFrom`/`effectiveTo` range.
3. `supersedes` or `withdrawnBy` relationships.
4. Applicability scope.
5. Source authority.
6. Integrity and ingestion timestamp.

Never use `updatedAt` or `ingestedAt` as the sole criterion for picking the latest version.

## Determining Scope Before Resolving Conflicts

Two documents truly conflict only if they address the same subject, same scope, and same timeframe while making mutually incompatible assertions.

Common scope dimensions:

- Country, region, or legal entity.
- Department, user group, or role.
- Product, service, or transaction type.
- Monetary tier, threshold, or applicability conditions.
- Processing channel or environment.
- Event occurrence time.

For example, a policy for full-time employees cannot be used to draw conclusions about contractors when `audience` metadata differs. A regulation effective from March does not automatically apply to a February transaction.

When a question lacks details to determine scope, the application can:

- Ask the user to clarify unit, country, subject type, or timeframe.
- Use only the scope established from the security context or business record.
- Present separate branches per scope if that is a helpful answer style.

Never infer a user's tenant, permissions, or department from the question text if that information must come from authenticated identity.

## Defining a Source Authority Policy

When two active documents reach different conclusions, determine which source holds authority for that domain. Authority should be defined per business domain rather than using a single priority table for all data.

Example of an applicable policy:

| Source Type | Role | Usage |
| --- | --- | --- |
| Signed, issued policy or regulation | Official regulatory source | Prioritized for policy conclusions within the document's scope |
| Approved appendix or implementation guide | Detailed explanations and exceptions | Used alongside the main document; check cross-references |
| Authoritative business system | Current state, transaction metrics | Prioritized for live operational data |
| Managed internal wiki | Reference guide | Used as supplement; verify against official source on discrepancies |
| Emails or personal notes | Informal communication | Never treated as official rules unless formally approved |
| Drafts | Proposed changes | Never used to assert current active rules |

This is only an example. Organizations must define actual owners and authority for each data type. A business system may be authoritative for order status yet have no authority for interpreting HR policy.

### Do not let the Chat Model decide authority itself

Do not put two conflicting documents into the prompt and ask the model to pick whichever "sounds more trustworthy." The model may favor longer text, clearer phrasing, or whichever appears near the end of context. None of those prove authority.

The application must determine source authority, status, and validity using testable rules. The Chat Model can articulate the outcome and cite sources, but should not replace document governance logic.

## Workflow for Detecting and Handling Conflicts

A pipeline can be divided into steps:

1. **Retrieve candidates:** find relevant documents broadly enough not to miss versions or exceptions.
2. **Check permissions:** drop documents outside the user's authorized viewing scope.
3. **Normalize metadata:** verify `sourceId`, `version`, `status`, `scope`, and effective times.
4. **Filter by timestamp:** keep documents effective at the time requested by the question.
5. **Group by topic or claim:** identify passages addressing the same clause, limit, or decision.
6. **Detect differences:** distinguish scope differences, timeframe differences, complementary details, and genuine conflicts.
7. **Apply source authority:** select the authoritative source per defined policy.
8. **Preserve unresolved conflicts:** do not drop evidence when basis for resolution is lacking.
9. **Build provenance-aware context:** attach source, version, validity, and status labels to each piece of evidence.

~~~mermaid
flowchart TD
    A["Candidate Documents"] --> B["Authorization"]
    B --> C["Validate version, status, scope"]
    C --> D["Filter by requested time"]
    D --> E["Group related claims"]
    E --> F{"Same scope and time?"}
    F -->|No| G["Keep as separate applicable contexts"]
    F -->|Yes| H{"Claims conflict?"}
    H -->|No| I["Combine complementary evidence"]
    H -->|Yes| J["Apply source authority and supersedes"]
    J --> K{"Can resolve deterministically?"}
    K -->|Yes| L["Select applicable authoritative evidence"]
    K -->|No| M["Preserve both and mark unresolved"]
    G --> N["Build provenance-aware context"]
    I --> N
    L --> N
    M --> N
~~~

Conflict detection can rely on metadata, business rules, or claim-analysis models. However, the final conclusion must be explainable and testable; do not depend solely on an uncontrolled LLM call.

## Handling Current Questions and Historical Questions

### Questions about current rules

When a user asks "Who currently approves refunds over 5 million VND?", the application must:

- Resolve the reference date using the current time or system business clock.
- Filter documents whose effective interval covers that timestamp.
- Drop drafts, withdrawn documents, or superseded documents per policy.
- Apply scope and source authority.
- Retain active complementary evidence or exceptions.

Do not simply pick the highest version number. Version 3.2 might be a draft while version 3.1 is still active.

### Questions about a past point in time

When a user asks "What was the rule in February 2024?", retrieve documents effective during that timeframe. A superseded document can still be the exact right source for a historical question.

The query must carry an explicit reference timestamp. If the user only says "previously," ask for a specific date or present the identifiable historical range.

### Questions about change history

When a user asks "How did the rule change?", the application needs to retrieve multiple versions linked by `supersedes`, compare corresponding claims, and present:

- Old content.
- New content.
- Issuance and effective start dates of each version.
- Affected scope.
- Sources proving the change.

Do not filter out old versions during retrieval if the query intent is historical comparison.

## Organizing Metadata in Spring AI

Spring AI represents retrieved content with `Document`, which contains text and metadata. At ingestion, attach version metadata to each `Document` or chunk before adding it to `VectorStore`.

Example of creating metadata in the application:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "HR-POLICY-017");
metadata.put("version", "3.2");
metadata.put("status", "ACTIVE");
metadata.put("effectiveFrom", "2026-03-01T00:00:00+07:00");
metadata.put("scopeCountry", "VN");
metadata.put("scopeAudience", "EMPLOYEE");
metadata.put("authority", "APPROVED_POLICY");
metadata.put("chunkId", "HR-POLICY-017-v3.2-004");
metadata.put("sectionPath", "Refunds > Approval");
~~~

This is an example application-defined metadata schema. Document creation and metadata types must match your Spring AI version and vector store. When there is no end date yet, omit `effectiveTo` or use a representation supported by the backend; do not assume every vector store accepts null metadata values. Some backends restrict metadata data types or filter operations; verify that your adapter supports the fields and operators used.

### Filtering by validity before building context

For current-state questions, the application can construct filters on `status` and effective intervals. Filter syntax depends on the vector store and filter DSL; illustrative expression:

~~~text
status == 'ACTIVE'
&& scopeCountry == 'VN'
&& effectiveFrom <= '2026-11-28T00:00:00+07:00'
&& (effectiveTo == null || effectiveTo > '2026-11-28T00:00:00+07:00')
~~~

Not every vector store supports date comparisons, null checks, or nested expressions identically. If the adapter lacks exact filter support, retrieve a bounded candidate set and filter in application code before passing to the prompt. However, ensure no unauthorized data is fetched and cap candidate counts to control load.

For historical questions, substitute the reference timestamp with the business date asked by the user. Standardize timezones and start/end boundary rules to avoid off-by-one boundary bugs.

## Conflict Resolution Step Before RetrievalAugmentationAdvisor

You can place an adapter after the base retriever. The adapter accepts `Query`, retrieves candidate `Document`s, maps metadata to evidence objects, applies temporal and authority policies, and returns selected or tagged `Document`s.

Example application data model:

~~~java
public record Evidence(
        Document document,
        String sourceId,
        String version,
        String status,
        Instant effectiveFrom,
        Instant effectiveTo,
        String scope,
        int authorityRank) {
}
~~~

`Evidence` is an application-defined record. `authorityRank` merely represents configured policy; avoid hard-coding one universal ranking if different business domains have different rules.

Example time-based selector:

~~~java
List<Evidence> activeAt(
        List<Evidence> candidates,
        Instant referenceTime,
        String requiredScope,
        boolean historicalQuery) {

    return candidates.stream()
        .filter(e -> requiredScope.equals(e.scope()))
        .filter(e -> "ACTIVE".equals(e.status())
            || (historicalQuery
                && ("SUPERSEDED".equals(e.status())
                    || "WITHDRAWN".equals(e.status())
                    || "ARCHIVED".equals(e.status()))))
        .filter(e -> e.effectiveFrom() == null
            || !referenceTime.isBefore(e.effectiveFrom()))
        .filter(e -> e.effectiveTo() == null
            || referenceTime.isBefore(e.effectiveTo()))
        .toList();
}
~~~

This example only illustrates checking effective intervals and scope. `historicalQuery` allows considering historical statuses such as `SUPERSEDED`, `WITHDRAWN`, or `ARCHIVED` when the user asks about a past date; those documents must still fall within their respective effective intervals. For current questions, accept only policy-permitted statuses, typically `ACTIVE`. Incorporate query intent into the policy instead of using a single filter for every question.

### Resolving by authoritative source

After filtering by time and scope, group evidence by claim. If one source is official and active while another is a draft or reference wiki, the application can choose the official source for the conclusion while noting discrepancies if needed.

If two sources share equal authority and effective timeframe yet reach different conclusions, do not pick arbitrarily. Keep both pieces of evidence, flag the conflict status, and request verification from the knowledge owner. For questions affecting benefits or transactions, the application should state that available sources disagree rather than fabricating a confident conclusion.

### Connecting to RetrievalAugmentationAdvisor

Once the adapter implements the `DocumentRetriever` contract matching your Spring AI version, supply it to the advisor:

~~~java
DocumentRetriever versionAwareRetriever =
    new VersionAwareDocumentRetriever(
        baseRetriever,
        evidenceResolver,
        sourcePolicy
    );

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(versionAwareRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Who currently approves refunds over 5 million VND?")
    .call()
    .content();
~~~

`VersionAwareDocumentRetriever`, `EvidenceResolver`, and `SourcePolicy` are illustrative application components, not built-in Spring AI classes. The adapter must preserve metadata in returned `Document`s and avoid dropping conflict tags.

## Putting Conflicts into Context Transparently

When a conflict remains unresolved, never silently drop one of the documents. Context can represent each piece of evidence explicitly:

~~~text
[Evidence A]
Source: HR-POLICY-017
Version: 3.1
Status: SUPERSEDED
Valid: 2024-01-01 to 2026-03-01
Authority: APPROVED_POLICY
Claim: Refunds over 5 million VND require department head approval.

[Evidence B]
Source: HR-POLICY-017
Version: 3.2
Status: ACTIVE
Valid: from 2026-03-01
Authority: APPROVED_POLICY
Claim: Refunds over 5 million VND require division director approval.
~~~

For a current-state question, if metadata confirms version 3.2 is active and supersedes 3.1, the application can pass only the active evidence into context, or include the old version tagged as historical when explaining a change. For a question about February 2026, version 3.1 is the proper evidence.

If metadata is insufficient to determine which version is active, context should explicitly mark status as undetermined. The prompt can instruct the model to:

- Rely on the provided status and effective dates.
- Never treat an older document as current simply because its wording is clearer.
- Never pick arbitrarily between two equally authoritative conflicting sources.
- State the source name, version, and effective date when presenting conclusions.
- State clearly when metadata is missing or sources disagree.
- Never assume a more recently ingested document holds higher authority.

Prompting helps the model articulate evidence accurately; resolving authority and validity must still be handled beforehand by the application.

## Updating and Re-indexing When New Versions Arrive

When a document is superseded, the ingestion pipeline must update both content and version status. A typical workflow includes:

1. Receive the new document from an authoritative source.
2. Verify signature, approval status, version, and scope.
3. Determine `effectiveFrom`/`effectiveTo` and `supersedes` links.
4. Read and chunk according to the current pipeline version.
5. Attach version metadata to every chunk.
6. Generate embeddings and load into the index.
7. Update the old version's status per policy.
8. Verify retrieval for both current and historical questions.
9. Publish the new version in the system once data and metadata are consistent.

### Avoiding half-old, half-new states

If you update the old document's status before all chunks of the new version finish loading, the system may temporarily find zero evidence. If you load the new version first without updating the old status, the system may return both versions without knowing which is active.

You can use versioned index collections or namespaces, load and validate completely, and then switch an alias or query configuration to the new version. If the vector store lacks alias support, implement release-status gating and rollback at the application layer.

### Retaining historical data

Do not delete an old version merely because it was superseded if the organization requires audits or historical Q&A. You can store older versions in the same index with `status`/`effective` metadata, or separate them into a historical index. Either way, retrieval must filter according to query intent and timestamp.

When changing embedding models or chunking strategies, regenerate vectors under a dedicated migration plan. Document version and embedding pipeline version are two different versions; store both for traceability.

## Evaluating Conflict-Handling Capability

Evaluation should not test only whether the system finds the newest document. It must verify whether it selects the right document by time, scope, and authority.

| Test Group | Test Question | Expected Result |
| --- | --- | --- |
| Current | Two versions exist, one superseded | Selects active version |
| Historical | Asks about a date before new version took effect | Selects older version valid at that time |
| Not yet effective | New version signed with future effective date | Does not apply prematurely |
| Different scope | Two policies for two distinct groups | Selects right group or asks clarification |
| Unofficial source | Wiki differs from signed document | Applies configured source authority |
| Equal-authority conflict | Two active official sources assert different conclusions | Marks unresolved, does not guess |
| Missing metadata | Lacks version or effective date | States uncertainty or requests verification |
| Change history | Asks what changed between two versions | Presents differences and sources for each |

Metrics to track:

- Version selection accuracy: rate of selecting the right version by time and scope.
- Conflict detection recall: rate of genuine conflicts detected.
- False conflict rate: rate of valid differences mistakenly flagged as conflicts.
- Stale evidence rate: rate of expired evidence appearing in current-state context.
- Provenance completeness: share of Documents carrying required source, version, and timestamps.
- Answer faithfulness: degree to which the answer is supported by selected evidence.

Include test cases with near-identical document pairs differing only in one condition, number, scope, or effective date. Those are easily conflated by embedding search and deduplication.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking document with latest `updatedAt` | May pick draft or not-yet-effective version | Use `status`, effective time, and `authority` |
| Using ingestion date as effective date | Applies wrong rules for a given date | Store `valid time` and `transaction time` separately |
| Deleting old versions upon new release | Cannot answer historical questions | Retain history per retention policy |
| Failing to inherit metadata to chunks | Unknown which version a chunk belongs to | Attach `source`/`version`/`status`/`scope` to every chunk |
| Relying solely on highest version number | Picks unapproved drafts by mistake | Check status and `supersedes` links |
| Letting LLM pick the trustworthy source | Conclusion depends on phrasing or context position | Enforce source authority via application logic |
| Merging chunks from different versions due to text similarity | Loses historical evidence or exceptions | Include `version` and effective time in dedup keys |
| Dropping unresolved conflicts | Answers confidently despite source disagreement | Keep both pieces of evidence and mark unresolved |
| Failing to resolve scope | Applies wrong policy to another audience | Filter by scope or ask for clarification |
| Non-atomic index updates | Temporary gaps or mixed versions | Use staged indices, verify, then switch version |

## Implementation Checklist

- [ ] Every document has a stable `sourceId` and `version`.
- [ ] `status`, `issuedAt`, `effectiveFrom`, and `effectiveTo` are present when business rules require them.
- [ ] `updatedAt`, `ingestedAt`, and `valid time` are kept distinct.
- [ ] `supersedes` or `withdrawnBy` links exist when documents replace one another.
- [ ] `scope` and `authority` metadata are defined per business domain.
- [ ] Version metadata is inherited down to every chunk.
- [ ] Current and historical questions use appropriate reference timestamps.
- [ ] Access permissions are checked before documents enter context.
- [ ] Authoritative sources are resolved via testable policy rules.
- [ ] Unresolved conflicts are preserved and clearly labeled.
- [ ] Provenance, version, and effective dates are preserved when building context.
- [ ] New version ingestion includes validation and rollback capability.
- [ ] Tests cover old documents, drafts, differing scopes, and equal-authority conflicts.
- [ ] Stale evidence, version selection, and provenance completeness are monitored.

## Key Takeaways

An old document is not synonymous with an expired document; nor does a newer document automatically hold higher authority. To handle conflicts properly, the system needs metadata covering source, version, status, scope, issuance date, and effective interval. For historical questions, a superseded version can still be the exact right evidence.

In Spring AI RAG, validate and enrich `Document` metadata after retrieval but before assembling context. The application should filter by timestamp and scope, enforce source authority, preserve provenance, and never let the Chat Model decide which document is authoritative. When a conflict cannot be resolved, present the sources and limitations clearly rather than hiding disagreement.
